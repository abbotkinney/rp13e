# LWeb PostgreSQL hosting and deployment guide (experimental 0.1)

## Current recommendation

Use Neon Free for the first hosted PostgreSQL integration test. Keep the API and every RP13E runtime pointed at the same DATABASE_URL. Keep LWEB_ENROLLMENT_ENABLED=false until database TLS, public HTTPS, secret storage, rate limiting, and monitoring have all been verified.

Do not use a free-tier database as the final authoritative identity store without reviewing its backup, suspension, quota, and retention guarantees.

## Provider comparison (USD, checked 2026-12-10)

| Provider | Free signup / test tier | Paid entry point or usage | Important caveat |
|---|---|---|---|
| Neon | $0; 1 GB/project, 100 compute-hours/project/month, 5 GB transfer/project/month; scales to zero | Launch has no monthly minimum; $0.106/CU-hour and $0.35/GB-month | Free compute can suspend when quota is exhausted; plan for backup/restore and quota monitoring |
| Supabase | $0; 500 MB database, 5 GB egress, 2 active projects | Pro starts at $25/month; includes daily backups for 7 days; Micro compute is $10/month with $10 compute credit | Free projects pause after 1 week inactivity and have no automatic backups |
| Render Postgres | $0; 1 GB | Smallest paid listed plan starts at $6/month (256 MB); storage listed at $0.30/GB | Free DB expires after 30 days and has no backups; only one free DB per workspace |
| Railway | $5 trial credit for 30 days, then $1/month free tier | Hobby has $5/month minimum usage with $5 included credits | Not an ongoing zero-cost Postgres tier; resource and volume limits apply |

Pricing and limits change; re-check provider pages before signup or upgrade.

## Signup links

- Neon: https://neon.tech/ — create a free account, create a PostgreSQL project, choose a nearby US region, then copy the connection string.
- Supabase: https://supabase.com/dashboard/sign-up — create a free project and copy its PostgreSQL connection string from project settings.
- Render: https://dashboard.render.com/register — use only a free database for temporary tests; do not use its 30-day database as the authoritative registry.
- Railway: https://railway.com/ — useful for short-lived service experiments; budget for the post-trial minimum.

No provider account or database has been created by this repository change. No billing method, secret, or external account was supplied or used.

## Connection configuration

Set the same DATABASE_URL on the enrollment API and every RP13E runtime:
```sh
DATABASE_URL='postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require'
LWEB_ADMIN_TOKEN='generate-a-random-secret-at-least-32-characters'
LWEB_ENROLLMENT_ENABLED=false
```

Use the provider's pooled connection URL if connection limits require it. The current adapter opens short-lived database connections per operation; it does not maintain a long-lived pool. Never commit real credentials. On Render, store DATABASE_URL and LWEB_ADMIN_TOKEN as secret environment variables. Keep the API and database in a supported region/network arrangement; public managed-Postgres URLs must use TLS.

## Local PostgreSQL two-node test

The Docker Compose file starts an isolated PostgreSQL 16 service plus two RP13E runtime nodes. It uses an intentionally public demo password and deterministic demo identities; it is only for local/CI testing and must never be exposed to the Internet.

```sh
docker compose -f docker-compose.machine-runtime.yml up -d --build postgres node-b
docker compose -f docker-compose.machine-runtime.yml run --rm sender
python scripts/verify_lweb_status.py http://127.0.0.1:9132/status
docker compose -f docker-compose.machine-runtime.yml down -v
```

The CI workflow additionally starts an ephemeral PostgreSQL service, enrolls a test identity through the API, sends a real TCP telemetry frame, revokes that identity through the API, and confirms the next TCP handshake is rejected.

## Deployment gates — keep enrollment closed

Do not set LWEB_ENROLLMENT_ENABLED=true in a public deployment until all are true:

1. The API and all runtimes share one managed PostgreSQL database.
2. The hosted connection uses TLS and credentials are stored as secrets.
3. The public API is behind HTTPS with certificate validation.
4. Admin bearer token is generated and stored outside source control.
5. Rate limiting and abuse controls protect invitation and enrollment endpoints.
6. Database backups/restore are configured and a restore test is recorded.
7. Revocation is verified against every runtime using the same database.
8. Operational alerts and an audit retention/export policy are in place.

The Docker demo's password is not a production secret. The API's default LWEB_ENROLLMENT_ENABLED=false is deliberate; both invitation creation and redemption return 503 while closed.

## Security boundary

The runtime checks the shared machine registry for an active node_id before issuing the existing PSK challenge. A revoked identity cannot start a new session, but this does not terminate an already-established TCP session. The Ed25519 public key is stored and fingerprinted but the current handshake still authenticates with the separately provisioned PSK; Ed25519 challenge-signature authentication and key rotation remain future hardening work.
