# Persistence

The demo uses Alembic revisions 001 and 002 under backend/api/migrations. SQLAlchemy Core definitions live in backend/api/app/core/db.py.

| Tables | Invariant |
|---|---|
| pilot_sessions, daily_pages | Pre-authentication credential digests reference a specific organization and member. A global UTC counter limits live page admissions. The worker has no grants on these tables. |
| organizations, memberships, cases, participants | Session hashes select workspace organizations. Membership IDs double as demo user IDs. Participant and case references include the tenant. |
| commands, audit_events, outbox_jobs | Keys bind actor and payload. Case transitions share a transaction with audit and durable jobs. |
| documents, snapshots, reports | Checksums are unique per case. Snapshots freeze facts and relationships. Reports retain the case version. |
| approvals, verifications | Separate immutable decision and read-back records keyed by action. |
| sandbox_transactions, sandbox_operations | Unique operation references and NUMERIC(16,2) amounts preserve the original credit. |

Case JSON holds the current extracted fields, corrections, conversation, evaluations, graph checkpoint and actions. Money is represented as decimal strings in JSON. The migration installs row-level policies on tenant-bearing tables. Organizations provide the workspace directory for session and worker lookup. Future revisions should freeze the initial schema before adding further migrations.
