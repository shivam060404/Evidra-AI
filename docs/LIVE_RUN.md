# Evidra AI live application run

Case 2536bb7dc1d74111bdf9a85c46e91f44 completed through the deployed FastAPI application and durable worker. The browser uses http://localhost:3000. The final case state is Closed at version 35. See [the retained HTML report](LIVE_REPORT.html).

## Observed results

- Six synthetic source PDFs were submitted to live Sarvam Document AI. All reached ready with positive provider confidence. All 34 normalized fields and document/page/text references matched the labeled disputed fixture. Document elapsed times ranged from 3,552 to 7,666 ms.
- Sources were read back from the private evidra bucket in MinIO. All six SHA-256 checksums matched their registered originals.
- Live sarvam-105b returned an inspect call validated against the current case's allowed values. The successful response reported 1,748 prompt tokens, 234 completion tokens and 1,982 total tokens. Earlier failed reasoning attempts consumed additional unmeasured usage. No dashboard credit measurement was made.
- Reconciliation returned INR 45,000 deductions, INR 45,000 itemized, INR 0 residual, INR 10,000 fee variance and INR 35,000 requiring review.
- A synthetic reviewer approved a review task. Independent read-back verified the task and the case stayed open. A later synthetic approval authorized the INR 35,000 sandbox credit. The fault mode simulated loss of the write response. The audit recorded lookup and independent verification. The original INR 955,000 receipt remained and cumulative receipts were INR 990,000 with exactly one adjustment.
- Both finding dispositions were recorded before closure. Missing insurance authorization remains an uncertainty. The model chose review directly, so this run contains no borrower clarification and no live speech call.
- API and worker ran as appuser and workeruser against PostgreSQL. Both actual-role isolation and privilege scripts passed. Migration head is 002.
- Chromium opened the existing closed case, rendered the KFS with PDF.js and downloaded DEMO-MSME-001.html. Screenshots and the response snapshot are retained under .data/live-2536bb7dc1d74111bdf9a85c46e91f44.

## Repairs and execution choices

The previous MinIO image tag could not be pulled from Docker Hub or the checked Quay tag. Compose now pins the installed official MinIO image by its repository digest. It identifies release RELEASE.2025-09-07T16-13-09Z. The API connection was restored to the restricted appuser role after inspection found a superuser URL.

The first live investigation failed output validation and a diagnostic attempt hit the shared 20-second timeout. The tool schema now enumerates allowed hypotheses, source IDs and next steps, forces the registered inspect function and uses a bounded 60-second timeout. The existing case resumed without re-extracting any document.

The backend rebuild replaced a container-local diagnostic session file. The operator rotated the synthetic demo workspace session via PostgreSQL so the API run could continue. That operation did not alter case evidence, approvals or ledger entries. All case transitions and sandbox approvals were performed through HTTP using the demo's distinct analyst and reviewer membership identities. These are simulated users in demo mode.

## Remaining checks

This run does not establish the private login flow, live borrower voice, live clarification or real banking integrations. The frontend build's npm audit reported five advisories, including a critical advisory. Assess those before external hosting. Keep the app on its loopback listener while those release items remain open.
