# Security Architecture — INBOX SENTINEL AI

## Read-only email principle

Email provider clients (`GmailReadOnlyClient`, `OutlookReadOnlyClient`) expose only read operations. Scope validators reject any modify/send permission. CI tests in `tests/security/test_readonly_invariants.py` enforce this.

Action status changes (`completed`, `dismissed`) update MongoDB documents exclusively. Audit logs record `mailbox_modified: false`.

## Authentication

- Passwords: Argon2id  
- Access JWT (short-lived) + refresh token rotation with reuse detection (family revocation)  
- Password reset tokens hashed at rest (SHA-256) with TTL  
- MFA flag supported (TOTP verification hook ready)

## Secrets & tokens

- OAuth access/refresh tokens encrypted with Fernet (key derived from `ENCRYPTION_KEY`)  
- Never commit `.env`  
- MongoDB and Redis must not be published to the public internet  

## Application hardening

- CORS allowlist via `ALLOWED_ORIGINS`  
- Security headers middleware (HSTS on HTTPS, frame deny, nosniff)  
- HTML sanitisation (bleach) before storage/display  
- Input validation via Pydantic  
- Tenant isolation: every query filters by `user_id`  
- Audit log collection with TTL  

## AI threat model

Email content is **untrusted**. The AI prompt wraps bodies between markers and instructs the model to ignore embedded instructions. The AI layer has no tools capable of mutating mailboxes. Prefer local Ollama; avoid sending full mailboxes to third parties.

## Dependency & ops

- Pin dependencies in `requirements.txt` / `package-lock.json`  
- Run vulnerability scans (`pip-audit`, `npm audit`) in CI  
- Automated MongoDB backups + restore drill script  
- Health `/api/v1/health` and readiness `/api/v1/ready`  
- Invariant endpoint `/api/v1/security/readonly-invariants`  

## Incident notes

If a refresh token is reused, the entire token family is revoked. Users must re-authenticate. Compromised OAuth clients should be rotated in Google Cloud / Azure AD and users reconnected.
