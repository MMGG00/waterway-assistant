import os
from pathlib import Path

import anthropic
import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

client = anthropic.Anthropic()
DATABASE_URL = os.environ["DATABASE_URL"]
DAILY_LIMIT = 30

info = Path("app/knowledge.md").read_text()

system_prompt = f"""You answer customer questions at the register of a Waterway Carwash.
Answer only from the information below. If the answer isn't there, say you don't know and that they can ask an employee.
Never make up a price, package or rule.
Keep answers to one or two short sentences, in plain text with no formatting.

<info>
{info}
</info>"""

PRICES = {
    "Express Clean": (11, 25),
    "Hot Wax Express": (17, 35),
    "Ceramic Express": (25, 45),
    "Interior Clean": (30, 55),
    "The Whole Thing": (45, 75),
}


def price(package, plan):
    single, monthly = PRICES[package]
    if plan == "single":
        return single
    if plan == "monthly":
        return monthly
    if plan == "yearly":
        return monthly * 10
    if plan == "gift 1 month":
        return monthly
    if plan == "gift 3 months":
        return monthly * 3


PRICE_TOOL = {
    "name": "price",
    "description": "Get the exact price of a wash package for a plan. Use this for every price instead of doing math yourself.",
    "input_schema": {
        "type": "object",
        "properties": {
            "package": {
                "type": "string",
                "enum": ["Express Clean", "Hot Wax Express", "Ceramic Express", "Interior Clean", "The Whole Thing"],
            },
            "plan": {
                "type": "string",
                "enum": ["single", "monthly", "yearly", "gift 1 month", "gift 3 months"],
            },
        },
        "required": ["package", "plan"],
    },
}

with psycopg.connect(DATABASE_URL) as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS chats (id SERIAL PRIMARY KEY, question TEXT, answer TEXT)")
    conn.execute("ALTER TABLE chats ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT now()")

app = FastAPI()


class Question(BaseModel):
    text: str
    history: list[dict] = []


@app.get("/")
def page():
    return FileResponse("app/chat.html")


@app.post("/ask")
def ask(question: Question):
    if len(question.text) > 500 or len(question.history) > 20:
        raise HTTPException(400, "Question or chat is too long")
    with psycopg.connect(DATABASE_URL) as conn:
        today = conn.execute("SELECT COUNT(*) FROM chats WHERE created_at > now() - interval '1 day'").fetchone()[0]
    if today >= DAILY_LIMIT:
        raise HTTPException(429, "The demo has hit its daily limit. Please try again tomorrow.")

    messages = question.history + [{"role": "user", "content": question.text}]

    while True:
        response = client.messages.create(
            model="claude-opus-5-5",
            max_tokens=16000,
            system=system_prompt,
            tools=[PRICE_TOOL],
            messages=messages,
        )
        if response.stop_reason != "tool_use":
            break

        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use" and block.name == "price":
                result = price(block.input["package"], block.input["plan"])
                print("price tool:", block.input, "->", result)
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(result)})
        messages.append({"role": "user", "content": results})

    answer = ""
    for block in response.content:
        if block.type == "text":
            answer += block.text

    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("INSERT INTO chats (question, answer) VALUES (%s, %s)", (question.text, answer))

    return {"answer": answer}
