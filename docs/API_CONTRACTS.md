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
| POST /investigations/{run}/clarifications | Confirm reported text with case, language and version |
| POST /cases/{id}/voice | Consent-gated speech request in live mode |
| POST /cases/{id}/actions | Propose review_task or adjustment |
| POST /approvals/{id}/decisions | Submit case, digest, decision, reason and version |
| GET /actions/{id}/verification?case={id} | Retrieve independent outcome |
| POST /cases/{id}/closure | Submit reviewer dispositions |
| GET /cases/{id}/events?after={seq} | Finite SSE batch with Last-Event-ID support |
| GET /cases/{id}/report?version={n} | Download a role-filtered HTML report |

The FastAPI process exposes the exact generated schemas at /openapi.json. The UI polls the SSE-formatted history. The API proxies original bytes after authorization, so no public object URL is required.

## Borrower speech

POST /cases/{id}/voice requires a borrower assigned to a live open question, language hi-IN or en-IN and boolean consent true. Omit audio to request base64 WAV playback. Provide base64 WebM for an editable text draft. Neither call records testimony. Invalid audio returns 422 and unavailable speech returns 502.

POST /investigations/{run}/clarifications requires an idempotency key, current case version, case ID, language, text and boolean confirmed true. A voice reply also supplies recorded and speech_consent as true. Those flags are borrower declarations. The server saves the corrected text as reported evidence. A recording cannot authorize a financial action.

## Source replacement and recovery

- `POST /api/v1/cases/{id}/documents/replacement` accepts the expected case version, a supported document kind, and a base64 PDF. Only PDFs in the operator's synthetic replacement catalog are eligible. The outcome is `queued`, `duplicate`, or `quarantined`. A quarantined request retains rejection metadata and leaves active evidence unchanged.
- `GET /api/v1/documents/{id}/file` and `GET /api/v1/documents/{id}/extraction` also resolve archived document IDs for assigned staff. Files pass a checksum check before download.
- `POST /api/v1/cases/{id}/actions/{action}/reconciliation` accepts the case version and an independent reviewer's reason. It enqueues only verification and uses the existing operation key.
- Borrower speech accepts base64 WebM, MP4/M4A, or Ogg audio with explicit consent. A transcription remains a draft until confirmed. A reviewer follow-up opens a new question in the same run.
