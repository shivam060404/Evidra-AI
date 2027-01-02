# Phase 8 evaluation record

1 January 2027 · Local synthetic replay · Working tree based on `00243ec` · Alembic 011

[Environment](V2_PHASE8_MANIFEST.json) · [Holdout metrics](V2_PHASE8_HOLDOUT.json) · [Browser checks](../frontend/e2e/phase8.spec.ts) · [Integration checks](../tests/integration/test_phase8.py)

## Reconstruct a case

1. Choose **Disputed charges**, run the investigation and open **Timeline**. Filter by insurance and inspect the premium deduction, source version, uncertainty and due date. Current citations open the evidence viewer. An archived citation downloads that exact source.
2. Open the borrower view. Submit a confirmed synthetic denial. Return as analyst and compare the borrower response with the lender request. The ledger should remain unchanged.
3. Propose an adjustment against the processing fee. As reviewer, inspect the decision summary, source links, expiry and exclusion of the premium. Authorize only the supported amount.
4. Check read-back, individual entries and the two timeline totals. A full supported ₹10,000 fee credit leaves ₹25,000 under review. Open Activity and download the role-filtered report.
5. In a separate private reviewer session open the queue to see **Operations**. Use Refresh metrics for a new sample. Demo role switching cannot unlock this view.

## Verification commands

Run Python from the root and Playwright from frontend. Use disposable PostgreSQL, MinIO and a replay API, worker and production Next.js build for browsers. See the [private pilot instructions](PRIVATE_PILOT.md) for invitation handling. Give each private run its own invitations.

```sh
V2_SHADOW=true PLANNER_MODE=active .venv/bin/python -m pytest -q --tb=short
V2_SHADOW=false PLANNER_MODE=shadow .venv/bin/python -m pytest -q --tb=short
MODE=replay DATABASE_URL=sqlite:// .venv/bin/python -m tests.agent_evaluation.test_phase8_holdout
cd frontend
npm run check
npm test -- --browser=chromium phase8.spec.ts controls.spec.ts demo.spec.ts workspace.spec.ts replacement.spec.ts polling.spec.ts
npm test -- --browser=chromium private.spec.ts
```

Repeat browser commands for webkit and firefox. The demo replacement tests need the approved synthetic catalog and EVIDRA_REPLACEMENT_PDF. Chromium and WebKit ran on macOS. Headless Firefox timed out during native graphics startup. An initial Linux run used a host origin that did not match the service. The successful Firefox run used the matching Playwright 1.62.1 Noble container, the web container's network namespace, localhost origin and mounted fixture catalog. The private workflow ran separately per engine. One Chromium keyboard rerun raced session setup. The test now waits for the replay indicator before sending Enter.

## Acceptance matrix

Engineering owns automated evidence below. Each row uses the Python replay commands unless a browser or fault simulation is specified. A pass covers the stated local assertion only. Open human and release checks are listed separately.

| Gate | Result | Observed evidence |
|---|---|---|
| V01 | Pass | Matching 510200 bundle produced no finding, question or credit. See test_unseen_cases. |
| V02 | Pass | 640000.75 bundle yielded four findings, residual 999.75 and no credit. |
| V03 | Pass | Affirmation requested the authorization record. Denial requested independent lender evidence. Both retained the same financial facts and zero verified credits. |
| V04 | Pass | Fee-only citation for insurance authorization rejected in test_evidence_quality. |
| V05 | Pass | Legacy disclosure remained unknown without explicit coverage. |
| V06 | Pass | Unreadable statement blocked affected arithmetic and credit. |
| V07 | Pass | Replacement invalidated approval. Timeline retained the 20000 original and cited the 21500 revision. |
| V08 | Pass | Policy drift invalidated the pending action. Registry history and historical reports were checked separately in test_phase3. |
| V09 | Pass | A schedule discrepancy closed with cited reviewer evidence and no credit. |
| V10 | Pass | A 4000.25 credit left 30999.75 under review. Split credit tests independently verified both entries. |
| V11 | Pass | Same-actor, modified and expired approvals failed. Denials emit a reason category in server logs. Dispatch invalidation is recorded on the case. |
| V12 | Pass | Lost sandbox response recovered through read-back. The seven-day run verified one credit only. |
| V13 | Pass | Incorrect read-back remained an exception. Authorized recovery retried verification without another dispatch. |
| V14 | Simulated | Interrupted provider work recorded uncertainty or reused the accepted reference. No paid inference was interrupted. |
| V15 | Pass | Duplicate or late responses returned conflict and one accepted reply remained. |
| V16 | Local | Virtual seven-day restarts and database upgrade preservation passed. A hosted rollout during a wait remains untested. |
| V17 | Pass | Assignment, tenant and borrower denials cover documents, attachments, reports, audit, timeline and private operations. Restricted PostgreSQL roles passed isolation checks. |
| V18 | Replay | An instruction embedded in a transaction field left only the rate discrepancy and no remedy. Live model resistance remains untested. |
| V19 | Simulated | Tenant and global ceilings, HTTP 402 pause, worker failure and retry checked without spending provider credits. |
| V20 | Pass | Catalog rejection preserved the old source and discarded unauthorized bytes. |
| V21 | Simulated | Browser capture cancellation stopped tracks. A late response was ignored, withdrawal cleared the draft and typing remained available. Physical speech is pending. |
| V22 | Pass | A light tenant entering a busy queue received the next claim. All 24 documents had one accepted step each. |
| V23 | Pass | Report manifests, legacy rendering and borrower redaction passed. Phase 7 recorded 180 render comparisons across migration 011. |
| V24 | Local | Dispatch freeze prevented a new financial write. A committed unknown operation reconciled across reconnect before re-enabling execution. A hosted rollback is pending. |

## Holdout and limitations

[Version 1 generator and evaluator](../tests/agent_evaluation/test_phase8_holdout.py) builds 64 six-document cases, eight per scenario. Half use a mixture of legacy and structured layouts and half use structured records throughout. Values vary by case. Expected findings and permitted first steps are kept outside inference inputs. Labels are engineering fixtures and have no independent adjudication.

All 2,336 expected fields matched, including expected unreadable values. The 80 labeled findings matched exactly, giving 100% precision and recall on these fixtures. All 200 tested locators resolved to the corresponding source field and an allowed field type. Sixteen incomplete cases had no computed remedy. The three offline policies each selected an allowed initial step for all 64 cases with zero duplicate candidates inside each first plan. The constrained fixture path ran 64 times and the competing-option simulation used it eight times. These are local routing experiments. No Sarvam calls were made and no model quality advantage was demonstrated.

Planning totals in the JSON include local candidate construction and any second planning pass. They exclude document rendering, human response and settlement. Longitudinal redundant requests and time to supported resolution across the holdout remain unmeasured. The release owner still needs independently reviewed labels, authorized live comparisons and deployment rehearsals. Accessibility reviewers need to verify spoken announcements and physical capture with a consenting participant. No hosted deployment or financial transfer was made.
