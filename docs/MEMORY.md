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

## V2 Phase 0 · 31 December 2026

Retain the v1 modular monolith and schema 005. Keep the entire Ruff 0.17.8 default suite and install the pinned development tool separately. Treat the four v1 characterizations in tests/agent_evaluation/test_v1_baseline.py as limitations to replace in Phases 2, 4 and 5. Stage logs use server-generated trace IDs carried through existing outbox JSON. Keep operational metadata separate from case evidence. Use the test-only Compose overlay for the approved synthetic catalog. The run manifest describes source and environment, while the database query independently verifies the installed migration. No hosted rollout or provider spend in Phase 0.

## V2 Phase 1 · 31 December 2026

Keep cases on V1, including new cases, until an explicitly tested transition is available. Revision 006 restricts engine changes to the migration owner. The V1 worker skips other engines. Core HTTP adapters pass authenticated membership into core/commands.py, which serializes the actor's idempotency key across cases before locking the assigned case. The command service accepts historical request digests for existing retries.

The optional worker projection writes only four append-only tables. It reproduces facts and V1 comparison links without interpreting evidence purpose. The source snapshot, audit transition, reports, V1 graph and sandbox ledger remain authoritative. Projection failures roll back to a savepoint. Backfill can recover missing snapshots without running the graph. Enable V2_SHADOW on both processes only for controlled comparison. Phase 2 owns purpose validation and the catalog interface.

## V2 Phase 2 · 31 December 2026

Keep the source layout, document revision and corrected fact revision independent. Purpose and source locators are persisted in snapshot JSON. No migration after 006 is needed. The model selects allowlisted hypotheses and citations, and the server derives the per-hypothesis evidence sets. Only the statement premium can support an authorization question. No supported field proves consent. The legacy comparison shape is used solely to resume existing checkpoints. An explicit negative entry supports absence only in the covered disclosure field. Operator catalog visibility never grants upload permission. Keep archived sources available to assigned staff when the mount is absent.

## V2 Phase 3 · 31 December 2026

Keep intake exposure separate from the fee-only sandbox correction. A positive insurance deduction can agree with the insurance schedule and still lack consent evidence. Only explicit monthly schedules support the count comparison. Legacy schedules with no frequency record insufficient evidence for that check. The synthetic evaluation generator now supplies monthly evidence. Unreadable credits preserve supported observations but suppress amounts and credits.

Migration 007 pins the demo source and tool policy. Decisions are checked again at proposal, approval, admission and dispatch. No institutional release or compliance sign-off exists. Historical arithmetic remains only for validating saved checkpoints. The fee switch can pause new credits without disabling read-back. Keep the original V1 engine assignment. Phase 4 owns adaptive follow-up routing and 008. Phase 5 owns general allocation and finding dispositions.

## V2 Phase 4 · 31 December 2026

Keep raw response, typed interpretation and request dependencies separate. Request generations are case-wide and survive corrections. Active runs retain their planner mode. PLANNER_MODE controls new runs independently of V2_SHADOW. Shadow compares against the existing route and cannot issue a second question or operation. Reply interpretation is deliberately local and bounded. No additional model spending is authorized. Staff must investigate unresolved reported credit differences. There is no automated conflict clearance. Preserve receipt and lender requests through the Phase 5 disposition work. Migration 009 and multi-credit verification have not started.

## V2 Phase 5 · 31 December 2026

Keep the single supported fee cap separate from intake exposure. PostgreSQL admission serializes claims for a shared transaction component and rejects a second case while an allocation is reserved or verified. A reservation remains frozen until verified or definitively released. Never replace the operation key after a lost response. A pre-009 receipt without explicit allocation evidence needs staff review. The legacy actions route can still request the original supported fee. The new proposals route requires explicit amounts.

Keep escalations open and require a reason plus current source facts for every material decision. The generated sample report shows the fee resolved and insurance escalated. Retain schema 009 and the compatible verifier during rollback. Phase 6 owns durable waits, scheduling, leases and recovery.

## V2 Phase 6 · 31 December 2026

Use immutable worker outputs for detached extraction and investigation stages. Keep sandbox writes and ledger read-back in their existing case transactions. The process pulse, claim generation, operation cutoff and evidence deadlines have different purposes. A lost paid outcome without a saved result requires staff review. HTTP 402 pauses worker traffic in the affected tenant until an operator clears it. Default reminder and escalation intervals of three and four days are synthetic pilot choices.

An agreement replacement preserves the lender request about an unchanged premium. Fee evidence and pending approvals are reconsidered. Historical responses remain immutable and a deadline cannot supply consent. Upgrade the API and worker together after revision 010.

## V2 Phase 7 · 31 December 2026

Keep conditional polling and a single worker consumer. The idle dashboard needs no persistent event connection. Scope cursor comparison to membership, role and all assigned revisions so sibling fee settlements can invalidate detail. A changed detail returns its role-filtered state and incremental event summaries. Preserve replay disclosure on borrower reports while excluding staff calculations and document IDs.

Keep storage writes detached. Only registered, unreferenced expired stage IDs may be swept. Retain same-job references and disable live cross-job reuse without a pinned extraction revision. The worker and voice path reserve tenant and global attempts together. Treat attempts separately from charges. Keep historical full reports readable alongside immutable scoped components.

## V2 Phase 8 · 1 January 2027

Use immutable evidence versions to reconstruct changes. Keep review exposure separate from verified credits. Reviewer operations aggregate assigned work with tenant-wide daily reservations. Missing usage stays unknown. A denial requires independent lender evidence. Consent withdrawal must invalidate in-flight transcription. Migration 011 remains current. Preserve the [evaluation limits](V2_PHASE8_MATRIX.md) when comparing live results. Obtain participant consent before physical capture and clear outstanding gates before deployment.

## V2 Phase 9 preparation · 1 January 2027

The isolated recovery drill uses a random Compose project, an explicit empty environment file, zero live limits, a read-only catalog and an ephemeral loopback port. It migrates once and restores logical backups into a sibling database and bucket. Keep the source intact. Reconcile uncertain operations by their original keys before re-enabling adjustments.

At the start of preparation, the command handler, database save, durable wait, scheduler and worker paths enforced v1 ownership. Shadow comparison can run safely today. Hold a true V2 writer canary until compatible ownership routing and rollback have been exercised. See the [runbook](V2_PHASE9_RUNBOOK.md).

## Phase 9 ownership · 2 January 2027

The [ownership procedure](V2_PHASE9_RUNBOOK.md#workspace-ownership) supersedes the initial V1 restriction. Set one V2 workspace and enable admissions explicitly. Keep the workspace ID when closing admissions. The shared executor locks the case to its stored owner and checks the outbox owner, tenant and lease. Older jobs and proposal digests remain V1 compatible. V2 requires a matching evidence projection through dispatch. Reconciliation remains available when new fee adjustments are disabled. No schema change beyond 011 is needed.
