import os
from pathlib import Path

import anthropic
import psycopg
from fastapi import FastAPI
from pydantic import BaseModel

client = anthropic.Anthropic()
DATABASE_URL = os.environ["DATABASE_URL"]

info = Path("app/knowledge.md").read_text()

system_prompt = f"""You answer customer questions at the register of a Waterway Carwash.
Answer only from the information below. If the answer isn't there, say you don't know and that they can ask an employee.
Never make up a price, package or rule.
Keep answers to one or two short sentences.

<info>
{info}
</info>"""

with psycopg.connect(DATABASE_URL) as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS chats (id SERIAL PRIMARY KEY, question TEXT, answer TEXT)")

app = FastAPI()


class Question(BaseModel):
    text: str


@app.post("/ask")
def ask(question: Question):
    response = client.messages.create(
        model="claude-opus-5-5",
        max_tokens=16000,
        system=system_prompt,
        messages=[{"role": "user", "content": question.text}],
    )
    answer = ""
    for block in response.content:
        if block.type == "text":
            answer += block.text

    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("INSERT INTO chats (question, answer) VALUES (%s, %s)", (question.text, answer))

    return {"answer": answer}
