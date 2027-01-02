# HTTP contract

Use /api/v1. In demo mode POST /session creates or reuses an HTTP-only session. In private mode it returns sign-in status. In private mode, `POST /session/login` accepts `invitation` and binds the session to its membership. When demo accounts are enabled, `POST /session/login/account` accepts `email` and `password`, finds the role in the configured workspace and issues a fresh session. `POST /session/logout` revokes the current session. Demo mode requests use `X-Bank` and `X-Role`. Private mode derives both from the signed-in membership. Commands require Idempotency-Key and edits include the current integer version. Replay the identical request with the same key after a transport failure. Stale edits return 409. Job registration returns 202.

| Path | Purpose |
|---|---|
| GET or POST /cases | List assigned cases or open a variant |
| GET /cases/{id}, /portfolio | Role-filtered detail and staff totals |
| POST /cases/{id}/documents | Register the selected six-PDF bundle |
| POST /cases/{id}/documents/retry | Requeue only failed sources under the original mode and document IDs |
| GET /documents/{id}/file or /extraction | Read the original or cited fields |
| POST /cases/{id}/corrections or /investigations | Record a correction or start or retry a run |
| GET /cases/{id}/evidence | Current comparison |
| GET /investigations/{run}/findings?case={id} | Read results and rule checks |
| POST /requests/{request_id}/responses | Confirm a versioned evidence response |
| POST /investigations/{run}/clarifications | Compatibility route for pre-008 questions and initial replies |
| POST /cases/{id}/voice | Consent-gated speech request in live mode |
| POST /cases/{id}/actions | Propose review_task or adjustment |
| POST /approvals/{id}/decisions | Submit case, digest, decision, reason and version |
| GET /actions/{id}/verification?case={id} | Retrieve independent outcome |
| POST /cases/{id}/proposals | Propose a supported allocation |
| POST /findings/{finding}/dispositions | Record a reviewer decision with current fact IDs |
| POST /cases/{id}/closure | Close a resolved case |
| GET /cases/{id}/events?after={seq} | Finite SSE batch with Last-Event-ID support |
| GET /cases/{id}/report?version={n} | Download a role-filtered HTML report |

The FastAPI process exposes the exact generated schemas at /openapi.json. The UI polls the SSE-formatted history. The API proxies original bytes after authorization, so no public object URL is required.

## Borrower speech

POST /cases/{id}/voice requires a borrower assigned to a live open question, language hi-IN or en-IN and boolean consent true. Include request_id and generation from the open question for both playback and transcription. Omit audio to request base64 WAV playback. Provide base64 WebM for an editable text draft. Neither call records testimony. Invalid audio returns 422 and unavailable speech returns 502.

POST /requests/{request_id}/responses uses the current question_id as the path parameter. Include Idempotency-Key and JSON fields case, version, generation, language, text and confirmed set to true. A voice reply also supplies recorded, transcript_checked and speech_consent as true. Those flags are borrower declarations. The server saves the corrected text as reported evidence. A recording cannot authorize a financial action.

## Source replacement and recovery

- `POST /api/v1/cases/{id}/documents/replacement` accepts the expected case version, a supported document kind, and a base64 PDF, JPEG or PNG in the existing `pdf` property. Eligibility requires a byte-for-byte match in the loan and document-specific synthetic catalog. The outcome is `queued`, `duplicate`, or `quarantined`. A quarantined request retains rejection metadata and leaves active evidence unchanged.
- `GET /api/v1/documents/{id}/file` and `GET /api/v1/documents/{id}/extraction` also resolve archived document IDs for assigned staff. Files pass a checksum check before download.
- `POST /api/v1/cases/{id}/actions/{action}/reconciliation` accepts the case version and an independent reviewer's reason. It enqueues only verification and uses the existing operation key.
- Borrower speech accepts base64 WebM, MP4/M4A, or Ogg audio with explicit consent. A transcription remains a draft until confirmed. A reviewer follow-up opens a new question in the same run.

## Shadow comparison

The server chooses the engine for each new case. `POST /api/v1/cases` rejects client-provided engine overrides. Existing case commands return 409 if the configured runtime cannot service the stored owner. Read-only inspection remains available to authorized staff.

Case commands use the authenticated membership and assigned case. Keys are scoped to the tenant and actor across cases. An identical retry rechecks access and returns the stored result even if the version has advanced. Reusing a key on a different payload or path returns 409. An unauthorized case remains unavailable after participation is revoked.

For V2 cases and V1 cases with `V2_SHADOW=true`, an assigned analyst or reviewer can request `GET /api/v1/cases/{id}/projection-status`. The response includes the engine, source snapshot revision and a boolean `matched`. A false value means the shadow is missing or diverges. The comparison covers the snapshot header, fields, findings and associated evidence links. It does not authorize any action. The endpoint returns 409 when no current snapshot exists and 404 when disabled, unavailable or accessed by a borrower.

## Evidence scope

`GET /api/v1/cases/{id}` includes `data.replacement_kinds` for analysts and `data.can_attach` for borrowers. These hints control visibility only. Both upload handlers check the current catalog again. Archived source downloads remain authorized independently of catalog availability.

New extractions record `format_version` separately from the document version. Each field identifies its fact revision, origin, local readability and provider validation status. Live validation requires matching normalized values and a valid filename and page reference. Replay reports `not_requested` for provider validation. Corrections retain their previous value, reason and actor. A correction is reported evidence.

For staff, `result.links[].locators` gives the source ID, document type and version, page, field, fact revision, origin and permitted purpose. `suggestion.claims` maps each candidate explanation to its admitted references. A premium deduction can justify a question about consent. None of the supported document fields establish consent. The disclosure result describes the KFS field only. An explicit `NONE` on the second layout records absence within that field. Missing fields and legacy forms leave disclosure unknown.

## Phase 3 reconciliation

Staff case detail includes `result.checks` with matched, mismatch, insufficient evidence or not applicable for each comparison. `positive_premium` records a deduction independently of policy premium agreement, disclosure and consent. `result.review` is intake exposure. `result.remedy` is a nullable fee correction candidate. Always use `available_actions` for authorization. The analyst can allocate part of the remaining supported fee through the Phase 5 proposal endpoint. A verified action may coexist with case status Review. Portfolio review counts shared components once and removes the verified fee amount. Borrower detail omits these fields.

The sanction date selects the applicable release within the server's synthetic commercial bank, Indian MSME term loan scope. Check `rule_release.status` for abstention. Invalid sources require staff review. Approval and dispatch require the stored decision to match the installed release and evidence.

## Phase 4 evidence requests

A successful confirmation queues the existing investigation and returns 202. A quarantined attachment returns a status of quarantined and leaves the request unanswered. A stale request ID, generation, run or revision returns 409. Retry transport failures with the identical key and payload. Use a new key for a new generation. Generations count internal requests too, so read the value from case detail.

Only staff see the candidate evidence, override reason, selected step, validation status and internal requests. The borrower receives the current question, generation, prompts and reported messages. A different reported credit triggers a receipt request and blocks monetary proposals and closure. No automatic clearance is available for this conflict.

## Phase 5 resolution

Use the current case version and a fresh idempotency key for each distinct command. On a transport retry, reuse the same request and key. A 409 requires refreshing the case before another decision.

1. The analyst reads `remaining_fee` and `available_actions`. Send `kind` of `adjustment`, `currency` of `INR` and `allocations` such as `{"fee":"4000.25"}` to the proposals endpoint. Use decimal strings with up to two fractional digits. Insurance and residuals are ineligible. The legacy actions endpoint can still propose the original full supported fee when no allocation was specified and that amount is available.
2. A different reviewer confirms the proposal digest before its 15-minute expiry. The worker checks it again at admission and dispatch. `verified_credit` is cumulative across independently verified adjustments. Unknown or exceptional outcomes require read-back under the original operation key.
3. Read `finding_options` as a reviewer. Send `case`, `version`, `snapshot`, `outcome`, `reason` and the exact current `facts` for the finding. Options include `verified_correction`, `supported_no_action`, `resolved_by_new_evidence` and `open_escalation` where supported. The final option keeps the case open. A task receipt cannot settle a finding.
4. When `can_close` is true, send `version` and `reason` to closure. The server rechecks the active snapshot, release, ledger, pending work and finding decisions. Legacy full fee-only closure still validates the cited correction.

## Phase 7 polling

- `GET /workspace/changes?after={cursor}` returns the visible queue and the staff portfolio when the assigned revision set changes.
- `GET /cases/{cid}/changes?after={cursor}` returns the current role-filtered detail and, for staff, event summaries newer than the last case revision. This also refreshes cross-case fee availability when a sibling revision changes.
- Omit the cursor on first read. A 200 response includes `cursor` and `resync`. Replace local event history when resync is true. Otherwise merge by event sequence. An unchanged cursor returns 204 with no body. Assignment checks precede comparison and a cursor grants no access.
- A scope change requires a new cursor. Discard cached detail on session loss or assignment denial. Keep the original case, event and portfolio endpoints for existing clients.

Document uploads and speech processing authenticate before I/O and again before adoption or disclosure. A stale case can return 409. A storage write failure returns 503 and leaves the upload eligible for cleanup. Analyst retries must retain the original idempotency key for an identical command.

## Phase 8 inspection

- `GET /api/v1/cases/{cid}/timeline` requires an assigned analyst or reviewer. It returns versioned finding comparisons, source locators, cause, uncertainty, request deadlines, remaining exposure and verified credits. Unknown exposure is null. The API excludes transcripts and provider job references.
- `GET /api/v1/operations` requires a private reviewer. Job, wait, page, latest investigation token and outcome counters cover assigned cases. Attempt reservations cover the tenant's UTC day. Queue age is seconds since enqueue of the oldest pending or leased job. Failed jobs include history. A completed recovery job does not imply successful financial verification. Unreported usage and builds are null.
