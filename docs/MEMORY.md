# Decisions
Synthetic MSME only. Replay parses source PDF text deterministically, never imports expected answers or claims recorded Sarvam output. Live mode requires an explicit server key. SQLite and local files are confined to local testing. Compose uses PostgreSQL and MinIO. No live banking.
The host blocked shmget, network binds and git initialization. Docker daemon unavailable. Recheck in CI before release.

Use backend/ for FastAPI, migrations, worker and Python packages. Use frontend/ for Next.js, component tests and the browser flows. Keep datasets, knowledge, infrastructure and docs at the repository root. Run Python commands there so namespace packages resolve.

Replay uses one fixed-version PDF per type. Attributed corrections preserve prior fields and invalidate proposals. Human review is required for ambiguous evidence. The demonstration uses one question and one bounded model tool call. An approved adjustment and a verified task are distinct outcomes. Closing an adjustment requires reviewer dispositions. A denial remains reported evidence.

Separate PostgreSQL credentials are configured for migration, API and worker. The local test database does not enforce PostgreSQL roles. LangGraph restores a serialized checkpoint from the case aggregate. Ledger dispatch, fault simulation and read-back share the database with separate commits. This is a simulation of response loss, not a network fault test.

See [progress](PROGRESS.md) for measured results and pending gates. The demo uses switchable identities, process-local rate limiting and redacted diagnostic logs. Production requires independent identity enforcement, provider and regulatory review, persistent monitoring and operational recovery exercises.

The SDK and backend use SARVAM_API_KEY. The prior SARVAM_KEY spelling remains a backend fallback. Preserve existing secrets when preparing local Compose. Never copy the environment into images. The application stays in replay by default. Document AI calls reuse the document ID as the provider idempotency key. The standalone smoke command uses a deterministic key for the synthetic KFS. Keep provider page counts separate from measured credits. Record no live success until the command returns verified evidence.

Failed jobs retain the original source or investigation ID. A retry requires the analyst role and the current case version. Existing confirmed messages remain immutable. Unverified citations and malformed responses cannot supply financial amounts. Display provider confidence only for the original extraction.

For a live KFS check on macOS use Check Sarvam KFS.command. It sets MODE=live only for its Python process. Docker and the web app are independent. Troubleshoot the first failing stage, preserve TLS verification and never log raw network exceptions or provider payloads. The sandbox DNS failure preceded any provider response.

The user's host produced a verified one-page KFS result. It is retained in datasets/evaluation/recordings and excluded from inference. The production-oriented path uses independent worker leases for submit, poll and results, keyed by document ID with the provider reference persisted in the job payload. Keep network inference outside transaction locks. Do not reset the lease claim counter during polling. Recovery checks must prove an obsolete worker cannot commit.

Use ACCESS_MODE=private for separate sessions. MODE controls provider calls independently. The default stays local demo and replay. The live budget counts newly admitted pages in UTC. It does not measure credits. See PRIVATE_PILOT.md for deployment, rotation and limitations.

Live application run 2536bb7dc1d74111bdf9a85c46e91f44 is Closed in PostgreSQL. See LIVE_RUN.md. Provider keys remained server-side. Compose pins the cached MinIO repository digest because the old tag was unavailable. API uses appuser. Live reasoning uses per-case schema enums, a forced inspect function and a 60-second timeout. Do not re-extract this case to replay its report. The live model selected review without borrower clarification. Browser requests must use the configured localhost origin.

## Phase 5 · 25 December 2026

The current six source schemas contain no signed insurance authorization. A positive statement premium with an insurance finding requires one question even if the model suggests review. Preserve the suggestion for audit. Do not infer consent from the schedule, recording permission or a confirmed reply. Confirmed evidence resumes the existing checkpoint with a fresh case version and unchanged document reconciliation. A source correction clears obsolete pending question state. The new live case remains in Review. See PROGRESS.md for the run and exclusions.

The workspace uses a responsive queue and a separate speech hook. Microphone streams stop on exit, drafts stay in the browser until confirmation and replay stays typed. Local test builds need PDF.js installed before Next starts. EVIDRA_TEST_URL can point Playwright at a separate replay origin while the live stack runs.

## Release audit · 25 December 2026

See RELEASE_AUDIT.md for the 18-module assessment. The isolated audit project used replay on port 3108 and was stopped after testing. The regular local stack remains live demo on port 3000. No new Sarvam billing test was performed. Pending review tasks must wait for borrower clarification. New adjustments bind the rule evaluation digest and recheck sources at review, admission and dispatch. The policy version changed. Check pending operations before rolling this change to any other workspace. The current frontend uses available_actions from the analyst detail response, resets reviewer drafts on version change and reads incremental event batches. Keep browser test traces outside Docker contexts.

## Independent evaluation · 27 December 2026

Compose defaults to 120 Sarvam HTTP attempts per UTC day. Migration 003 stores the shared counter. API and worker reserve each attempt before network I/O, including retries, and hosted live mode requires a configured limit and PostgreSQL. The counter does not measure debits. An unconfigured native diagnostic remains independent of the application database. The audit used fresh synthetic PDFs in an isolated bind mount and separate replay and live cases. Live requests returned HTTP 402. Private replay, a worker restart and logical database restoration were verified. See RELEASE_AUDIT.md.

## Unseen synthetic case regression

Hypothesis options now cover rate, tenure, schedule and arithmetic residual findings as well as fees and insurance. Replay selects from those supported options. The unseen-case regression generates PDFs inside a temporary directory and runs them through the real API, storage, worker and parser. It leaves the demo fixtures intact.

## Phase follow-up decisions

The read-only operator catalog is the intake trust boundary. Never parse or send unmatched uploaded bytes to a provider. The quarantine journal retains metadata. Candidate revisions invalidate pending and approved operations while case rows are locked. The original sandbox receipt cannot be redefined by a revised statement.

A borrower message belongs to a specific run and open question ID. Automatic clarification asks at most once per supported issue, while unresolved findings go to staff review. Reviewer follow-up resumes the same case using reported evidence. Read-back recovery never enqueues a dispatch. Existing simulation faults remain deterministic.

Migration 004 stores a bounded set of shared HTTP window counters. Migration 005 stores the hash of an invalidated demo session. Existing deployments apply both migrations before API startup.

For scanned replacements use supported English single-frame PNG/JPEG, the operator catalog, and independent Tesseract output before trusting Sarvam fields. The worker stores no authority from a reported attachment. Keep borrower uploads scoped to their open question and confirm before attaching. The automated authorization, terms, and receipt plan uses a bounded sequence and leaves outstanding issues for staff.

The desktop console uses a persistent navigation rail and a shared content gutter for the toolbar, case library and history. On narrow screens the rail becomes a compact header. Motion respects the system reduced-motion preference.

Railway's private API address is a frontend Docker build argument because Next.js writes rewrites into its production route manifest. Hosted workspaces require persistent evidence storage. Railway bucket clients use virtual-hosted addressing and an existing private bucket. Local Compose retains MinIO bucket initialization.

The native supervisor reads the pair of runtime URLs from the root .env only when the shell supplies neither. Use appuser for the API and workeruser for the worker on the same database. The Railway service is named Evidra-AI. Check the customer trial and usage subscription fields when evaluating hosting costs. The workspace plan label alone did not identify this trial.

Hosted synthetic demo accounts use fixed role email IDs and server-configured digests of generated high-entropy passwords. Account sign-in creates a fresh session under the configured private workspace. One-time invitations remain available.
