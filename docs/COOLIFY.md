# Coolify Deployment Guide

Deploy **Inbox Sentinel** on Coolify using Docker Compose.

**Git repo:** https://github.com/pchukwuemeka424/Email-Automation-Prioritisation-Inbox

## Prerequisites

- Coolify on your Ubuntu server
- Domain DNS A/AAAA → Coolify server IP
- GitHub repo connected (public, or deploy key / GitHub App)

## Deploy (UI)

1. Coolify → **+ New** → **Docker Compose**
2. Source: Git → `pchukwuemeka424/Email-Automation-Prioritisation-Inbox` → branch `main`
3. Compose file: `docker-compose.coolify.yml`
4. Paste environment variables (see below) — never commit `.env`
5. Assign your domain to the **`nginx`** service, port **80** (Coolify TLS)
6. Deploy

Public traffic: `https://your.domain` → nginx → `/` frontend, `/api/` backend.

## Required environment

Copy from `.env.example` and set at minimum:

```env
APP_ENV=production
DEBUG=false
SECRET_KEY=<64+ char random>
ENCRYPTION_KEY=<64+ char random>

FRONTEND_URL=https://your.domain.com
BACKEND_URL=https://your.domain.com
ALLOWED_ORIGINS=https://your.domain.com
NEXT_PUBLIC_API_URL=https://your.domain.com/api/v1

MONGODB_URI=mongodb://mongodb:27017
MONGODB_DB=inbox_sentinel
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2

GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=https://your.domain.com/api/v1/oauth/gmail/callback
GMAIL_SCOPES=openid email profile https://www.googleapis.com/auth/gmail.readonly

# AI — OpenRouter example, or point OLLAMA_BASE_URL at host Ollama
AI_PROVIDER=openai_compatible
AI_MODEL=openai/gpt-4o-mini
OPENAI_COMPATIBLE_BASE_URL=https://openrouter.ai/api/v1
OPENAI_COMPATIBLE_API_KEY=

TELEGRAM_USE_POLLING=false
```

Generate secrets:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

After deploy, update Google/Azure OAuth redirect URIs to the HTTPS callbacks above.

## Networking rules

- Expose only **`nginx`** (Coolify domain)
- Do **not** publish MongoDB or Redis
- Keep `worker` and `beat` private

## Ollama on the same Ubuntu host

If Ollama runs on the host (not in Compose):

```env
AI_PROVIDER=ollama
AI_MODEL=llama3.2
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

On Linux Docker you may need Coolify/host gateway so containers can reach the host. Prefer putting Ollama on the same Docker network when possible.

## Post-deploy checklist

- [ ] `GET https://your.domain.com/api/v1/health` → ok
- [ ] Register a user (or Continue with Google)
- [ ] Connect Gmail (`gmail.readonly` only) for that user
- [ ] Sign out and register / Google-login a **second** user; confirm empty accounts then connect their mailbox
- [ ] Google Console: origin + redirect for production; Test users (or publish) for additional Google accounts
- [ ] Link Telegram / WhatsApp if needed
- [ ] Confirm “Complete action” does not change mailbox state
- [ ] Schedule MongoDB backups

## API deploy (optional)

With a Coolify API token (`Keys & Tokens`):

```bash
# Example — replace URL, token, and IDs from your Coolify instance
curl -X GET "https://coolify.YOUR_DOMAIN/api/v1/servers" \
  -H "Authorization: Bearer $COOLIFY_TOKEN" \
  -H "Accept: application/json"
```

Use the UI path above unless you already have project/server UUIDs.
