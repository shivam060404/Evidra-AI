# Evidra AI

Evidra AI is an evidence-linked investigation workspace for synthetic MSME term loans. Analysts compare loan documents with the amount credited, borrowers respond to evidence requests in Hindi or English, and reviewers authorize simulated operations whose outcomes are checked against an independent ledger read. It is designed to streamline the process of resolving discrepancies in loan disbursements.


Built for the Sarvam AI Year-End Hackathon 2026. The application uses bundled synthetic records and a sandbox ledger. Regulatory checks surface questions for review. Public deployment and real-data pilots have separate release gates.

[Quick start](#quick-start) · [Demo walkthrough](#demo-walkthrough) · [Live Sarvam](#live-sarvam) · [Architecture](#architecture) · [Testing](#testing) · [Release status](#release-status)

## Quick start

**Requirements** — Docker with Compose, Python 3.12 for the configuration script, and internet access for the first build. Run these commands from the repository root.

```sh
python3.12 infrastructure/docker/configure.py
MODE=replay ACCESS_MODE=demo docker compose up --build --wait
docker compose ps
```

The configuration script creates the ignored `.env` from `.env.example` when needed and fills missing or empty Compose passwords. It preserves existing settings. On a fresh machine, choose a strong local `POSTGRES_PASSWORD` before initializing the database volume. Use the same workspace credentials on subsequent starts.

Open [http://localhost:3000](http://localhost:3000). Compose starts PostgreSQL, MinIO, FastAPI, the worker, and Next.js. A one-shot service applies Alembic migrations before the API and worker start. The first browser session creates two isolated demo tenants with analyst, borrower, and reviewer identities. Replay uses local fixtures and consumes no Sarvam credits.

To stop the stack while retaining its data, run `docker compose stop`.

## Railway deployment

The Railway deployment uses a public HTTPS Next.js frontend, a private backend service with separate FastAPI and worker processes, PostgreSQL, and a private evidence bucket. [Open the invitation-only workspace](https://web-production-39056fcc.up.railway.app) · [Deployment runbook](docs/RAILWAY.md)

## Demo walkthrough

1. **Open the dispute.** As Analyst, select **Disputed charges** and wait for all six documents to load. Select **Run investigation**.
2. **Trace the figures.** Use **Processing fee comparison** to open the relevant PDF pages. The Key Facts Statement (KFS) lists ₹10,000. The agreement and disbursement statement each show ₹20,000.
3. **Record the borrower's reply.** Select **Open as borrower**. Enter `मुझे ₹9,55,000 मिले। मैंने बीमा की सहमति नहीं दी।` and confirm the amount and meaning before submitting. The worker resumes the same investigation after receiving the reported statement.
4. **Verify a review task.** As Analyst, select **Propose review task**. Open the case as Reviewer, enter a reason, and approve. The system verifies the assignment and leaves the financial issue open.
5. **Verify a sandbox adjustment.** From the same case after the task is verified, or from a fresh dispute after clarification, select **timeout** under **Sandbox behaviour**. As Analyst, propose the ₹35,000 credit. As Reviewer, enter a reason and approve. **Activity** shows the simulated lost response and lookup. Check that read-back shows one additional credit and ₹9,90,000 in total receipts. Record dispositions for both findings to close the case, then download **Report**.

| Expected result for `DEMO-MSME-001` | Amount |
| --- | ---: |
| Sanctioned principal | ₹10,00,000 |
| Original disbursement | ₹9,55,000 |
| Itemized deductions | ₹45,000 |
| Unexplained arithmetic residual | ₹0 |
| Amount requiring review | ₹35,000 |
| Total receipts after the verified sandbox credit | ₹9,90,000 |

The review amount is part of the deductions. It comprises a ₹10,000 processing fee difference and ₹25,000 in insurance charges for which separate authorization remains unverified.

Use **Matching terms** to exercise the clean case and **Unreadable credit** to see a case held for manual review. Choose **incorrect** on a fresh dispute to demonstrate a failed read-back. [Sample investigation report](docs/SAMPLE_REPORT.html)

## Live Sarvam

Set `SARVAM_API_KEY` in the root `.env` or backend runtime environment. Keep this key server-side. Check the Sarvam dashboard balance before and after live runs.

```sh
MODE=live ACCESS_MODE=demo docker compose up --build --wait
```

Open a new disputed case, select **Extract 6 pages with Sarvam**, and wait for the worker to finish validating the results. Select **Run investigation** to use Sarvam 105B for evidence inspection. The worker persists extraction job references and the investigation checkpoint. It checks extracted values against the original PDF text.

In the borrower view, choose Hindi, consent to speech processing, and select **Listen** for Bulbul playback or **Record up to 15s** for Saaras transcription. Review and correct the draft before confirming it. The typed reply is available in both modes. Use the private pilot profile for separate analyst, borrower, and reviewer sign-ins. [Private pilot runbook](docs/PRIVATE_PILOT.md)

### Configuration

| Setting | Purpose |
| --- | --- |
| `MODE` | `replay` uses fixtures. `live` enables Sarvam requests. Set the same mode for the API and worker. |
| `ACCESS_MODE` | `demo` enables local role switching. `private` uses one-time invitations for distinct accounts. |
| `SARVAM_API_KEY` | Required for live mode. Leave empty for replay. |
| `LIVE_PAGES_PER_DAY` | Caps newly admitted live document pages per UTC day. The default is 30. Chat, speech, retries, and the standalone smoke test are outside this limit. |
| `LIVE_REQUESTS_PER_DAY` | Shared UTC cap on actual Sarvam request attempts, including polling, speech, chat and retries. Compose defaults to 120. This counter measures requests rather than credits. |
| `ORIGIN` | Browser origin accepted for writes. The local default is `http://localhost:3000`. |
| `DATABASE_URL` | Native backend database connection. Compose supplies separate database URLs for migrations, API, and worker. |
| `WORKER_DATABASE_URL` | Restricted `workeruser` connection for the same PostgreSQL database as the API. The combined supervisor needs both URLs. |
| `BUCKET`, `S3_ENDPOINT` | Private document storage. Compose uses MinIO. An empty endpoint selects local storage for native development. |
| `POSTGRES_PASSWORD`, `APP_PASSWORD`, `WORKER_PASSWORD`, `S3_PASSWORD` | Local service credentials managed through the root `.env`. |

### One-page smoke test

After installing the [backend dependencies](#local-development), run this command from the repository root to verify live Document AI access independently of the web stack. It submits the bundled KFS, checks six fields and their source attribution, and saves a redacted result to `.data/sarvam-kfs.json`.

```sh
MODE=live python -m backend.packages.ai_gateway.sarvam.smoke
```

[KFS receipt](datasets/evaluation/recordings/kfs.json) · [Six-document live run](docs/LIVE_RUN.md)

## Architecture

```mermaid
flowchart LR
    Web["Next.js workspace"] --> API["FastAPI"]
    API --> DB["PostgreSQL · cases, audit, jobs and sandbox ledger"]
    API --> Store["MinIO · private originals"]
    DB --> Worker["Python worker · LangGraph"]
    Worker --> Store
    Worker --> Sarvam["Sarvam · Extract and 105B"]
    API --> Speech["Sarvam · Saaras and Bulbul"]
    Worker --> DB
```

- **Frontend** — Next.js, TypeScript, Tailwind CSS, and PDF.js provide the case queue, evidence viewer, borrower conversation, and reviewer workspace.
- **Backend** — FastAPI and Pydantic validate commands. SQLAlchemy and Alembic manage PostgreSQL access and migrations. Tenant-scoped queries and PostgreSQL row policies protect case records.
- **Investigation** — The worker leases durable jobs and persists LangGraph checkpoints. The model suggests hypotheses using case-scoped facts. Decimal arithmetic, policy checks, reviewer approval, execution, and read-back run in application code.
- **Evidence and reporting** — Extracted fields retain source references. Corrections and borrower responses retain their reported origin. Reports are versioned and filtered by role.

| Path | Contents |
| --- | --- |
| `frontend/` | Next.js application, feature components, and Playwright tests |
| `backend/api/` | HTTP modules, case persistence, access checks, and migrations |
| `backend/worker/` | Extraction, investigation, execution, and verification jobs |
| `backend/packages/` | Sarvam adapters, agent workflows, financial and policy logic, and storage and sandbox integrations |
| `knowledge/` | Regulatory summaries and tool policies |
| `datasets/` | Synthetic source PDFs, fixture generator, and evaluation labels |
| `tests/` | Backend unit, integration, end-to-end, and regression tests |
| `infrastructure/`, `.github/workflows/` | Container setup and CI |

[Architecture details](docs/ARCHITECTURE.md) · [Agent workflows](docs/AGENT_WORKFLOWS.md) · [Database schema](docs/DATABASE_SCHEMA.md) · [API contracts](docs/API_CONTRACTS.md)

## Local development

Use Python 3.12 and Node.js 22. If Compose is running, stop it first to free port 3000.

### Existing local PostgreSQL database

After migration, set `DATABASE_URL` for `appuser` and `WORKER_DATABASE_URL` for `workeruser` in the ignored root `.env`. Use `postgresql+psycopg://` with the same host, port and database for both. With the backend dependencies installed, start both processes from the repository root in a fresh shell.

```sh
.venv/bin/python -m infrastructure.docker.supervise
```

When either URL is set in the shell, the supervisor requires both there. Run the frontend in a separate terminal using the commands below. Railway uses its own private service variables.

### SQLite development

From the repository root, install the backend dependencies and create the local schema.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
export MODE=replay ACCESS_MODE=demo
export DATABASE_URL=sqlite:///.data/local.db S3_ENDPOINT=
export ORIGIN=http://localhost:3000
python -m alembic upgrade head
python -m uvicorn backend.api.app.main:app --no-access-log
```

In a second terminal at the repository root, start the worker with the same settings.

```sh
source .venv/bin/activate
export MODE=replay ACCESS_MODE=demo
export DATABASE_URL=sqlite:///.data/local.db S3_ENDPOINT=
export ORIGIN=http://localhost:3000
python -m backend.worker.worker
```

### Frontend

In a separate terminal, start the frontend. Install the pinned PDF.js assets before running the development server or a native production build.

```sh
cd frontend
npm ci
sh setup-pdf.sh
API_INTERNAL=http://127.0.0.1:8000 npm run dev
```

## Testing

Run the backend suite from the project root with the backend dependencies installed.

```sh
python -m pytest -q
python -m pytest -qs tests/agent_evaluation
```

Run the frontend checks from `frontend/`. Start a disposable Compose stack in replay mode before running Playwright. Playwright defaults to `http://localhost:3000`. Set `EVIDRA_TEST_URL` when using a different test URL.

```sh
npm ci
npm run check
sh setup-pdf.sh
npm run build
npx playwright install chromium
npm test -- demo.spec.ts controls.spec.ts workspace.spec.ts
```

The private browser test uses three one-time invitations. CI provisions these in a separate replay workspace. [CI workflow](.github/workflows/check.yml) · [Private pilot runbook](docs/PRIVATE_PILOT.md)

After exercising cases in a Compose test stack, verify PostgreSQL privileges and tenant isolation under the actual service identities.

```sh
docker compose exec -T api env PYTHONPATH=. python tests/integration/check_postgres.py appuser
docker compose exec -T worker env PYTHONPATH=. python tests/integration/check_postgres.py workeruser
```

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Browser shows **Connecting** | Open the configured origin exactly. `localhost` and `127.0.0.1` are distinct origins. Check `docker compose ps` and API health. |
| API or worker fails to start | Run `docker compose logs --tail=100 migrate api worker`. Check migration completion and consistency between persisted database credentials and `.env`. |
| Live extraction fails | Check the worker error and provider dashboard. DNS failures point to network resolution. HTTP 401 or 403 points to credentials or access. Use **Retry failed sources** where offered. |
| PDF preview fails in native development | Run `sh setup-pdf.sh` from `frontend/` and reload. The source PDF download is also available. |
| Microphone or speech is unavailable | Check browser permissions and speech consent. Type and confirm a reply to continue the investigation. |

## Release status

The 29 December 2026 check passed 91 Python tests. A private Chromium session exercised the deployed Railway application in replay and live modes. Live Document AI extraction processed six synthetic documents. Sarvam 105B investigated the dispute, the borrower checked Hindi and English speech drafts with synthetic audio, and a reviewer approved a simulated task. The browser verified read-back and downloaded the HTML report. [Release audit](docs/RELEASE_AUDIT.md)

The pilot runs on time-limited Railway trial credits. Physical microphone transcription, measured provider billing and real-data use remain outside this verification. [Security boundaries](docs/SECURITY.md) · [Regulatory scope](docs/RULES.md)
