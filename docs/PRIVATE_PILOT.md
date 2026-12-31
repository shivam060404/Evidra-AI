# Private synthetic pilot

This profile runs extraction through the web app, API and worker. The KFS command remains an optional diagnostic. No real borrower records or bank actions are supported.

## Sign-in

For the hosted demo, sign in with the email and password for your assigned role. The operator distributes passwords privately. Use a separate browser profile for each role. [Hosted demo sign-in](../README.md#hosted-demo-sign-in)

For a one-time invitation, select **Use an invitation code**, enter the code, and select **Sign in**. The local Compose setup below provisions invitation access.

## Operator setup

Use Docker Desktop with Compose and the root .env. Run `python3.12 infrastructure/docker/configure.py` to fill empty local database and storage passwords. Keep SARVAM_API_KEY server-side. For an initial rehearsal set ACCESS_MODE=private and MODE=replay in .env. For live extraction, verify dashboard credits and set these values in .env before starting services.

```dotenv
ACCESS_MODE=private
MODE=live
LIVE_PAGES_PER_DAY=6
LIVE_REQUESTS_PER_DAY=120
```

```sh
docker compose up -d --build --wait
docker compose exec -T api python -m backend.api.app.auth.provision
```

The second command creates a new workspace and writes three single-use invitations to a permission-restricted file in the API container. It prints the file path only. Copy that file to a private directory on the operator's machine using the path printed by the command.

```sh
mkdir -p .data
docker compose cp api:/app/.data/invites-REPLACE_WITH_PRINTED_ID.json .data/pilot.json
chmod 600 .data/pilot.json
```

Distribute each person’s own invitation privately. Keep the workspace ID for rotation. Delete both copies of the invitation file after distribution. Never share the entire file with participants. Invitations expire in 30 minutes, sessions in eight hours and the synthetic workspace in 30 days. Expiry disables access and does not erase retained records. Use distinct browser profiles for testing.

For replacement access run `docker compose exec -T api python -m backend.api.app.auth.provision --rotate WORKSPACE_ID`. This revokes **all** existing sessions and invitations in that workspace and issues a fresh set without deleting cases.

## Case workflow

1. Sign in at [localhost:3000](http://localhost:3000) as analyst. In live mode opening **Disputed charges** creates a case without a provider call. Select **Extract 6 pages with Sarvam** to register the bundle.
2. Watch processing and validation in the case. Open any source to inspect the PDF, normalized amount and provider confidence. Only the worker performs Document AI calls. A delayed provider result releases the worker to do other work. An analyst can retry failed sources without reprocessing completed ones.
3. Select **Run investigation** after all six sources finish. This uses Sarvam 105B in live mode. Borrower and reviewer sign in separately. Follow the [demo walkthrough](../README.md) without switching roles in the same session.
4. Confirm that a verified review task leaves the issue open. Check the ledger read-back before entering both dispositions for a credit. Use the report to verify source and decision history.

## Cost and failure boundaries

LIVE_PAGES_PER_DAY limits newly admitted synthetic pages per UTC day across the whole database. The default is 30 pages. Six limits admission to one new bundle a day. Zero blocks new live document batches. The counter is transactional, survives service restarts and is not a billing meter. It excludes smoke checks, retries, chat and speech. The separate LIVE_REQUESTS_PER_DAY limit counts each outbound attempt, including polling, from the API and worker. An independent host smoke test uses this limit only if configured to use the migrated shared database and the same limit. Provider billing and idempotency retention depend on the service. Check actual debits in the Sarvam dashboard.

The worker persists a provider reference after submission. A lost submission response reuses the document key. Polling and result retries reuse the reference. A failed provider job cannot be converted into a success by retrying the same terminal result. Escalate it for review. A worker with the wrong mode refuses the job. Keep the API and worker on the same version and mode. Drain active work before changing deployments.

## Release gate

Use the pilot on a controlled machine. The local Compose configuration binds the web port to loopback. The browser test for separate identities uses a disposable private replay deployment with PILOT_INVITATIONS set to the local invitation file. CI configures that flow. Do not run browser tests against a live account.

Before external hosting, finish the four browser checks, PostgreSQL privilege and isolation checks, restore drill, provider spend controls, TLS termination and managed secret configuration. Institutional SSO, policy governance, formal retention and incident response remain prerequisites for any real-data pilot.

## Approved synthetic replacements

Mount a read-only operator catalog at `/app/datasets/synthetic_replacements` in the API service. Put an independently authored synthetic PDF, JPEG, or PNG at `<case loan reference>/<document kind>/<filename>.pdf`. Review each file before adding it. The analyst can upload that exact file from the evidence tab. The server checks catalog membership before admitting the file. The worker checks supported fields, loan reference and currency. For English PNG and JPEG scans, it corroborates live provider fields against local Tesseract output. Unknown or conflicting values go to review. Unapproved bytes are discarded. Only rejection metadata is retained. Earlier source versions remain available to authorized staff.

Shared PostgreSQL POST limits are enabled in Compose. The fixed per-minute ceilings cover session, voice and other commands across replicas. A hosted origin also requires private mode and HTTPS. Provision private reviewer and borrower accounts separately. The shared ceiling is an application safeguard. Capacity planning and per-network policies belong at the deployment gateway.

Borrowers can attach an approved PDF, JPEG or PNG when confirming a clarification. Put the synthetic file under `<case loan reference>/attachments/` in the same catalog. Confirmed attachments are retained as reported evidence for assigned staff. They do not change reconciled amounts or authorize an operation.

### Exercise the synthetic catalog

From the project root with the local dependencies installed and Compose credentials configured, generate the fixtures and mount them read-only in the API container.

```sh
export EVIDRA_REPLACEMENT_PDF="$(python -m datasets.replacement)"
export COMPOSE_FILE=docker-compose.yml:infrastructure/docker/replay.yml
export MODE=replay ACCESS_MODE=demo
docker compose up --build --wait
(cd frontend && npm test -- replacement.spec.ts)
```

Open **Disputed charges**. The catalog includes an agreement, a second-layout KFS and a borrower statement. Select **Replace synthetic document** on an eligible source. Use **Source version** to inspect the original after replacement. Switching to a document without an approved file hides the replacement control. The borrower can attach the approved statement to a confirmed reply. Without the mount, typed replies still work.

The second layout uses a version header, an exact title, one `Label = value` per line and a final `END RECORD`. The KFS includes premium disclosure, the agreement includes an amendment reference and the schedule includes payment frequency. An amendment reference or non-monthly schedule requires manual review. Set `V2_LAYOUT=false` on API and worker to disable the new parser after draining extraction jobs. Existing snapshots stay readable. Remote hosts require a read-only catalog filesystem. Local loopback fixtures may use writable test directories.
