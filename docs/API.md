# API Documentation

Base URL: `/api/v1`  
Interactive OpenAPI: `/api/docs`

Authentication: `Authorization: Bearer <access_token>`

## Auth

| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/register` | Create account |
| POST | `/auth/login` | Login |
| POST | `/auth/refresh` | Rotate refresh token |
| POST | `/auth/logout` | Revoke refresh token |
| GET | `/auth/me` | Current user |
| POST | `/auth/password-reset/request` | Request reset |
| POST | `/auth/password-reset/confirm` | Confirm reset |

## OAuth (read-only)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/oauth/gmail/start` | Start Gmail OAuth |
| GET | `/oauth/gmail/callback` | Gmail callback |
| GET | `/oauth/outlook/start` | Start Outlook OAuth |
| GET | `/oauth/outlook/callback` | Outlook callback |
| GET | `/oauth/accounts` | List connected accounts |
| DELETE | `/oauth/accounts/{id}` | Disconnect |
| POST | `/oauth/accounts/{id}/sync` | Queue sync |

## Emails & intelligence

| Method | Path | Description |
|--------|------|-------------|
| GET | `/emails` | List analysed emails |
| GET | `/emails/{id}` | Email detail + AI fields |
| GET | `/actions` | Pending actions |
| PATCH | `/actions/{id}` | Complete/dismiss/snooze (app DB only) |
| GET | `/dashboard/overview` | KPI stats |
| GET | `/dashboard/analytics` | Chart series |
| GET | `/dashboard/conversations` | Thread intelligence |

## Settings & Telegram

| Method | Path | Description |
|--------|------|-------------|
| GET/PATCH | `/settings/preferences` | User preferences |
| POST | `/telegram/link` | Create link code |
| DELETE | `/telegram/link` | Unlink |
| POST | `/telegram/webhook` | Bot webhook |
| GET | `/notifications` | Notification history |

## Ops

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Liveness |
| GET | `/ready` | Readiness (Mongo ping) |
| GET | `/security/readonly-invariants` | Security guarantees |

There are **no** endpoints that send, delete, archive, or modify provider mailbox content.
