# Evidra AI

Evidra AI helps analysts investigate discrepancies in synthetic small-business loan disbursements. It compares loan documents, links findings to source pages, collects borrower evidence in Hindi or English, and verifies the result of a reviewer-approved action against a sandbox ledger.

Built for the Sarvam AI Year-End Hackathon 2026. All cases use synthetic records and simulated financial actions.

[Try the hosted demo](https://web-production-39056fcc.up.railway.app) · [Run locally](#run-locally) · [Walk through a case](#walk-through-a-case) · [How it works](#how-it-works)

## Hosted demo sign-in

Use the email for your assigned role and get its reusable password from the demo operator. The email addresses are login IDs and require no mailbox.

| Role | Email | What you do |
| --- | --- | --- |
| Analyst | `analyst@evidra.example` | Investigate cases and propose actions |
| Borrower | `borrower@evidra.example` | Answer evidence requests |
| Reviewer | `reviewer@evidra.example` | Approve or decline proposed actions |

Open the three roles in separate browser profiles to follow the same case. You can reuse each password while the workspace is active. A session lasts up to eight hours. If you received a one-time code, select **Use an invitation code** and sign in within 30 minutes. [Private pilot guide](docs/PRIVATE_PILOT.md)

For this deployment, the operator’s passwords are kept in the Git-ignored local file `.data/railway-demo-accounts.json`. [Deployment and account setup](docs/RAILWAY.md#current-pilot)

## Run locally

Install Docker with Compose and Python 3.12. Run these commands from the project root.

```sh
python3.12 infrastructure/docker/configure.py
MODE=replay ACCESS_MODE=demo docker compose up --build --wait
```

Open the workspace after the services are healthy. The setup script fills missing local credentials in the ignored `.env`, and Compose applies database migrations before starting the API and worker. Replay uses bundled fixtures without calling Sarvam. Local demo mode lets you switch roles in one browser. [Open localhost:3000](http://localhost:3000)

Use `docker compose stop` to stop the services and retain the data.

### Use live Sarvam

Set `SARVAM_API_KEY` in the server-side root `.env` and start the stack in live mode.

```sh
MODE=live ACCESS_MODE=demo docker compose up --build --wait
```

Live mode calls Sarvam for document extraction, evidence inspection, and optional speech. Set `LIVE_PAGES_PER_DAY` and `LIVE_REQUESTS_PER_DAY` to cap admitted pages and provider request attempts. Check actual usage in the Sarvam dashboard. [Live test record](docs/LIVE_RUN.md) · [Private setup and limits](docs/PRIVATE_PILOT.md#cost-and-failure-boundaries)

## Try adaptive investigation locally

Open a fresh **Disputed charges** case for each confirmed borrower reply.

- **“I have the signed authorization.”** The borrower gets a scoped request for the record.
- **“I did not agree.”** The analyst gets a request to check the lender’s evidence.
- **“I received INR 900000.”** The borrower gets a receipt request. The discrepancy blocks credit proposals even if the receipt is unavailable.

Check **Evidence plan** as an analyst to inspect the selected step and citations. The original arithmetic remains unchanged. See [routing, limits and rollback](docs/AGENT_WORKFLOWS.md).

## Walk through a case

1. **Analyst** opens **Disputed charges**. In live mode, select **Extract 6 pages with Sarvam**. Once all six sources are ready, select **Run investigation**.
2. **Analyst** opens **Processing fee comparison** and follows the source links. The Key Facts Statement lists ₹10,000, while the agreement and disbursement statement each show ₹20,000. The case shows ₹9,55,000 credited and ₹35,000 requiring review across the fee and insurance findings.
3. **Borrower** opens the same case and confirms a reply, such as receiving ₹9,55,000 and giving no consent to insurance. In live mode, the borrower can consent to speech processing, listen to the request or record a reply in Hindi or English, then check the draft before confirming. A typed reply works in both modes.
4. **Analyst** selects **Propose review task**. **Reviewer** opens the same case, records a reason, and approves. In local demo mode, use **Open as borrower** and **Open as reviewer** to switch roles when prompted.
5. **Reviewer** checks for **Read-back verified** and downloads the **Report**. The verified task confirms the review assignment. The financial findings remain open for resolution.

In the local build, choose **Propose ₹10,000 credit** at step 4 to correct the fee in the sandbox. With **timeout** under **Sandbox behaviour**, the worker checks the ledger after a simulated lost response. The expected result is one additional credit and total receipts of ₹9,65,000. The ₹25,000 insurance charge stays open. Try **Matching terms** for a clean case or **Unreadable credit** for manual review. [Sample report](docs/SAMPLE_REPORT.html)

### Resolve a finding locally

- **Partial fee credit** — Enter ₹4,000.25 in **Fee allocation (INR)**. After approval and verified read-back, the analyst can propose the remaining ₹5,999.75. A reviewer can then open **Review fee finding**, inspect the linked sources and record a verified correction. Insurance stays open.
- **Schedule only** — With the [synthetic catalog](docs/PRIVATE_PILOT.md#exercise-the-synthetic-catalog) mounted, open **Matching terms** and replace its repayment schedule with the generated `DEMO-MSME-002/schedule/35.pdf`. Investigate and confirm a borrower reply. As reviewer, compare the cited schedule to the sanctioned months, select **supported no action** and record why no payment is warranted. Close the case separately. No ledger credit is required.

## How it works

```mermaid
flowchart LR
    Browser["Next.js workspace"] --> API["FastAPI · access and case commands"]
    API --> DB["PostgreSQL · cases, jobs and sandbox ledger"]
    API --> Storage["Private PDFs"]
    Worker["Python worker · LangGraph"] <--> DB
    Worker --> Storage
    Worker --> AI["Sarvam · Document AI and 105B"]
    API --> Voice["Sarvam · Saaras and Bulbul"]
```

The API validates the role and case, then queues durable work. The worker extracts fields, checks source evidence, and saves a LangGraph checkpoint while awaiting borrower input. Application code reconciles amounts, enforces action policy, requires reviewer approval, and verifies the sandbox ledger after dispatch. Reports retain the source references and decision history. [Architecture](docs/ARCHITECTURE.md) · [Investigation workflow](docs/AGENT_WORKFLOWS.md) · [API contracts](docs/API_CONTRACTS.md)

## Develop and test

Use Python 3.12 and Node.js 22. From the project root, install the backend dependencies and run the suite.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt
ruff check .
python -m pytest -q
```

With a local replay stack running, run the browser checks from `frontend/`.

```sh
npm ci
npm run check
npx playwright install chromium
npm test -- demo.spec.ts controls.spec.ts workspace.spec.ts
```

`frontend/` contains the web app, `backend/api/` the API and migrations, `backend/worker/` the background jobs, `backend/packages/` the investigation and provider integrations, and `tests/` the backend test suite. [CI workflow](.github/workflows/check.yml)

## Deployment and verification

Railway serves the Next.js frontend over HTTPS. The API and worker run as separate processes within one private backend service, backed by private PostgreSQL and an evidence bucket. The deployment runbook covers database roles, migrations, storage, auth, and health checks. [Railway runbook](docs/RAILWAY.md)

[Worker recovery](docs/AGENT_WORKFLOWS.md#durable-waits-and-recovery) covers restart-safe investigation results, evidence deadlines, billing pauses and uncertain sandbox operations.

For a local walkthrough, open **Timeline** to compare source versions, then inspect the reviewer's decision summary and verified credits. Private reviewers can inspect **Operations** from the queue. The [Phase 8 walkthrough and verification matrix](docs/V2_PHASE8_MATRIX.md) covers the synthetic scenario and remaining checks.

The [Phase 8 audit](docs/RELEASE_AUDIT.md#v2-phase-8) records 203 local Python tests per planner configuration and 17 workflows per browser engine across Chromium, WebKit and Firefox. Phase 8 has not been deployed.

The [Phase 9 local audit](docs/RELEASE_AUDIT.md#v2-phase-9-ownership-and-end-to-end-verification) records 214 tests per planner configuration and 51 browser runs across Chromium, WebKit and Firefox. New cases use V1 by default. One explicitly selected workspace can use V2 with mandatory evidence checks. Disabling new V2 admissions preserves existing work when the workspace ID stays configured.

The [Phase 9 recovery runbook](docs/V2_PHASE9_RUNBOOK.md) covers local staging, backup restoration and release gates. Run `.venv/bin/python -m tests.e2e.rehearse` from the root with Docker running. The drill creates disposable PostgreSQL and MinIO resources and uses synthetic replay only.

The hosted release baseline had 92 Python tests. See the [performance measurements](docs/V2_PHASE7_PERFORMANCE.md) for the 20-tenant replay workload. [Try the approved synthetic catalog](docs/PRIVATE_PILOT.md#exercise-the-synthetic-catalog). Existing installations need [migration 011](docs/DATABASE_SCHEMA.md#v2-phase-7) before starting the updated backend. Hosted Chromium checks verified repeat sign-in for all three roles. A separate live run extracted six synthetic documents, used Sarvam 105B to investigate, exercised Hindi and English speech with synthetic audio, and verified a reviewer-approved task and report download. [Release audit](docs/RELEASE_AUDIT.md)

The hosted demo uses time-limited Railway trial credits. Physical microphone transcription, provider billing, and real-data use remain outside the verified scope. [Security boundaries](docs/SECURITY.md) · [Regulatory scope](docs/RULES.md)
