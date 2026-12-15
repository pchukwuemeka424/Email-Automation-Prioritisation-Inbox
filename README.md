# Inbox Sentinel

**Read-only email intelligence, monitoring, and prioritisation.**

Connect Gmail or Microsoft Outlook, sync mail continuously, classify importance with AI, surface actions and deadlines, and get alerts on Telegram or WhatsApp — without ever changing the source mailbox.

> Not an email client, marketing tool, or autonomous sending agent.

## Features

- **Read-only OAuth** — Gmail (`gmail.readonly`) and Outlook (`Mail.Read`) only
- **Priority inbox** — scores and ranks what actually needs attention
- **Actions & deadlines** — extracts todos and due dates into the dashboard
- **AI classification** — local **Ollama** or any OpenAI-compatible API (e.g. OpenRouter)
- **Alerts** — Telegram and WhatsApp notifications from Settings
- **Dashboard** — Inbox, Critical, Actions, Deadlines, Accounts, Alerts, Settings

## Absolute guarantees

The app **never**:

- Sends, replies to, or forwards email
- Deletes, archives, or moves messages
- Marks messages read/unread
- Adds or removes labels or flags
- Creates drafts

Action completion updates **MongoDB only**, never the mailbox. Automated tests assert these invariants.

## Stack

| Layer | Tech |
|-------|------|
| Frontend | Next.js 14, React, Tailwind |
| API | FastAPI, Pydantic |
| Workers | Celery + Redis |
| Database | MongoDB 7 |
| AI | Ollama or OpenAI-compatible |
| Optional | nginx reverse proxy |

## Architecture

```
frontend  →  backend (FastAPI)
                ├─ mongodb
                ├─ redis
                ├─ worker  (sync + AI)
                └─ beat    (schedules)
```

| Service | Role |
|---------|------|
| `frontend` | Dashboard (port 3000) |
| `backend` | REST API (port 8000) |
| `worker` | Email sync + AI processing |
| `beat` | Scheduled jobs |
| `mongodb` | Persistence (no public ports) |
| `redis` | Broker / cache (no public ports) |
| `ollama` | Optional local AI (`--profile ai`) |
| `nginx` | Optional HTTPS proxy (`--profile proxy`) |

## Quick start

### 1. Environment

```bash
cp .env.example .env
```

Generate secrets and set `SECRET_KEY` / `ENCRYPTION_KEY`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set `FRONTEND_URL`, `BACKEND_URL`, `ALLOWED_ORIGINS`, and `NEXT_PUBLIC_API_URL` for your host.

### 2. Docker Compose

```bash
docker compose up -d mongodb redis backend worker beat frontend
```

| URL | Purpose |
|-----|---------|
| http://localhost:3000 | Dashboard |
| http://localhost:8000/api/docs | OpenAPI docs |
| http://localhost:8000/api/v1/health | Health check |

### 3. Local AI (Ollama)

```bash
docker compose --profile ai up -d ollama
docker compose exec ollama ollama pull llama3.2
```

In `.env`:

```env
AI_PROVIDER=ollama
AI_MODEL=llama3.2
OLLAMA_BASE_URL=http://ollama:11434
```

Or run Ollama on the host (e.g. Ubuntu) and point `OLLAMA_BASE_URL` at it (`http://127.0.0.1:11434` or `http://host.docker.internal:11434`).

For a cloud/OpenAI-compatible provider:

```env
AI_PROVIDER=openai_compatible
AI_MODEL=openai/gpt-4o-mini
OPENAI_COMPATIBLE_BASE_URL=https://openrouter.ai/api/v1
OPENAI_COMPATIBLE_API_KEY=sk-...
```

You can also switch provider/model in **Dashboard → Settings**.

### 4. Local development (apps outside Docker)

```bash
# Infra
docker compose up -d mongodb redis

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export $(grep -v '^#' ../.env | xargs)
uvicorn app.main:app --reload --port 8000

# Worker (separate terminal)
celery -A app.workers.celery_app.celery_app worker -Q default,email,notifications,scheduled -l info

# Frontend
cd frontend
cp .env.example .env.local
npm install && npm run dev
```

## Multi-user accounts

Inbox Sentinel is multi-tenant:

1. Each person **registers** or **Continue with Google** → their own user + JWT session.
2. Gmail/Outlook tokens are stored per user under `email_accounts.user_id`.
3. Dashboard APIs only return that user’s mail, actions, and connected accounts.
4. A mailbox can only be connected to **one** app user at a time.

**Second user path:** open `/login` → Continue with Google (or Create account) → pick *their* Google account → Accounts → Connect Gmail if needed.

While the OAuth consent screen is in **Testing**, add every Google email under **Test users**, or publish the app as **External**.

## OAuth setup

### Gmail

1. Create a Google Cloud project and OAuth client (Web).
2. Authorized JavaScript origins: `{FRONTEND_URL}` (e.g. `https://inbox.example.com`).
3. Redirect URI: `{BACKEND_URL}/api/v1/oauth/gmail/callback`
4. Enable the Gmail API.
5. Set `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`.
6. Scope must remain: `https://www.googleapis.com/auth/gmail.readonly`
7. For other users in Testing mode: Consent screen → **Test users** (add emails) or publish.

### Microsoft Outlook

1. Register an app in Azure AD.
2. Redirect URI: `{BACKEND_URL}/api/v1/oauth/outlook/callback`
3. Delegated permissions: `Mail.Read`, `User.Read`, plus `offline_access`.
4. Do **not** add `Mail.ReadWrite` or `Mail.Send`.
5. Set `MICROSOFT_CLIENT_ID` / `MICROSOFT_CLIENT_SECRET`.

### Telegram

1. Create a bot with [@BotFather](https://t.me/BotFather).
2. Paste the token in **Settings → Telegram**, or set `TELEGRAM_BOT_TOKEN` / `TELEGRAM_BOT_USERNAME`.
3. Localhost: keep `TELEGRAM_USE_POLLING=true`. Production webhook: `{BACKEND_URL}/api/v1/telegram/webhook`.

### WhatsApp

Configure from **Dashboard → Settings → WhatsApp** (provider credentials and link flow). Prefer the UI over env vars when available.

## AI pipeline

1. Sync email (read-only)
2. Parse / sanitise
3. Conversation context
4. Deterministic rules + marketing heuristics
5. LLM structured JSON (Ollama or OpenAI-compatible)
6. Pydantic validation
7. Priority scoring (rules + AI)
8. Action / deadline extraction
9. Persist + notify

Email bodies are treated as untrusted input; the model has no send/modify tools.

## Project layout

```
├── backend/          # FastAPI + Celery
├── frontend/         # Next.js dashboard
├── nginx/            # Optional reverse proxy
├── docs/             # Security, API, deployment
├── docker-compose.yml
└── .env.example
```

## Tests

```bash
cd backend
pip install -r requirements.txt
export SECRET_KEY=test-secret-key-at-least-32-characters-long
export ENCRYPTION_KEY=test-encryption-key-at-least-32-chars
pytest -q
```

- `tests/unit/` — classification, scoring, actions, deadlines, parser
- `tests/security/test_readonly_invariants.py` — no mutation scopes/methods

## Backups

```bash
./backend/scripts/backup_mongodb.sh
./backend/scripts/restore_mongodb.sh /data/backups/inbox_sentinel_YYYYMMDD.tar.gz
```

## Documentation

- [Security](docs/SECURITY.md)
- [API](docs/API.md)
- [Coolify deployment](docs/COOLIFY.md)
- [Deployment & HTTPS](docs/DEPLOYMENT.md)

## Licence

Proprietary — all rights reserved unless otherwise stated.
