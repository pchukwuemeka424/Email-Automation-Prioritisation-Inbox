# Coolify Deployment Guide

Deploy INBOX SENTINEL AI on Coolify (Docker Compose) targeting an Ubuntu server.

## Prerequisites

- Coolify installed on Ubuntu  
- Domain with DNS A/AAAA records  
- TLS via Coolify / Traefik or Nginx  

## Steps

1. **Create a new resource** → Docker Compose  
2. Connect this Git repository (or upload the project)  
3. Set the compose file to `docker-compose.yml`  
4. Add all variables from `.env.example` in Coolify Environment  
5. Generate strong `SECRET_KEY` and `ENCRYPTION_KEY`  
6. Set `FRONTEND_URL`, `BACKEND_URL`, `ALLOWED_ORIGINS`, `NEXT_PUBLIC_API_URL` to your HTTPS domain  
7. Update OAuth redirect URIs in Google/Azure to match the public HTTPS callbacks  
8. Deploy services: `mongodb`, `redis`, `backend`, `worker`, `beat`, `frontend`  
9. Do **not** publish MongoDB or Redis ports in Coolify  

## Networking tips

- Expose only `frontend` (and/or `nginx`) publicly  
- Route `/api/*` to `backend:8000` via Coolify proxy rules, **or** use the included `nginx` profile  
- Keep `worker` and `beat` as private services  

## Ollama (optional)

```bash
docker compose --profile ai up -d ollama
# Then: ollama pull llama3.2
```

Set `AI_PROVIDER=ollama` and `OLLAMA_BASE_URL=http://ollama:11434`.

## Post-deploy checklist

- [ ] `GET /api/v1/health` returns ok  
- [ ] Register a user via the dashboard  
- [ ] Connect Gmail with `gmail.readonly` only  
- [ ] Connect Outlook with `Mail.Read` only  
- [ ] Link Telegram and receive a test critical alert  
- [ ] Confirm action “Complete” does not change Gmail/Outlook UI state  
- [ ] Schedule `backup_mongodb.sh` via Coolify cron or host cron  

## Scaling

Run multiple `worker` replicas for AI/sync throughput. Keep a single `beat` instance.
