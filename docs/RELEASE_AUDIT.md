# Evidra AI · release audit · 25 December 2026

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

