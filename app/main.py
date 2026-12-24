import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import anthropic
import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import BaseModel

client = anthropic.AsyncAnthropic()
DATABASE_URL = os.environ["DATABASE_URL"]
DAILY_LIMIT = 30

info = Path("app/knowledge.md").read_text()

system_prompt = f"""You answer customer questions at the register of a Waterway Carwash.
Answer only from the information below. If the answer isn't there, say you don't know and that they can ask an employee.
Never make up a price, package or rule.
Keep answers to one or two short sentences. If the answer covers several packages or items, use a short bulleted list instead.

<info>
{info}
</info>"""

server = StdioServerParameters(
    command=sys.executable,
    args=["server.py"],
    env={"DATABASE_URL": DATABASE_URL},
)

with psycopg.connect(DATABASE_URL) as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS chats (id SERIAL PRIMARY KEY, question TEXT, answer TEXT)")
    conn.execute("ALTER TABLE chats ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT now()")


@asynccontextmanager
async def lifespan(app):
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.list_tools()
            tools = []
            for tool in result.tools:
                # most_asked shows other people's questions, so the public app doesn't get it
                if tool.name == "price":
                    tools.append({
                        "name": tool.name,
                        "description": tool.description,
                        "input_schema": tool.input_schema,
                    })
            app.state.session = session
            app.state.tools = tools
            yield


app = FastAPI(lifespan=lifespan)


class Question(BaseModel):
    text: str
    history: list[dict] = []


@app.get("/")
def page():
    return FileResponse("app/chat.html")


@app.post("/ask")
async def ask(question: Question):
    if len(question.text) > 500 or len(question.history) > 20:
        raise HTTPException(400, "Question or chat is too long")
    with psycopg.connect(DATABASE_URL) as conn:
        today = conn.execute("SELECT COUNT(*) FROM chats WHERE created_at > now() - interval '1 day'").fetchone()[0]
    if today >= DAILY_LIMIT:
        raise HTTPException(429, "The demo has hit its daily limit. Please try again tomorrow.")

    messages = question.history + [{"role": "user", "content": question.text}]

    while True:
        response = await client.messages.create(
            model="claude-opus-5-5",
            max_tokens=16000,
            system=system_prompt,
            tools=app.state.tools,
            messages=messages,
        )
        if response.stop_reason != "tool_use":
            break

        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use":
                result = await app.state.session.call_tool(block.name, block.input)
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result.content[0].text,
                    "is_error": result.is_error,
                })
        messages.append({"role": "user", "content": results})

    answer = ""
    for block in response.content:
        if block.type == "text":
            answer += block.text

    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("INSERT INTO chats (question, answer) VALUES (%s, %s)", (question.text, answer))

    return {"answer": answer}
