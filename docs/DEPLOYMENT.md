# Deployment & Operations

## HTTPS

1. Obtain certificates (Let's Encrypt / Coolify / certbot).  
2. Place `fullchain.pem` and `privkey.pem` in `nginx/certs/`.  
3. Uncomment the TLS server block in `nginx/nginx.conf`.  
4. Start proxy: `docker compose --profile proxy up -d nginx`.  

## Persistent volumes

| Volume | Purpose |
|--------|---------|
| `mongodb_data` | Primary database |
| `mongodb_backup` | Dump archive target |
| `redis_data` | Redis persistence |
| `ollama_data` | Local models |

## Health monitoring

- Backend: `/api/v1/health`, `/api/v1/ready`  
- Docker healthchecks on compose services  
- Watch Celery worker/beat logs for sync failures  

## Logging

Structured JSON logs via `structlog`. Aggregate with Loki, ELK, or Coolify log viewer.

## Migration strategy

MongoDB indexes are ensured on API startup via `ensure_indexes()` (idempotent). Schema evolution should:

1. Add new fields as optional  
2. Backfill with a versioned script under `backend/scripts/migrations/`  
3. Never TTL-expire unresolved `actions` or primary `emails`  

## Failure recovery

- Expired Gmail `historyId` → automatic full reconcile  
- Expired Outlook delta → reset cursor and re-sync  
- Webhooks are **not** trusted alone; polling via Celery beat always reconciles  
