# waterway-assistant

Answers customer questions at a car wash register. A FastAPI app sends the question to Claude along with the wash's packages and rules, and saves every question and answer in Postgres (Neon) so I can find what the knowledge file is missing.

**Live demo:** https://carwash-assistant.cloud.run (if nobody has used it in a while, the first load can take a few seconds)

Built while learning LLM apps, with Claude as a tutor. Claude wrote the chat page.

Personal project, not affiliated with Waterway.

## What it does

- Answers from a knowledge file of packages, prices and rules
- Uses a price tool from its own MCP server (`server.py`), so Claude looks up exact prices instead of guessing
- Remembers the conversation, so follow-up questions work
- Limits the demo to 30 questions a day so bots can't use it up

## Run it

1. `pip install -r requirements.txt`
2. Set `ANTHROPIC_API_KEY` and `DATABASE_URL`
3. `uvicorn app.main:app`, then open `http://127.0.0.1:8000`

With Docker:

```
docker build -t waterway-assistant .
docker run -p 8080:8080 -e ANTHROPIC_API_KEY=your-key -e DATABASE_URL=your-neon-line waterway-assistant
```

## Deploy

Runs on Google Cloud Run. Every push to `main` rebuilds the Docker image and deploys it.
