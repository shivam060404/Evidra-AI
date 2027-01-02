# Railway deployment

Use one Railway project and one environment for the synthetic evaluation. The public HTTPS domain serves the Next.js UI. Only invited users can access cases. The frontend proxies application requests to FastAPI through Railway private DNS. FastAPI and the LangGraph worker run as separate processes in one backend container. They use separate PostgreSQL roles over the same private network. Evidence is stored in a Railway bucket using authenticated HTTPS.

## Phase 9 hold

Follow the [local recovery and rollback runbook](V2_PHASE9_RUNBOOK.md) before any hosted change. Keep `V2_ADMISSIONS=false` until the compatible API and worker are running and rollout is approved. Keep `V2_WORKSPACE` pinned while any V2 work remains.

## Account and spend gate

Confirm free deployment eligibility from the billing record, including trial status, subscription status and remaining credits. The current trial ends when its credits or time expire. Free supports one project with three services, one 0.5 GB persistent volume and one 10 GB bucket. Each compute service is capped at 0.5 GB RAM and 1 vCPU. Worker polling can keep the backend and database awake and consume the included usage allowance. Use replay mode until the provider allowance is confirmed.

[Railway Free and Trial](https://docs.railway.com/pricing/free-plan) · [Compute limits](https://docs.railway.com/pricing/cost-control)

## Services

| Service | Source and command | Networking and readiness |
| --- | --- | --- |
| `web` | Repository root directory `/frontend`. Use its existing Dockerfile and default start command. Set `API_INTERNAL=http://evidra-ai.railway.internal:8000` before building and `PORT=3000`. Use the actual internal API hostname if it differs. | Generate the only public Railway HTTPS domain. Configure `/` as the deployment health check. |
| `Evidra-AI` | Repository root with `RAILWAY_DOCKERFILE_PATH=infrastructure/docker/api.Dockerfile`. The regular root Dockerfile also supports automatic detection. CI checks that both files match. Start with `python -m infrastructure.docker.supervise` or use the image default. | Private DNS only. Set `PORT=8000`, health check `/health`, one replica, restart policy **On Failure**, and `RAILWAY_DEPLOYMENT_DRAINING_SECONDS=30`. |
| `Postgres` | Railway PostgreSQL with a persistent data volume. Use PostgreSQL 16 to match the exercised Compose stack. | Use the internal connection and remove any public TCP proxy. Enable backups under the approved budget. |
| Evidence bucket | Railway private bucket. Add bucket credentials to the API and worker and map the values into the application variables below. | Require signed S3 requests. Verify downloaded test objects match uploaded bytes. |

Verify memory and CPU headroom under the smoke workload before handing over. The API health check requires a current worker heartbeat and a database query. A child process failure or expired worker heartbeat terminates the container with a nonzero status for Railway to restart it. SIGTERM stops new claims while the current worker job gets time to finish. PostgreSQL leases allow unfinished jobs to be reclaimed after expiry. Build-time `API_INTERNAL` contains an internal hostname only. Changing it requires a frontend rebuild.

[Private networking](https://docs.railway.com/networking/private-networking) · [Dockerfile configuration](https://docs.railway.com/builds/dockerfiles) · [Railway storage](https://docs.railway.com/storage-buckets)

## Secrets and migrations

If the backend build log shows Railpack, check that the deployed revision has the regular root Dockerfile and that the backend service source root is `/`. Set `RAILWAY_DOCKERFILE_PATH=/infrastructure/docker/api.Dockerfile` in the backend service variables if selecting the file explicitly. Confirm the next build reports Dockerfile detection. The frontend keeps its own source root at `/frontend`.

Set the combined backend variables in Railway. Use a newly generated, URL-safe password per database role. Set `DATABASE_URL` on API to `postgresql+psycopg://appuser:<app-password>@postgres.railway.internal:5432/<database>` and set `WORKER_DATABASE_URL` to the corresponding `workeruser` URL. The supervisor passes the worker URL to the worker process. Use the actual PostgreSQL service hostname and database name. Store connection strings, bucket credentials and the Sarvam key in Railway variables.

| Variable | Value |
| --- | --- |
| `ORIGIN` | Exact public frontend HTTPS origin, without a trailing slash |
| `ACCESS_MODE` | `private` |
| `SHARED_HTTP_LIMITS` | `true` |
| `MODE` | `replay` for both processes initially |
| `BUCKET`, `S3_ENDPOINT`, `S3_USER`, `S3_PASSWORD` | Bucket name, `https://t3.storageapi.dev`, access key ID, secret access key |
| `SARVAM_API_KEY` | Server-side secret in the backend service when switching to live |
| `LIVE_PAGES_PER_DAY`, `LIVE_REQUESTS_PER_DAY` | Approved daily limits for both processes. A single bundle needs six admitted pages plus provider submit, poll, result, reasoning and any speech requests. |

### PostgreSQL bootstrap and schema upgrades

1. Provision a private PostgreSQL service named `Postgres` in the same environment as `Evidra-AI`. Use the existing service if it is already present. For a fresh database, generate two distinct alphanumeric passwords of 12–100 characters and set them as `APP_PASSWORD` and `WORKER_PASSWORD` on the backend. For an existing database, retain the passwords that match its configured roles.
2. Set the runtime variables on `Evidra-AI`. Keep the start command `python -m infrastructure.docker.supervise` and the health check `/health`.

   ```dotenv
   DATABASE_URL=postgresql+psycopg://appuser:${{APP_PASSWORD}}@${{Postgres.PGHOST}}:${{Postgres.PGPORT}}/${{Postgres.PGDATABASE}}
   WORKER_DATABASE_URL=postgresql+psycopg://workeruser:${{WORKER_PASSWORD}}@${{Postgres.PGHOST}}:${{Postgres.PGPORT}}/${{Postgres.PGDATABASE}}
   ```

3. Save this pre-deploy command on `Evidra-AI`. Railway runs it on the private network before starting the application. It checks both runtime roles and their required tables on each deployment.

   ```sh
   /bin/sh -ceu '
   if [ -n "${EVIDRA_MIGRATION_DATABASE_URL:-}" ]; then
     DATABASE_URL="$EVIDRA_MIGRATION_DATABASE_URL" alembic upgrade head
     DATABASE_URL="$EVIDRA_MIGRATION_DATABASE_URL" alembic current
   fi
   python -c "import os; from infrastructure.docker.supervise import check_database; checks = ((\"DATABASE_URL\", \"appuser\", \"demo_revocations\"), (\"WORKER_DATABASE_URL\", \"workeruser\", \"accepted_steps\")); errors = [error for name, role, table in checks if (error := check_database(name, os.getenv(name, \"\"), role, table))]; raise SystemExit(\"; \".join(errors) if errors else 0)"
   echo "Evidra database pre-deploy check passed"
   '
   ```

4. For initial bootstrap or a planned schema upgrade, temporarily set the owner reference below on `Evidra-AI` and deploy. Back up the database and drain active jobs before upgrading an existing schema.

   ```dotenv
   EVIDRA_MIGRATION_DATABASE_URL=postgresql+psycopg://${{Postgres.PGUSER}}:${{Postgres.PGPASSWORD}}@${{Postgres.PGHOST}}:${{Postgres.PGPORT}}/${{Postgres.PGDATABASE}}
   ```

5. Check that the logs report the expected Alembic head and a successful health check. Remove `EVIDRA_MIGRATION_DATABASE_URL` and redeploy to clear it from the running service. Keep the pre-deploy command and both runtime URLs. Routine deploys check the database without an owner connection.

## Current pilot

The [public sign-in page](https://web-production-39056fcc.up.railway.app) supports reusable demo accounts and one-time invitations. The demo IDs are `analyst@evidra.example`, `borrower@evidra.example` and `reviewer@evidra.example`. These IDs require no mailbox. For the current deployment, the operator's Git-ignored file is `.data/railway-demo-accounts.json`. Give each participant only the password for their assigned role. Use separate browser profiles to keep the three sessions distinct. A signed-in session lasts up to eight hours. The configured workspace must remain active.

To enable the accounts, set `PILOT_ACCOUNT_WORKSPACE` to an existing private synthetic workspace ID. Set `PILOT_ACCOUNT_PASSWORD_DIGESTS` to a JSON object keyed by role with SHA-256 digests of independently generated random passwords, each with at least 32 bytes of entropy. Store the plaintext passwords in an operator-only file. To rotate a password, replace the digest and redeploy. Existing signed-in sessions expire normally or can be revoked through workspace rotation.

For one-time access, provision a set on the private backend through an authorized operator session using `python -m backend.api.app.auth.provision`. Share only each participant’s code and have them choose **Use an invitation code**. Invitations expire after 30 minutes.

## Release verification

1. In replay, verify HTTPS, a locked session, both database roles, and successful uploads and downloads. Check that a session from a second workspace is denied access to the first workspace's cases and documents.
2. Switch the combined backend to live after authorizing the provider budget. Use the assigned demo accounts with separate browser profiles, or provision one-time invitations for an isolated pilot. Keep passwords, invitation codes and provider keys private.
3. As analyst, open a synthetic dispute, extract six pages and verify field values and citations. Run the autonomous investigation. As borrower, play a question, record a consenting synthetic-only response in Hindi or English, inspect the draft and confirm it explicitly. As reviewer, approve the proposed sandbox action. Verify the read-back and confirm the report agrees with persisted state. Check a case with insufficient evidence remains blocked.
4. Record the public URL, deployed revision, real provider modes, latency, request reservations, dashboard billing and any remaining failures in the release audit. The URL belongs in the README after the public smoke test passes.

[Private evaluation runbook](PRIVATE_PILOT.md) · [Release audit](RELEASE_AUDIT.md)
