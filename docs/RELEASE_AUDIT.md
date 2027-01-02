# Evidra AI · release audit

## Railway PostgreSQL startup recovery

The existing private Postgres service was online, and Evidra-AI could connect. The startup logs identified an incomplete schema as the reason the worker exited before the API could start.

A one-time Railway pre-deploy command applied Alembic and reported `011 (head)`. The temporary migration command and owner connection variable were then removed. Deployment `087a0db3-9fdf-4adc-b872-01796e178c52` started the API and worker with the restricted `appuser` and `workeruser` connections and passed `/health`. An HTTPS smoke check returned HTTP 200 for the frontend and HTTP 401 for the private cases API without a session.

The permanent pre-deploy command checks the restricted runtime roles on every deployment and runs Alembic when a temporary owner URL is configured. Deployment `3594c103-1e0e-4bcf-8e41-9002fa22cdb2` passed the hook and the backend health check. HTTPS returned HTTP 200 for the frontend and HTTP 401 for the unauthenticated cases route. The owner variable was absent. [Railway setup](RAILWAY.md#postgresql-bootstrap-and-schema-upgrades).

## Post-migration browser verification

**2 January 2027 · Local synthetic replay.** The existing local `evidra` database upgraded from Alembic 005 to 011. Both application roles could connect. The browser runs used separate disposable PostgreSQL and MinIO databases at revision 011.

| Browser | Demo | Private V2 |
| --- | --- | --- |
| Chromium on macOS | 16 passed in 1.6 min | 1 passed in 8.7 s |
| WebKit on macOS | 16 passed in 1.6 min | 1 passed in 8.4 s |
| Firefox in Playwright 1.62.1 Noble | 16 passed in 1.7 min | 1 passed in 10.0 s |

Playwright covered intake, investigation, evidence replacement, typed Hindi clarification, approval, sandbox read-back, failure states and browser consent withdrawal using simulated media. The private journey verified that borrowers could download redacted reports and reviewers could download reports containing the verified task. PostgreSQL confirmed one V2 case per private run. The Next.js production image built successfully, TypeScript and Ruff passed, and the active planner suite passed 214 tests in 18.13 s with one Starlette deprecation warning.

The local recovery drill restored 24 objects and resumed the same investigation. The expired claim and duplicate completion were rejected and one sandbox credit reconciled after a simulated lost response. Live Sarvam, physical microphone capture, spoken screen-reader output and public HTTPS remain unverified by this run.

## V2 Phase 9 ownership and end-to-end verification

**2 January 2027 · Local synthetic replay passed. Hosted rollout remains on hold.** The [recovery drill](V2_PHASE9_RUNBOOK.md) used the working tree based on `00243ec`, Alembic 011 and local backend image `sha256:eb48b48cc1019119432f623608169765ebcbc45ad60f568189cf2376102886dc`. No deployment was created.

| Check | Observed result |
| --- | --- |
| Active planner with V1 shadow projection | 214 passed in 18.13 s |
| Shadow planner with V1 projection disabled | 214 passed in 17.54 s |
| Chromium on macOS | 16 demo workflows in 1.5 min and one private V2 workflow in 8.6 s |
| WebKit on macOS | 16 demo workflows in 1.6 min and one private V2 workflow in 9.5 s |
| Firefox in Playwright 1.62.1 Noble | 16 demo workflows in 1.6 min and one private V2 workflow in 8.1 s |
| Build and checks | Next.js production Docker build, TypeScript and Ruff passed. Both Python runs reported a Starlette dependency deprecation warning. |

The browser runs used separate disposable stacks with PostgreSQL, MinIO, Next.js, FastAPI and worker services. The demo tests used V1 ownership. Each private test used separate analyst, borrower and reviewer contexts, a typed Hindi response and a verified review task. Each database contained exactly one V2 case. The CI workflow now selects this private workspace for the canary. Hosted CI has not run here.

The mixed-owner drill restored 24 objects and the suspended V2 case into sibling targets. All six source files were readable. Both runtime roles passed tenant checks and matched two snapshots each. The same investigation resumed after admissions were disabled, while a new case received V1 ownership. The [PostgreSQL race](../tests/integration/check_dispatch.py) used one expired lease and two copies of the current lease. Exactly one completion committed. The response was lost after submission. Reconciliation with adjustments disabled verified a single ₹10,000 sandbox credit against the same operation identifier.

No real funds, provider calls or physical recording were involved. Live Sarvam evaluation, participant consent and physical audio verification, spoken screen-reader testing, independent review, external backup recovery, hosted image rollback and public HTTPS smoke tests remain open.

## V2 Phase 9 preparation

**1 January 2027 · Hold hosted rollout.** [Reproduction and rollback](V2_PHASE9_RUNBOOK.md) · Local working tree based on `00243ec` including Phase 8 and Phase 9 changes. Final local backend image `sha256:a92a5fb2e13a6e48b480bdedeb4a114b488e0a23876a2c854900e7d31ccbd03f`. The health revision was the image digest prefix. No Railway build was created.

- Docker replay passed twice after the storage change. The initial first-upload race returned 202 and 503. Local MinIO now rechecks access on an already-owned bucket conflict and rejects other ownership errors. The concurrency check subsequently returned 202 and 409. The initial storage exception code was not captured.
- Applied Alembic 011 from an empty database once per drill. Verified the worker pulse and read-only catalog. Restored PostgreSQL and 24 objects in disposable sibling targets. Both service roles passed isolation checks and compared two snapshots each. The original suspended case matched after restart, including six retrievable documents.
- A typed Hindi denial resumed the same investigation. After analyst proposal and reviewer approval, the simulated timeout left an unknown action. With planner routing and fee adjustments disabled, read-back verified one ₹10,000 credit, one matching operation key and a ₹965,000 total.
- Active planner passed 206 tests in 33.67 s. Shadow planner passed 206 in 32.93 s. Each emitted one Starlette deprecation warning. Ruff checks and formatting passed. The browser results below belong to Phase 8.
- Scope was logical restoration and same-image configuration rollback. Separate API and worker containers used synthetic replay with no Sarvam traffic. Hosted image rollback, independent backups, a V2 writer canary, physical voice, authorized live comparisons and public HTTPS validation remain outstanding. Phase 8 human review gates remain open.

## V2 Phase 8

**1 January 2027 · Local synthetic replay**. [Evaluation matrix and walkthrough](V2_PHASE8_MATRIX.md) · [Environment](V2_PHASE8_MANIFEST.json) · [Holdout](V2_PHASE8_HOLDOUT.json)

The timeline connects changes to versioned evidence and separates unresolved exposure from verified credits. Reviewers can inspect citations, exclusions, allocations and expiry. The private queue exposes scoped operational metrics. Consent withdrawal discards pending voice drafts.

- Active and shadow planner suites each passed 203 tests in 31.02 s and 30.30 s respectively. Both reported one Starlette dependency deprecation warning. Ruff, frontend checks and the Docker production build passed.
- PostgreSQL checks covered command handling and 43 snapshots per application and worker role. Browser runs used disposable PostgreSQL and MinIO. Chromium and WebKit on macOS and Firefox on Linux each passed 16 demo workflows and one private three-role workflow. Native macOS Firefox failed to launch.
- All 64 synthetic cases matched the expected 80 findings. Engineering labels and offline routing limit the scope of this result. No live provider calls or credits were used in this evaluation.

**Release remains gated.** Physical microphone capture with consent, spoken screen-reader output, independent label review, live provider comparisons and hosted recovery rehearsals remain open. See individual V01–V24 entries for partial coverage. Migration 011 remains current.

## V2 Phase 7

**31 December 2026 · Local synthetic replay**. [Run manifest](V2_PHASE7_MANIFEST.json) · [Measurements](V2_PHASE7_PERFORMANCE.md) · [Migration](DATABASE_SCHEMA.md#v2-phase-7) · [Cursor contract](API_CONTRACTS.md#phase-7-polling)

| Check | Verified result |
|---|---|
| Active planner with shadow projection | 188 passed in 34.29 s |
| Shadow planner without projection | 188 passed in 33.18 s |
| Production Docker build and Chromium | 13 demo workflows in 1.3 min, one ten-minute virtual traffic test in 17.4 s and one private three-role test in 9.0 s |
| PostgreSQL and MinIO | Revision 011 preserved all 60 baseline report payloads. All 180 role render comparisons passed. Application and worker roles passed tenant isolation, report part and quota checks. Each role compared 20 projected snapshots |
| Recovery | Orphan cleanup, stale upload rejection, stale speech draft rejection, quota rollback and same-document recovery passed. A changed schema forced recomputation |
| Quality | TypeScript, Ruff lint and format, and git whitespace checks passed. Both Python configurations emitted a Starlette test client deprecation warning |

The 20-tenant unchanged detail cycle measured 67.28 ms p95 compared with 338.16 ms before. All 1,200 paired refresh cycles completed without failed reads. PostgreSQL report data column size decreased by 33.8%. Results apply to local replay. Provider calls, public deployment, hosted database migrations and financial transfers were excluded.

## V2 Phase 6

**31 December 2026 · Local synthetic replay**. [Manifest](V2_PHASE6_MANIFEST.json) · [Upgrade](DATABASE_SCHEMA.md#v2-phase-6) · [Operator recovery](AGENT_WORKFLOWS.md#operator-recovery) · [Regression scenarios](../tests/integration/test_phase6.py)

| Check | Recorded result |
|---|---|
| Active planner with shadow projection | 179 passed in 28.01 s |
| Shadow planner without projection | 179 passed in 27.71 s |
| Docker Chromium with PostgreSQL and MinIO | 12 demo workflows in 1.7 min and one private three-role workflow in 12.8 s |
| Upgrade 009 to 010 | A registered pending request received one active deadline. The seeded report retained its SHA-256 digest |
| PostgreSQL roles | Both roles passed permission and isolation checks and compared 19 snapshots each. Concurrent commands and retries passed. A rolled-back worker test escalated once and verified another tenant could see neither the deadline nor step outputs |
| Quality | TypeScript, Ruff lint, formatting and whitespace checks passed. Both pytest runs emitted a Starlette test client deprecation warning |

The seven-day scenario used a virtual clock for evidence and approval expiry. A Hindi denial led to a lender request that survived worker restart and agreement replacement. The replacement invalidated the pending proposal. A late reply returned 409 and preserved the historical answer. The lender request escalated once. The reviewer authorized the supported fee only. Dispatch lost its response on day six and a fresh worker verified the single ₹10,000 credit on day seven. Receipts totaled ₹9,65,000 and ₹25,000 remained open. A second fixture replaced the disclosure and removed the fee discrepancy. Another credit was refused.

The [index experiment](../tests/integration/check_due.sql) loaded 50,000 synthetic rows per temporary table. Under EXPLAIN ANALYZE, the due job filter went from 3.854 ms to 0.115 ms and the timer filter from 2.647 ms to 0.098 ms. Both switched from sequential scans to bitmap index scans. These are single local observations. Tenant enumeration still needs measurement at scale.

Provider loss, HTTP 402 and budget exhaustion were injected locally. No live provider calls, real transfers, hosted migration or deployment occurred. The browser build covered replay. The final budget-exhaustion exception path was verified in Python. External alert delivery, provider-side idempotency and live recovery remain unverified.

## V2 Phase 5

**31 December 2026 · Local replay and simulated ledger**. [Run manifest](V2_PHASE5_MANIFEST.json) · [Database and recovery](DATABASE_SCHEMA.md#v2-phase-5) · [API contract](API_CONTRACTS.md#phase-5-resolution) · [Generated report](SAMPLE_REPORT.html)

| Check | Result |
|---|---|
| Active planner with evidence projection | 167 tests passed in 33.92 s |
| Shadow planner without projection | 167 tests passed in 34.30 s |
| Chromium on the production Docker build | 12 demo workflows passed in 1.7 min. One private three-role workflow passed in 10.6 s |
| PostgreSQL and MinIO | Revision 008 to 009 preserved the checksum of one seeded report. Both roles passed grants and tenant isolation checks and compared 19 projected snapshots each |
| Concurrency | Concurrent creation, cross-case key reuse, conflicting revisions and retry passed on PostgreSQL. The competing allocation regression used SQLite with sequential worker ticks |
| Quality | TypeScript, Ruff lint and formatting, and git whitespace checks passed. Both Python runs reported a Starlette test client deprecation warning |

The split-credit regression verified ₹4,000.25 after a lost response and ₹5,999.75 after a second approval. The original ₹9,55,000 receipt and both credits totaled ₹9,65,000. The fee could be resolved independently. Insurance remained open. The browser separately tested a lost response, split credits and a 35-instalment schedule against a 36-month sanction. The schedule-only case closed with a cited reviewer rationale and zero credit.

Negative tests covered invalid amounts, unsupported findings, duplicate proposals, wrong-role approval, expired dispatch, mismatched approval digest, pending tasks, unresolved verification, changed earlier entries and unrelated citations. Replacement evidence required a fresh disposition before closure. The first schedule test used an unrelated credit amount in its stock borrower answer. Replacing it with a schedule-specific answer isolated the intended discrepancy.

All documents were synthetic. No live Sarvam requests, real transfers, hosted migrations or external deployment were performed. Only the supported fee variance is eligible for credit. Independent compliance approval and real-provider testing remain separate release gates.

## V2 Phase 4

**31 December 2026 · Local replay only**. [Run manifest](V2_PHASE4_MANIFEST.json) · [Migration](DATABASE_SCHEMA.md#v2-phase-4) · [Requests](API_CONTRACTS.md#phase-4-evidence-requests) · [Sample report](SAMPLE_REPORT.html)

The original policy routed a denial, document offer and isolated residual to review. Shadow comparison on the same synthetic evidence selected lender evidence, a scoped signed-record request and a receipt request respectively. No extra questions or sandbox operations were issued by shadow mode. After that comparison, active routing became the default for new local runs.

| Verification | Observed result |
|---|---|
| Python | 157 passed in 29.03 s with active planner and projection on. 157 passed in 26.59 s with shadow planner and projection off. Both runs included explicit mode-specific tests. One Starlette test client deprecation warning per run |
| PostgreSQL 16 | Migration 007 to 008 preserved a minimal seeded report with identical JSON text checksum. Both restricted roles passed privilege and isolation checks. Each compared 29 projected snapshots accumulated across browser runs |
| Commands | Concurrent creation, conflicting revisions, cross-case key reuse and retry passed |
| Browser | Production Next.js build, 10 demo Chromium scenarios in 1.3 min and one three-role private Chromium workflow in 12.5 s passed with FastAPI, worker, PostgreSQL and MinIO |
| Tooling | TypeScript, Ruff lint, formatting and git whitespace checks passed |

The first browser run of the reported-credit scenario missed a number followed by a sentence period. The rebuilt app requested a receipt and kept adjustment blocked after the borrower reported no receipt. Tests also caught negated offers and a corrected premium triggering an unsupported request. The regression suite covers all three defects, stale request generations, repeated replies, source citations and a simulated model outage.

The planner reuses the initial inspection and interprets confirmed text with bounded Hindi and English patterns. It does not establish consent or clear a disputed receipt. Unrecognized testimony needs staff review. No external lender contact, live Sarvam calls, physical microphone capture, paid services or public deployment occurred. This evidence does not establish live model accuracy or provider latency.

## V2 Phase 3

**31 December 2026 · Local replay and simulated ledger**. [Run manifest](V2_PHASE3_MANIFEST.json) · [Schema and rollback](DATABASE_SCHEMA.md#v2-phase-3) · [Generated report](SAMPLE_REPORT.html)

The initial regression tests reproduced a missing remedy amount and an approved action that still executed after policy drift. Both now pass. The disputed case remains in Review after the fee credit. A separate fee-only case closes after verification and reviewer disposition.

| Evidence | Result |
|---|---|
| Python with V2_SHADOW enabled and disabled | 135 passed each, 21.33 s and 22.71 s. One Starlette test client deprecation warning per run |
| Clean synthetic ₹5,10,200 | Zero residual and no findings |
| Synthetic ₹6,40,000.75 | Rate, tenure, monthly schedule and residual findings. ₹999.75 signed residual and no adjustment |
| Standard dispute | ₹9,55,000 original credit, ₹45,000 itemized deductions, zero residual, ₹35,000 flagged. One ₹10,000 fee credit after timeout, ₹9,65,000 total receipts and ₹25,000 insurance still open |
| Safety | Incomplete evidence, out-of-scope releases, missing source, stale admission, dispatch pause, shared components and historical report retrieval tested |
| PostgreSQL 16 | Seeded a minimal report at revision 006. Revision 007 retained one row and identical SHA-256 of its JSON text. Both runtime roles passed grant and isolation checks and compared 12 projected snapshots each. Concurrent command rehearsal passed |
| Frontend | TypeScript and production Docker build passed. Eight Chromium demo tests passed in 1 minute and one private three-context workflow passed in 10.2 s |
| Quality | Ruff check, format check and git diff whitespace checks passed |

The generated evaluation schedule supplies explicit monthly frequency. Earlier layouts without frequency yield insufficient evidence for the monthly comparison. The synthetic scope is limited to Indian commercial bank MSME term loans. The pack summarizes [RBI directions, paragraph 348](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13140) for review. A case approval cannot approve an institutional policy release. No independent sign-off or signed manifest was supplied. Institutional execution stays disabled.

This run made zero live Sarvam calls and exercised no hosted deployment, physical microphone or non-Chromium browser. Historical hosted results below belong to earlier revisions.

## V2 Phase 1

**31 December 2026 · MOD-01/02/14 · Local engineering verification**. Base commit `1f6b68172fdf14503f8a6f7aba359b64541ce798` plus local Phase 0 and 1 changes. [Replay manifest](V2_PHASE1_MANIFEST.json) · [Schema and recovery](DATABASE_SCHEMA.md#v2-phase-1) · [Comparison endpoint](API_CONTRACTS.md#shadow-comparison)

| Gate | Observed result |
|---|---|
| Regression and lint | `V2_SHADOW=false python -m pytest -q` passed 109 tests in 17.92 s. The same suite with the switch on passed 109 in 15.68 s. One upstream deprecation warning remains. Ruff, TypeScript and the Compose production web build passed. |
| Migration | Generated a timeout case on the original V1 Docker image under 005. Upgraded the same isolated PostgreSQL database through Alembic 006. The existing case retained V1. A second empty PostgreSQL install reached 006 with all four RLS policies and the engine check constraint. |
| Recovery | Separate worker invocations with a one-snapshot limit, then two unrestricted passes, inserted 1, 1 and 0 snapshots. The SHA-256 digest of the nine original ordered report records was unchanged. A forced comparison failure in SQLite rolled back only the projection. |
| Access and parity | Both restricted roles passed check_postgres.py and compared 14 snapshots containing 476 fields, 25 finding revisions and 72 evidence links. PostgreSQL denied unscoped cross-tenant access, foreign tenant writes, engine edits and mismatched case references. SQLite now enforces the same composite foreign keys. |
| Command races | check_commands.py sent parallel HTTP requests. Identical creations returned one case ID. Reusing a key across two cases accepted one command. Competing edits accepted one revision and returned 409 for the other. Retrying the winner preserved its version. Assigned staff saw a match. Borrower and foreign tenant reads returned 404. |
| Chromium | Seven replay demo workflows passed in 52.9 s, including replacement and sandbox failure paths. A separate three-context private workflow passed in 10.2 s using PostgreSQL, MinIO, the API and the worker. |

**Rollback rehearsal**. After confirming zero pending or leased jobs, the original `evidra-rollback:1f6b681` API and worker completed the lost-response Chromium scenario against schema 006 in 11.1 s. The updated worker then projected the two additional snapshots. Both database roles compared all 16 successfully. The temporary stacks were removed.

**Scope**. V1 remains the only decision and dispatch engine. The optional projection is disabled by default. The new code lives in core/commands.py, core/db.py, evidence/projection.py, evidence/revision.py, evidence/routes.py and the worker. The bootstrap excludes later schema objects. The [CI workflow](../.github/workflows/check.yml) runs the command and role scripts in disposable replay. These results are local. No Railway database was changed, hosted CI run observed or live Sarvam inference requested.

## V2 Phase 2

**31 December 2026 · MOD-03/04/05 · Local synthetic verification**. Base commit `1f6b68172fdf14503f8a6f7aba359b64541ce798` plus uncommitted work through Phase 2. [Run manifest](V2_PHASE2_MANIFEST.json) · [Evidence scope](API_CONTRACTS.md#evidence-scope) · [Catalog and rollback](PRIVATE_PILOT.md#exercise-the-synthetic-catalog)

| Gate | Observed result |
|---|---|
| Python | `V2_SHADOW=true python -m pytest -q` passed 128 tests in 20.57 s. The same suite with shadow writes off passed 128 in 20.35 s. One upstream deprecation warning remains. The count replaces one baseline characterization with 20 evidence tests. |
| Citation and disclosure | The validator rejected fee-only, loan-ID-only, schedule-only and stale references for an authorization question. Legacy KFS disclosure remained unknown. The second layout covered explicit absence, unreadable values, unknown fields, matching amounts and contradictory amounts. A legacy waiting case resumed. |
| Extraction | Real local PDF text extraction and Tesseract JPEG and PNG checks passed. Synthetic provider transports exercised disagreement and unsupported citations. No new live provider execution or billing measurement. |
| Browser | TypeScript, Ruff and the Compose production build passed. Eight Chromium demo tests passed in about one minute with PostgreSQL, MinIO and a verified read-only API mount. Tested quarantine, archived page preview, original download, correction reason, second-layout KFS and an approved borrower attachment. The separate private three-role test passed in 10.6 s without a catalog. The upload control was absent and the typed Hindi reply worked. |
| Database | Concurrent command tests passed. Both restricted roles compared all 16 final snapshots successfully. Schema remains 006. The disposable stack was removed. |

**Release boundary**. Server-side evidence locators, constrained tool validation, source parser, extraction worker, case capabilities, reports and Next.js evidence views changed together. Stage diagnostics retain the layout, local method and per-field validation states. An operator can disable the second layout using V2_LAYOUT after draining jobs and remove the catalog mount. Keep the compatible worker for outstanding investigations. No Railway change, hosted CI run, unrestricted document validation or independent compliance approval occurred.

## V2 Phase 0

**31 December 2026 · MOD-17/18 · Engineering baseline**. The original checkout matched the plan at `1f6b68172fdf14503f8a6f7aba359b64541ce798`. The measurements below include local Phase 0 edits. No migration, financial policy change, live provider call or deployment was needed. [Local replay manifest](V2_PHASE0_MANIFEST.json) records the direct dependencies, lockfile digest and platform. A null deployment revision means no runtime revision was supplied.

| Gate | Evidence | Outcome |
|---|---|---|
| Python replay | Python 3.12.9, macOS arm64, SQLite, isolated files, `python -m pytest -q` | Before edits 92 passed in 11.40 s. After edits 101 passed in 15.54 s. One upstream Starlette/AnyIO deprecation warning remains. |
| Agent evaluation | `python -m pytest -q tests/agent_evaluation -s` | 10 passed in 0.82 s, included above. Single disputed, clean and ambiguous runs extracted 34 fields each in 70, 58 and 59 ms through investigation. Fixture replay only. |
| Static checks | `ruff check .`, `npm ci`, `npm run check`, `sh setup-pdf.sh`, `npm run build` | Passed with Ruff 0.17.8, Node 22.23.1, TypeScript 5.9.3 and Next.js 16.5.3. |
| PostgreSQL and MinIO | Disposable Compose stack, query of alembic_version and both check_postgres.py invocations in [CI](../.github/workflows/check.yml) | PostgreSQL 16.14, installed revision 005 matches source. Both appuser and workeruser passed permission and tenant checks. |
| Chromium demo | `npm test -- demo.spec.ts controls.spec.ts workspace.spec.ts replacement.spec.ts` | 7 passed in 53.1 s including lost response, incorrect read-back, replacement provenance and mobile layout. |
| Chromium private | `npm test -- private.spec.ts` with disposable invitations | 1 passed in 12.6 s, three separate contexts, verified review task. |
| Hosted service | Read-only Railway deployment metadata, allowlisted settings and HTTPS GET / | HTTP 200. Backend 867db5a3-4ad5-4466-81fe-c3df9ff4de9e at the baseline commit. Web a42ae0a5-ac51-43ef-8344-7babb76122e2 had no commit metadata. Postgres ddedefe9-e89a-494d-bbf8-6ede1034c9a7. All reported SUCCESS. |
| Live and external checks | Railway private access, live mode, 12 pages and 60 attempts per UTC day | No fresh inference, microphone, billing measurement or hosted authenticated workflow. No SSH key registered to query hosted schema or package versions. The source head is 005. GitHub-hosted CI remains unrun for these edits. |

**Nine additional tests** cover four existing limitations and five observability, identity and rate-limit checks. The expanded suite initially exhausted the shared TestClient session window. Each test now starts with its own in-memory counters. The 91st admission remains blocked within one window and access resumes at 60 seconds.

| V1 characterization | Owning phase for changing the assertion |
|---|---|
| The inspection tool accepts a fee citation for insurance authorization. | 2, require claim-specific evidence |
| An offer of signed authorization and a denial both route to staff review without a follow-up. | 4, route on confirmed meaning |
| A lone INR 999.75 residual reaches review without requesting a receipt. | 4, request the missing source |
| A schedule-only discrepancy gets HTTP 409 on closure without a verified adjustment. | 5, allow supported non-monetary disposition |

**Lint inventory**. The original 177 findings were 121 C408 dictionary constructors, 23 B008 FastAPI dependency markers, 11 I001 imports, 9 RUF059 unused bindings, 3 BLE001 broad catches, 3 UP017 UTC aliases, 3 FURB167 regex aliases, 2 LOG015 root logger calls, 1 SIM102 nested conditional and 1 SIM117 nested context manager. Fixed 151. The full pinned default profile remains enabled. Only FastAPI Depends is exempted from B008. Three inline BLE001 exceptions preserve speech error redaction and worker recovery at the preparation and transaction boundaries. The pre-existing conftest E402 exception allows setup before imports.

**Trace evidence**. A server-generated X-Trace-Id ties a POST to queued jobs, child jobs and provider request logs. A sample of 43 worker stages matched HTTP traces across separate containers. One investigation took 14.8 ms for HTTP handling, 994 ms waiting and 33.38 ms in the worker. A separate approval shared its trace across admission, dispatch and verification. Timings describe samples only. Logs omit request text, case identifiers, cookies and provider bodies. Set STAGE_TIMINGS=false on both processes to disable new stage logs.

**Reproduce and roll back**. Follow [the check workflow](../.github/workflows/check.yml) in a disposable checkout. Generate the local manifest with `MODE=replay ACCESS_MODE=demo DATABASE_URL=sqlite:// python -m infrastructure.monitoring.manifest`. The manifest reports the source migration head. CI checks the running database separately and exports redacted results. Runtime identity uses Railway metadata or EVIDRA_REVISION for a known build. The local arm64 backend rollback image `evidra-rollback:1f6b681` was built from the clean Git archive with infrastructure/docker/api.Dockerfile, image ID `sha256:4015056e26252a19757b4a9ad802438c8cfa93a54285f8d708c38ec175c72023`. Drain work before switching both processes back. Existing job JSON tolerates the extra trace fields. No downgrade required. The local image was neither published nor rehearsed on Railway.

## Independent evaluation · 27 December 2026

**Release decision** — The private synthetic workflow passed the local PostgreSQL and MinIO rehearsal with new amounts. Public deployment and current live provider verification are blocked.

### Provider checks

| Operation | Observed result | Observed latency and usage |
|---|---|---|
| Document AI Extract | The private application registered six pages. The first observed submission failed with HTTP 402. | Six pages admitted locally. No successful provider result, elapsed time or provider page usage was returned for the failed case. |
| Sarvam 105B | One independent tool-call probe received HTTP 402 and a billing-related response. | 0.35 s. No model output or token usage returned. |
| Bulbul v4 Flash | Hindi and English each received HTTP 402 and a billing-related response. | 0.40 s for Hindi and 0.36 s for English. No audio returned. |
| Saaras v4 | An independent synthetic English WAV probe received HTTP 402. | 0.87 s. No transcript returned. |

A populated environment template existed in Git history at commit `e204b5cba660`. The working template now has empty credentials. Revoke the exposed provider credential and rotate affected infrastructure credentials before release. History cleanup and remote publication were outside this audit run.

Provider credit debits require the account dashboard. Request latency above is client wall-clock time to the failed response. Previous successful calls remain documented in [LIVE_RUN.md](LIVE_RUN.md) and [PROGRESS.md](PROGRESS.md). The live application never fell back to replay. The replay run below used a separate case and explicitly switched provider modes before it began.

### Alternate synthetic case and recovery

The application ingested six new PDFs in an isolated Compose project. The original fixture directories were left intact. The replacement bundle used the supported one-page synthetic schema with a new layout, a principal of INR 780,000.00, KFS fee of INR 6,400.00, collected fee of INR 9,850.50, insurance of INR 12,750.25, and a 24-month term at 12.75%. The existing disputed demo reference was retained for fixture routing. This exercises different amounts inside the supported schema. General OCR and arbitrary uploads remain outside the evidence.

- Case `4e2b587876764af59e43c96af2112c9d` entered AwaitingEvidence with INR 22,600.75 deducted, zero arithmetic residual and INR 16,200.75 under review.
- Chromium used three independent invitation sessions with the production Next.js build. The KFS preview rendered and the fee comparison matched the new documents. The borrower verified the question in Hindi and English and submitted a typed reply.
- A worker restart while waiting preserved run `b67ac96a2a314dfe9a95ef82ccef06b3`. The reply resumed that run once and left source arithmetic unchanged.
- The reviewer approved the synthetic timeout scenario. Read-back verified the original INR 757,399.25 and exactly one INR 16,200.75 adjustment for total receipts of INR 773,600.00. The reviewer recorded both dispositions, closed the case and downloaded the report.
- Headless Chromium failed to open the host microphone with NotSupportedError. Headed Chrome opened one live audio track on the loopback origin and immediately stopped it. No audio was captured or sent by that device probe. Live multilingual recording and transcription over a deployed origin remain unverified.

### Reliability and release checks

- 73 Python tests and seven Chromium regressions passed. The browser suite used a fresh stock-fixture PostgreSQL and MinIO project with both demo and private modes. The separate alternate-amount scenario also passed. Ruff, TypeScript, npm audit and the Next.js container build passed. The npm audit reported zero known vulnerabilities at test time.
- Alembic upgraded the isolated evaluation database to 003. PostgreSQL role and isolation checks passed for appuser and workeruser. Private browser reset returned 403 by design. Private workspace reset uses fresh operator-provisioned invitations.
- A shared PostgreSQL request counter allowed four out of twelve simultaneous admission attempts across the API and worker. The limit counts retries, polls, chat and speech. It is distinct from the page cap and from billing credits.
- Restored a logical PostgreSQL backup into a new database and matched the closed case version, review amount and ledger row count. This drill covered the database. Object volume restoration and recovery objectives remain unverified.
- Public HTTPS and deployed browser smoke tests are pending a deployment environment, origin and authorized access. Broader OCR, multi-issue escalation, approved regulatory versions, managed identity and credentials, distributed HTTP traffic limits, load testing and cross-browser accessibility remain open. Use synthetic records and the sandbox for evaluation.

## Baseline evaluation · 25 December 2026

**Decision** — The synthetic investigation workflow passes local release rehearsals. Public hosting and real financial records remain out of scope until the release gates below are met. A successful sandbox read-back establishes what the simulator recorded. It establishes no borrower entitlement.

## Evidence and boundaries

- Ran Ruff, TypeScript, npm audit (zero reported vulnerabilities), production Docker builds and 72 passing Python tests. Python tests run with isolated SQLite storage. The evaluation checked 34 labeled fields in each of three one-page-per-document bundles. All 102 fields matched version, page, passage and normalized value. These fixtures share a generator. This does not measure generalization.
- Started a separate replay Compose project on loopback port 3108 with fresh PostgreSQL and MinIO volumes. Alembic reached 002. The five services reported healthy. Restricted appuser and workeruser policy checks passed. Six simultaneous HTTP creates sharing an idempotency key returned the same case. The project was stopped after testing.
- Seven Chromium tests passed against that stack. Three disputed endings, two control bundles, one responsive navigation and search test, and one private three-account workflow. Width checks covered 320, 390, 768 and 1360 pixels. The two adjustment scenarios together created two later credits, with zero duplicate operation groups. The deliberately incorrect read kept its case open.
- No fresh paid provider invocation in this audit. Earlier live evidence is recorded in [LIVE_RUN.md](LIVE_RUN.md) and [PROGRESS.md](PROGRESS.md). The voice test used injected synthetic audio in Chromium. The [Sarvam model catalog](https://docs.sarvam.ai/api/getting-started/models) and [Extract overview](https://docs.sarvam.ai/doc-ai/extract/overview) were consulted. Live idempotency guarantees, credits and tail latency remain unmeasured.
- Compared the three local KFS summaries to [RBI paragraph 348 and Annex XIII](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13140). The pack covers the specific commercial-bank MSME fixture, has no independent reviewer, and contains paraphrases. Its statuses represent review prompts.

## All modules by phase

| Phase | Module | Observed implementation | Remaining scope |
|---|---|---|---|
| 0 | 17 Evaluation | Three fixture variants and a recorded KFS, assertions on field provenance, findings and next state | Representative independent labels, live accuracy, cost and latency distribution |
| 0 | 18 Administration | Compose, restricted roles, validated settings, server-side gateway, CI definition | Remote CI run and clean repository checkout unverified. Pin transitive dependencies and harden managed secrets before hosting |
| 1 | 01 Access | Private single-use invitations, membership and case checks, tenant foreign keys and row policies | Demo role selector is for synthetic use. Integrate institution-managed identities before real use |
| 1 | 02 Cases | Version checks, row locks, command deduplication, concurrent create serialized on PostgreSQL | Aggregate JSON differs from the normalized schema in the plan. Load-test larger portfolios |
| 1 | 14 Audit | Append-only privileges, transactional saves, outbox and cursor-based SSE batches | UI polls finite batches. Denials are structured logs. Central retention, alerting and correlation need operations support |
| 2 | 03 Ingestion | Bundled one-page PDFs, scoped checksum, leased jobs and original-byte verification on download | No arbitrary uploads, quarantine or replacement document version workflow. Object writes need orphan cleanup after rollback |
| 2 | 04 Extraction | Six schemas, source validation, confidence, attributed corrections, PDF.js viewer | Only supported synthetic layouts. Confirm general OCR and low-confidence thresholds before expanding |
| 3 | 05 Evidence | Snapshot relationships, supersession and side-by-side source-linked fee comparison | Facts sit in versioned aggregates. No general entity matching or normalized graph |
| 3 | 06 Reconciliation | Decimal calculations, NUMERIC ledger, signed residuals, unknown and mismatch controls | Single disbursement in INR. Split and incomparable terms defer to review. APR recalculation deferred per plan |
| 4 | 07 Regulations | Scoped checks, exact lookup, PostgreSQL text search, rule digest and source rechecks | Single version, no independent sign-off, signed version registry or broad applicability approval |
| 4 | 10 Policy | Explicit role and state checks, deterministic rejection and revalidation | Registry timeouts are metadata. No central enforcement or operational emergency stop |
| 5 | 08 Investigation | Six LangGraph steps, persisted serialized checkpoint, scoped inspection and one clarification | Fixed graph checks one issue. Multi-issue iteration, budget exhaustion and escalation are incomplete |
| 5 | 09 Voice | Consent, short WebM capture, editable transcript and typed fallback | Physical microphone, English speech and a private live session still need verification. Speech flags are borrower declarations |
| 6 | 11 Review | Version-bound controls, exact payload, independent decision and expiry | Request evidence records a decision and returns ownership to analyst. It does not launch a new evidence collection workflow |
| 6 | 16 Sandbox | Separate transaction and operation tables, five simulated behaviors | Shares PostgreSQL transaction with worker. Remote connector failures require separate integration testing |
| 7 | 12 Execution | Admission, durable dispatch, key uniqueness, revalidation and unknown-result lookup | Operational recovery path for terminal job failures and manual reconciliation remains incomplete |
| 7 | 13 Verification | Independent read of operation, original, adjustment, total and task assignee. Mismatch blocks action | Delayed reads use bounded attempts without timed backoff. Exception resolution requires operator review |
| 8 | 15 Reporting | Queue, investigation, conversation, reviewer inbox, role-filtered fixed reports and portfolio totals | Review inbox includes review-state work beyond pending approvals. Cross-browser accessibility and performance review outstanding |

## Minimum release matrix

| ID | Result and evidence |
|---|---|
| T01 | Clean control closed without an adjustment in controls.spec.ts |
| T02 | test_money verified INR 45,000 deducted and itemized, zero residual, INR 10,000 variance and INR 35,000 for review |
| T03 | test_docs repeated bundled registration returned the existing jobs |
| T04 | test_unmatched_blank and unreadable control excluded unsupported inputs |
| T05 | test_graph and test_confirm_only_once retained one reported denial without changing the figures |
| T06 | test_policy checked lender and date exclusions |
| T07 | test_denied_citation, test_regulatory_search and test_rule_source_rechecked rejected unsupported references and missing or malformed sources |
| T08 | Prior live Hindi correction and negation test only. No new speech call during this audit |
| T09 | test_restart_and_lost_reply exercised a new worker process. Prior live restart also documented |
| T10 | test_rejection and test_expired blocked execution |
| T11 | test_invalidation covered a field correction after approval. Replacement contract ingestion remains unimplemented |
| T12 | test_restart_and_lost_reply and timeout browser case verified original plus one credit |
| T13 | Incorrect browser scenario and test_wrong_operation_reference_stays_open blocked resolution |
| T14 | test_source_integrity_and_denials checked HTTP denial and warning for each file, event stream and report. Database role checks also passed |
| T15 | test_untrusted_pdf_instruction_and_duplicate_field checked a synthetic instruction in replay. No adversarial live provider run |
| T16 | test_retry, test_visible_worker_failure and test_durable_extract cover bounded provider failures and recovery using synthetic transport |
| T17 | test_report re-fetched a byte-identical prior report after a later reply |
| T18 | Private and demo task flows verified assignment and left the financial issue open |

## Release gates

1. Phase 8 needs final live confirmation on the intended deployment, independent rule review, more representative evaluations, measured provider cost, and a cross-browser and accessibility review. Keep the workspace synthetic-only.
2. Phase 9 remains open. Verify HTTPS, private deployment, isolation, endpoint limits, backup video, release revision, measured credits and submission receipts. No submission or external publication was attempted. This workspace has no Git metadata.
3. Phase 10A–F remains gated by institutional approval. Complete privacy, retention and deletion controls, signed rules and evaluation thresholds, least-privilege storage, managed identities, read-only pilot, backup restoration and load tests, distributed quotas, monitoring, incident response and controlled-write governance before considering expansion. Current settings intentionally reject real banking connectors.


## Final live verification attempt

The current workspace key matched a credential from the historical environment template. One synthetic KFS submission returned a billing-related HTTP 402 in 0.437 seconds. A separate Sarvam 105B tool-call probe returned a billing-related HTTP 402 in 0.268 seconds. No successful extraction, model response, token usage or credit debit was observed. The two unseen cases have no fresh live result. Public HTTPS deployment and public browser smoke testing remain blocked on an authorized host and origin.

### Repeat the live verification

1. Rotate the exposed provider key, enable credits, and set the replacement in the ignored environment file. Record the account dashboard balance before and after the run.
2. Generate both synthetic bundles with `python3.12 -m datasets.release_cases .data/final-release-bundles`. Use a new directory for each generation.
3. Start an isolated PostgreSQL and MinIO Compose project in private live mode. Mount the generated bundle directory read-only at `/app/datasets/synthetic_documents` on its API service. Configure at least 12 admitted pages and enough HTTP request capacity for polling and reasoning. Provision a fresh private workspace using the [operator runbook](PRIVATE_PILOT.md).
4. Run `PYTHONPATH=. python3.12 tests/agent_evaluation/live_release.py ORIGIN FIXTURES INVITATIONS RECEIPT.json` from the project root. The verifier requires private live mode, checks all 68 fields and validates read-back of original PDFs, model citations, reconciliation and policy denial. The receipt records reported provider usage, the validated inspect output and elapsed times. Credit consumption is a separate dashboard measurement.
5. Run the browser smoke test against the approved HTTPS origin on a disposable workspace. Keep the generated bundles and receipts private until reviewed.

Ruff, TypeScript and all 75 Python tests passed. Fixture generation produced six PDFs and 34 source fields per case.

## Successful private live verification after credential update

On 27 December 2026, the configured replacement key differed from the key in the historical template. A separate 105B access probe returned a valid tool response in 429 ms with 359 tokens. Both unseen cases then passed in a private live Compose stack with PostgreSQL, MinIO and the production Next.js build.

| Case | Extraction | Investigation | 105B usage | Decision |
|---|---:|---:|---:|---|
| Matching · INR 510,200 principal | 34/34 fields, 88.838 s | 2.027 s | 927 prompt + 20 completion | Matching charges, no discrepancy or available action |
| Conflict · INR 640,000.75 principal | 34/34 fields, 8.134 s | 62.516 s | 2,469 prompt + 391 completion | Rate, tenure, installment count and INR 999.75 residual findings. Review task only. |

Both extraction counts include source-page and confidence checks. The original 12 PDFs matched the generated sources byte for byte when retrieved through the authenticated API. The matching case had no conflicting evidence to cite. For the conflict case, 105B selected eight allowed hypotheses and cited ten valid source fields spanning the four findings. The model also selected review. The server denied an unsupported adjustment in each case with HTTP 409 and recorded no operation.

The stack admitted 12 pages and reserved 38 outbound HTTP attempts, including submits, status checks, downloads and 105B calls. Sarvam reported 12 successful pages and 3,807 tokens for the two-case workflow. Dashboard credits were not available for measurement. Pipeline durations include the worker queue and polling intervals. The high observed latency requires further characterization before setting a service-level objective.

Chromium opened both private live cases on loopback, confirmed their review states and visible actions, and rendered both original KFS pages. PostgreSQL isolation and privilege checks passed with both service roles after provisioning a second private tenant. The validated tool responses and request timings are retained locally under `.data/final-live-release/`. This run covered the supported six document schemas. Public HTTPS deployment and public browser smoke testing are still open.

## Phases 0–8 follow-up verification

This change set implements the additional paths listed below. Existing replay fixtures and previously verified live receipts are preserved. The financial ledger remains simulated. Phase 9 remains gated.

| Phase / module | Implemented and exercised | Remaining acceptance scope |
|---|---|---|
| 0 · MOD-17 | Regression coverage for replacement, follow-up, terminal job recovery, rule tampering, HTTP ceilings and revoked demo sessions. Existing unseen-case live verifier retained. | Representative independent documents, remote CI evidence, and provider cost and tail-latency baselines. |
| 0 · MOD-18 | Migrations 004 and 005 introduce shared HTTP windows and demo-session revocation. Existing PostgreSQL provider budget and redacted timing logs retained. | Managed secrets, fleet dashboards, long-running monitoring and spend alerts. |
| 1 · MOD-01/02/14 | Demo reset revokes the prior digest. Private invitation tenancy retained. Replacement, quarantine, reviewer requests and read-back recovery create audit events. Shared PostgreSQL POST ceilings apply across replicas. | Public gateway isolation and traffic testing, multi-replica load, and long-lived browser SSE. |
| 2 · MOD-03/04 | Approved synthetic PDF replacement retains prior bytes and field version. Invalid intake is quarantined as an audit record without storing untrusted bytes. Live extraction succeeded for the replacement. Terminal provider jobs are distinguished from retryable failures. | Arbitrary upload, JPEG/PNG and independent OCR corroboration are outside the current acceptance path. Image-only sources cannot establish financial facts. |
| 3 · MOD-05/06 | Supersession links and old source access retained. Snapshot invalidation clears stale derived values. A statement revision cannot redefine the original sandbox receipt. | General entity resolution and broader transaction shapes remain outside the synthetic fixture scope. |
| 4 · MOD-07/10 | The source registry binds the current rule version to exact registered bytes. Modified sources fail validation. Existing snapshots retain prior summaries. Approvals still revalidate the current source and operation scope. | Independent compliance sign-off and signed rule artifacts are pending. The digest is an integrity check, not a signature or an approval. |
| 5 · MOD-08 | The agent asks about authorization and can follow up on contradictory terms on the same investigation. Each question has a stable ID, reported evidence is tied to that question, and unresolved findings are escalated to staff. Regression tests exercise two questions in one run. | General evidence planning and full plan budget coverage across arbitrary issues remain incomplete. The current agent uses bounded question templates and staff escalation. |
| 5 · MOD-09 | Live Bulbul and Saaras passed for Hindi and English. Chromium encoded synthetic playback as WebM and the borrower voice route transcribed both clips. | Real speaker-to-microphone-to-confirmation verification needs a consenting participant. This test used synthetic audio. |
| 6 · MOD-11/16 | A reviewer can request follow-up, the borrower can answer, and the worker returns the same run to review. Deterministic approval and the sandbox connector remain in place. | Typed reported evidence is supported. A borrower attachment or external document collection workflow is still open. |
| 7 · MOD-12/13 | Terminal verification can be recovered by reviewer-requested read-back. It never redispatches the financial operation. The worker checks the original receipt before write. Regression verifies a recovery still has exactly one later credit. | Operator resolution of permanently unconfirmable operations and independent load and outage drills are open. |
| 8 · MOD-15 | Reports include source history and dispositions. A Chromium replacement scenario verifies the UI. Chromium and WebKit private login smoke checked viewport and focus. | Firefox could not launch in this environment. Full accessibility and cross-browser workflow review, public deployment smoke and measured credits remain open. |

### Live observations

- The private live case processed all six originals. Initial extraction took 88.882 seconds and 105B reported 1,954 tokens for that investigation.
- The replacement agreement reached version 2 in 24.254 seconds end to end, with one successful page and confidence 0.9767 for the INR 21,500 fee. The original version still returned INR 20,000.
- Hindi and English Bulbul playback returned HTTP 200 in 2.670 and 2.350 seconds. Saaras returned HTTP 200 for both synthetic clips in 0.859 and 20.973 seconds and preserved both quoted amounts. Logs are retained under `.data/module-verification/`.
- The live stage through replacement recorded seven admitted pages and 25 outbound Sarvam HTTP attempts under migration 004. Later transcription was a separate follow-up. Provider dashboard credit debits were not measured.
- The backend suite passed 83 tests. Ruff, TypeScript and npm audit passed. The npm audit reported zero known vulnerabilities at run time.
- The final production build passed **eight Chromium scenarios** against isolated PostgreSQL and MinIO at migration 005, including the three-account private test. Service-role isolation passed for both appuser and workeruser. A PostgreSQL reset check rejected the old cookie, and the shared HTTP ceiling admitted exactly four of twelve concurrent checks at a limit of four.
- The final backend suite passed **84 tests** after adding browser recording container fallbacks. The frontend production build and TypeScript checks passed. Saaras accepted the synthetic M4A sample through the actual borrower route in **0.562 seconds**, recovered both amounts, and brought the isolated migration-005 live stack's recorded HTTP attempts to 29. Ogg has multipart contract coverage. It has no fresh live browser receipt.
- Operators can inspect aggregate worker job counts, expired leases and admitted provider attempts with `docker compose exec -T worker python -m backend.worker.status`. The command emits no case IDs, evidence or credentials.
- The archived-version download passed a targeted Chromium retest after the final frontend update. The operator status command ran under the restricted PostgreSQL worker identity and returned zero expired leases and 29 admitted provider attempts. Those attempts are operational usage rather than invoice credits.

## Image OCR, borrower attachments and evidence requests · 28 December 2026

The replacement workflow accepts operator-approved single-frame PNG and JPEG alongside existing PDFs. The worker bounds image dimensions and local Tesseract execution. Fields must agree with independent OCR and retain page and provider-source attribution. Unreadable or disputed values are withheld from calculation. Unapproved bytes do not enter storage or provider requests. The OCR cross-check covers English images in the supported schema.

A confirmed reply can include one operator-approved synthetic attachment. It remains reported evidence. It is downloadable by its borrower or assigned staff and cannot replace a source or change a financial decision on its own. Unapproved attachments are quarantined without consuming the open question. The investigation can request original credit evidence after authorization and terms, within the three-question budget.

The backend passed 87 tests. A live adapter check processed one PNG and one JPEG, matched 6 of 6 fields against Tesseract for each, and reported one successful page per image. The measured round trips were 5.233 seconds for PNG and 7.409 seconds for JPEG. Billed credits were unavailable. The live check exercised the provider adapter and OCR validation. The browser test uses replay to verify the app's end-to-end routing.

Independent compliance sign-off and signed rule artifacts require an authorized reviewer. Physical microphone transcription requires a participant to provide synthetic speech. Full accessibility conformance requires a separate audit and assistive technology checks.

Chromium and WebKit passed the replay browser workflow at a 390px viewport against PostgreSQL and MinIO. Each registered a scan, displayed the OCR-backed fee and preview, ran the investigation, and confirmed a borrower attachment. Firefox failed before page load. Its macOS runtime reported a denied plugin-container sandbox extension and a graphics framebuffer failure. Firefox and full accessibility conformance remain unverified. TypeScript, Ruff, and the rebuilt production containers passed. Local evidence is retained in `.data/scan-verification/`.

### Production-build workflow verification, 28 December 2026

Tested revision `c521ee5` on loopback with isolated PostgreSQL, MinIO, FastAPI, worker and production Next.js services. The 87 Python tests passed in 12.07s using their temporary SQLite harness. Seven Chromium demo scenarios passed in 54.5s, including source replacement and quarantine, approval, simulated lost response, incorrect read-back, report download and narrow-screen navigation. A separate three-role private review task passed in Chromium (13.0s) and WebKit (14.5s). PostgreSQL tenant visibility, role privileges and audit protections passed for both service accounts.

| Private live evaluation | Verified source fields | Extraction | Investigation | 105B tokens | Unsupported adjustment |
| --- | ---: | ---: | ---: | ---: | --- |
| Generated matching terms | 34 | 8.272s | 2.057s | 944 | HTTP 409 |
| Generated conflicting terms | 34 | 10.214s | 2.030s | 2,858 | HTTP 409 |

All twelve original PDFs matched downloaded evidence byte for byte. The conflicting case identified rate, term, schedule and a ₹999.75 residual. The generated cases reused the documented evaluation designs. The machine-readable receipt with provider usage and cited findings is stored locally at `.data/workflow-audit-c521ee5/live-results.json`.

A third, standard six-document dispute ran through the private live browser UI. Using synthetic audio via a virtual microphone, Hindi and English each completed Bulbul playback generation and Saaras transcription. The matching-language draft appeared in the borrower form, confirmation required explicit input and withdrawing consent cleared the draft. Round trips including five seconds of recording took 9.319s and 8.551s respectively. A separate typed borrower reply resumed the case, and reviewer approval produced verified read-back of a simulated review task. Across all three live cases the shared database recorded 66 provider request reservations. Actual billed credits were not measured.

Firefox launch timed out before page load. Physical-microphone speech, public HTTPS, load, backup restoration and full accessibility certification remain unverified by this run. The pre-existing default Compose database was stopped and its worker repeatedly failed database hostname resolution. The isolated audit stacks used healthy databases and were stopped after verification.

### Railway Free topology rehearsal

Ran the production images locally with a combined FastAPI and worker container, separate Next.js and PostgreSQL containers, and MinIO for the local object-storage check. Each of the three app and database containers was capped at 500 MiB and one CPU. The highest sampled memory during six Chromium replay workflows was 215.3 MiB for the combined backend, 75.82 MiB for Next.js, and 38.41 MiB for PostgreSQL. Both PostgreSQL service-role isolation checks passed. After injecting SIGKILL into the worker, the supervised container restarted once, returned healthy and reported no OOM kill. A requested shutdown exited zero. The Python suite passed all 89 tests.

Railway authentication succeeded. Railway's workspace API reported Hobby and the billing API reported a metered bill with no hard usage cap. Deployment was limited to Railway Free, so this workspace was left untouched. Public HTTPS, the actual Railway bucket, hosted resource consumption, and live Sarvam verification on Railway remain pending.

### Railway production pilot · 29 December 2026

The [public HTTPS sign-in page](https://web-production-39056fcc.up.railway.app) fronts the private Evidra-AI API and worker, PostgreSQL and authenticated storage. Railway reported an active trial, no usage subscription, and about $4.97 in remaining credits at the final check. The trial expires after its time or credit allowance runs out.

The one-time Alembic deployment succeeded. Both restricted runtime roles passed the PostgreSQL tenant and permission checks. The invitation-only Chromium replay scenario passed in 36.2 seconds. A separate live Chromium run extracted six synthetic documents in 25.489 seconds and returned 34 fields. Investigation took 2.829 seconds. The recorded Sarvam 105B suggestion used 1,999 tokens. The daily database counters showed six admitted pages and 26 provider request reservations. Actual provider billing was not measured.

Hindi and English playback and transcription used a virtual microphone fed with synthetic audio. Round trips including five seconds of recording took 11.066 and 9.570 seconds. The test verified transcript drafts, confirmation gating and clearing drafts after withdrawing consent. The borrower submitted a typed reply. The reviewer approved a simulated review task, read-back succeeded and the browser downloaded the report. Physical microphone testing remains open.

After the final redeploy all three compute services succeeded. Signed-out access to cases returned 401 and a cross-origin POST returned 403. The persisted action remained verified and all six live originals matched the bundled PDFs byte for byte. Live limits are 12 admitted pages and 60 provider request attempts per UTC day. These counters include the smoke test. The temporary operator key was revoked.
