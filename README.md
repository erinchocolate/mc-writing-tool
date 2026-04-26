# Writing Assistant

A personal AI writing tool that polishes English emails and messages — and gets better the more you use it.

## How it works

1. Paste your draft → AI fixes grammar and matches your voice
2. Review the suggestion, edit if needed, submit your final version
3. Every draft → final pair is recorded
4. After 5 completed sessions, the system extracts a style profile from your history
5. From then on, every polish request uses your style profile + recent examples as context

The flywheel: the more sessions you complete, the closer the AI's first suggestion is to what you'd actually send.

## Stack

- **Backend**: FastAPI + Python
- **AI**: Anthropic Claude Sonnet 4.6
- **Database**: PostgreSQL
- **Frontend**: Single HTML file (Tailwind CDN + vanilla JS)
- **Deployment**: Railway

## Local setup

**Prerequisites**: Python 3.10+, a PostgreSQL database (can reuse Railway's DB externally)

```bash
# 1. Clone and enter the project
cd mc-writing-tool

# 2. Create virtualenv and install dependencies
uv venv && uv pip install -r requirements.txt

# 3. Copy env template and fill in values
cp .env.example .env
```

Edit `.env`:

```
ANTHROPIC_API_KEY=sk-ant-...
APP_TOKEN=any_secret_string_you_choose
DATABASE_URL=postgresql://user:password@host:5432/dbname
```

```bash
# 4. Start the server
bash run.sh
```

Open `http://localhost:3006`, enter your `APP_TOKEN`, start using it.

## Deploy to Railway

1. Push this repo to GitHub (private repo recommended)
2. [railway.app](https://railway.app) → New Project → Deploy from GitHub repo
3. Add a PostgreSQL plugin inside the project
4. In your web service → **Variables**, set:
   - `ANTHROPIC_API_KEY`
   - `APP_TOKEN`
   - `DATABASE_URL` (copy from PostgreSQL plugin → Connect tab)
5. Railway auto-deploys on every `git push`

For a custom domain: service → **Settings** → **Networking** → Add Custom Domain → add the CNAME to your DNS provider. HTTPS is provisioned automatically.

## Project structure

```
main.py             # FastAPI app, routes, token auth
db.py               # PostgreSQL queries
claude_client.py    # Anthropic SDK wrapper
prompts.py          # Prompt templates, build_polish_prompt()
style_extractor.py  # Style profile generation from history
static/index.html   # UI (single file)
Procfile            # Railway start command
```

## Style learning logic

| Completed sessions | What's in the prompt |
|---|---|
| 0 | Base instruction only |
| 1–4 | Base + up to 4 recent examples |
| 5+ | Base + style profile + 5 most recent examples |
| Every 10 after that | Style profile auto-regenerates |

The style profile is a bullet-point description extracted by Claude from all your (draft → final) pairs. It's also viewable and manually refreshable from the UI.

## Environment variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes | From [console.anthropic.com](https://console.anthropic.com) |
| `APP_TOKEN` | Yes | Any string — used to protect the deployed app |
| `DATABASE_URL` | Yes | PostgreSQL connection string |
