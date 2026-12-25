# Runtime architecture

- frontend contains the Next.js App Router, Tailwind styles, typed fetch client, workspace hook, feature views, shared controls and Playwright scenarios.
- backend/api/app contains shared configuration and database access under core. Feature routers enforce membership, assignment, command version and role. The web proxy forwards /api/v1 requests to FastAPI.
- backend/worker leases one database job at a time. Admission, sandbox dispatch and verification use separate commits. The same backend image runs migrations, API and worker with different database credentials.
- backend/packages contains the agent graph, Sarvam clients, source schemas, rule lookup, finance engine, private object adapter and simulated ledger.
- datasets separates PDFs from evaluation labels. knowledge contains RBI metadata and tool policy. infrastructure holds the backend image and configuration helper. Root tests exercise domain code and real FastAPI requests.

A session selects an isolated demo workspace. The case row serializes decisions. Each mutation compares its expected version, updates the case, appends audit history and persists queued work in one transaction. Case projections omit opaque graph checkpoints. Evidence changes invalidate proposals. Report versions survive later changes.

The local test path uses SQLite and a filesystem object adapter. PostgreSQL row policies, private bucket operation, browser interactions and managed hosting require environment checks beyond the local suite.

## Durable Document AI execution

The analyst admits a synthetic bundle. The API reserves the page allowance and registers private, checksummed originals and jobs. The worker claims a lease, loads the case and releases the database connection before provider I/O. Each job carries its stage, stable operation key, provider reference after submission, due time and failure count. Polls are rescheduled, leaving the worker free for other cases. Source validation checks the original checksum again.

An expired or superseded lease cannot commit. A completed inference reloads the locked case and checks the source ID or investigation version before committing. The provider reference remains internal. The UI receives per-source progress, normalized fields, confidence and latency. Job attempts and case history are independent. The bounded blocking helper is used only by the standalone smoke check.

See the [Sarvam submission contract](https://docs.sarvam.ai/doc-ai/extract/configuration) and [job lifecycle](https://docs.sarvam.ai/api-reference/doc-ai/job/extract).
