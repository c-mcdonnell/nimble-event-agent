# LA DevRel Event Intelligence Agent

An agent that finds developer events in Los Angeles, extracts their sponsors and CFP status from the live web with [Nimble](https://nimbleway.com), verifies each one with a dated source, and ranks where a dev-tool company can still act.

> Work in progress. Full README in Phase 4.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your own keys to .env
```

## Check your keys work

```bash
python scripts/hello_llm.py
python scripts/hello_nimble.py
```

## Project layout

| Path | What it does |
| --- | --- |
| `agent/discover.py` | Stage 1: Nimble Search finds candidate events |
| `agent/extract.py` | Stage 2: Nimble Extract pulls rendered event pages |
| `agent/verify.py` | Stage 3: agentic re-check of dates, CFPs and sponsors |
| `agent/score.py` | Stage 4: rules in code + scorecard |
| `agent/schema.py` | Pydantic contract between stages |
| `agent/llm.py` | The one place the model is chosen (Gemini or Claude) |
| `agent/cache.py` | SQLite cache for Nimble results |
| `answer_key/` | Hand-verified events used to evaluate the agent |
| `app.py` | Streamlit demo |
