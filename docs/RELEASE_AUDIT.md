# Evidra AI · release audit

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
