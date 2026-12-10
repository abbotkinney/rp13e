# Hosted PostgreSQL smoke test (experimental 0.1)

This workflow is a manually dispatched integration test for a dedicated, disposable hosted PostgreSQL database. It is not a production deployment workflow.

## One-time setup

1. Create a Neon Free project at https://neon.tech/.
2. Create a separate database/project used only for this test. Never point this workflow at production, staging identity data, or any database containing real machine identities.
3. In Neon Console, choose **Connect**, select the database and role, and copy the connection URL. Keep `sslmode=require` (or stricter). Neon documents this flow at https://neon.com/docs/get-started/connect-neon.
4. In GitHub, open the repository **Settings → Secrets and variables → Actions → New repository secret**.
5. Name the secret `LWEB_HOSTED_TEST_DATABASE_URL` and paste the connection URL. Do not put the URL in a commit, issue, PR comment, or ChatGPT message.

## Run

1. Open **Actions → LWeb Hosted PostgreSQL Smoke Test → Run workflow**.
2. Select `yes` only after confirming the secret points to the dedicated disposable database.
3. Run the workflow and inspect its logs.

The test enrolls a synthetic node (ID 1001), sends a telemetry frame over a loopback TCP socket in the GitHub runner, revokes the synthetic identity through the API handler, and verifies that a subsequent handshake is rejected. It writes test records and leaves them in the database. Use a fresh disposable database for each run or reset that test database before rerunning.

## Safety properties

- The workflow is manual only; it does not run on pushes or pull requests.
- The connection URL is read from a GitHub Actions secret and is never printed.
- The workflow refuses URLs without `sslmode=require` or stricter.
- The test enables enrollment only inside the isolated GitHub Actions test process. It does not deploy or expose the API.
- This verifies hosted PostgreSQL connectivity and the application integration path, not public HTTPS, physical-machine networking, durable production backup/restore, or the production invitation service.
- Public enrollment remains disabled in all example deployment configuration. Do not change it based on this test alone.
