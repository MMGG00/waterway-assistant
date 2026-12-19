# waterway-assistant

Answers customer questions at a car wash register. A FastAPI app sends the question to Claude along with the wash's packages and rules, and saves every question and answer in Postgres (Neon) so I can find what the knowledge file is missing.

Personal project, not affiliated with Waterway.

## Run it

1. `pip install -r requirements.txt`
2. Set `ANTHROPIC_API_KEY` and `DATABASE_URL`
3. `uvicorn app.main:app`, then open `http://127.0.0.1:8000/docs`