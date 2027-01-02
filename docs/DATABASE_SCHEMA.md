# Persistence

The demo uses Alembic revisions 001 through 011 under backend/api/migrations. SQLAlchemy Core definitions live in backend/api/app/core/db.py.

| Tables | Invariant |
|---|---|
| pilot_sessions, daily_pages | Pre-authentication credential digests reference a specific organization and member. A global UTC counter limits live page admissions. The worker has no grants on these tables. |
| organizations, memberships, cases, participants | Session hashes select workspace organizations. Membership IDs double as demo user IDs. Participant and case references include the tenant. |
| commands, audit_events, outbox_jobs | Keys bind actor and payload. Case transitions share a transaction with audit and durable jobs. |
| documents, snapshots, reports | Checksums are unique per case. Snapshots freeze facts and relationships. Reports retain the case version. |
| approvals, verifications | Separate immutable decision and read-back records keyed by action. |
| sandbox_transactions, sandbox_operations | Unique operation references and NUMERIC(16,2) amounts preserve the original credit. |

Case JSON holds the current extracted fields, corrections, conversation, evaluations, graph checkpoint and actions. Money is represented as decimal strings in JSON. The migration installs row-level policies on tenant-bearing tables. Organizations provide the workspace directory for session and worker lookup. The bootstrap retains the original cases layout and excludes the shadow tables so upgrades from 005 and clean installations both apply 006 once.

## V2 Phase 1

Migration 006 defaults `cases.engine_version` to `v1`. Both runtime roles lack permission to update it. The Phase 9 canary selects `v2` only at creation for the configured workspace. New jobs carry the owner in `outbox_jobs.data.engine_version`. New proposals include it in the approval digest. Older jobs and approvals without this field belong to V1. The worker checks the case, job, tenant and lease before committing. V2 investigation commits require an exact projection comparison. Migration 011 remains current.

| Append-only table | Scope and contents |
|---|---|
| snapshot_projections | One row per tenant, case and immutable snapshot. Records source revision, audit request ID, actor, transition, UTC epoch, currency and review amount. |
| fact_versions | One row per snapshot and fact. Preserves document, page, source version, origin, correction attribution and prior field ID. Monetary values retain their original JSON representation alongside NUMERIC(20,2) and currency. Unknown values stay null. |
| finding_revisions | One row per snapshot and finding, including ordering and the reason when present in V1. |
| evidence_links | Each link references a finding and fact in the same tenant, case and snapshot. It reproduces the original comparison relation. Claim-specific relevance is scheduled for Phase 2. |

The API can read these tables. The worker can read and insert. PostgreSQL applies row-level security to all four tables and composite foreign keys prevent cross-case references. SQLite enforces foreign keys for local tests. Each new shadow write runs in a savepoint after the worker saves the snapshot and audit transition. A failed comparison rolls back that projection and emits a redacted failure when stage logging is active. Original reports and ledger entries stay under V1 control.

### Rehearse and recover

Apply `alembic upgrade head` once using the migration owner before starting the updated services. On a disposable replay stack, set `V2_SHADOW=true` on both API and worker. The switch defaults to false. The following commands run inside Compose after the stack starts.

```sh
docker compose exec -T worker python -m backend.api.app.evidence.projection --limit 1
docker compose exec -T worker python -m backend.api.app.evidence.projection
docker compose exec -T worker python -m backend.api.app.evidence.projection
```

The explicit operator command scans tenants under the worker role. Each missing snapshot commits separately. The last command should report zero newly projected snapshots once the queue is idle. Inspect projection errors before retrying. The backfill never reopens cases or invokes providers. Compare the shadow records using the [staff endpoint](API_CONTRACTS.md#shadow-comparison).

To disable optional V1 comparisons, set `V2_SHADOW=false` on both processes. For V2 cases, retain a compatible worker and follow the [ownership rollback procedure](V2_PHASE9_RUNBOOK.md#workspace-ownership). Keep all additive schema revisions and historical records.

## V2 Phase 3

Run `alembic upgrade head` with the migration owner before restarting both application roles. Drain outstanding writes and stop old workers before upgrading. Retain 007 when disabling corrections. Set `FEE_ADJUSTMENTS=false` on API and worker and restart both. Verify submitted operations through read-back. Never replay a dispatch to recover an unknown outcome.

- `rule_releases` stores the simulator release, institution class, jurisdiction, product, inclusive start, optional exclusive end, review status and source and policy digests. The start is the version boundary for this summary pack. It does not establish a statutory effective date.
- `release_manifests` is separate, restricted storage for independently reviewed artifacts. No signed artifact ships with the demo. The runtime accepts only the pinned sandbox release. Institutional use is disabled.
- `rule_decisions` stores the evaluation or abstention against a tenant, case and immutable snapshot. Both runtime roles can read their tenant's decisions. Only the worker can insert. Neither role can mutate existing records or publish a release. Historical reports read the recorded evaluation without consulting today's registry.

Older reports remain available. A pre-007 snapshot lacks the required decision to approve or dispatch a new credit. Re-investigate with current evidence and obtain fresh approval. Do not roll back to an image that can dispatch the full amount under review.

## V2 Phase 4

Upgrade to 008 with the migration owner before starting the updated API and worker. The migration adds five append-only tables. Each uses tenant row security and scoped case references. Existing reports stay in place.

| Table | Purpose | Insert role |
|---|---|---|
| evidence_requests | Snapshot, request ID, generation, owner and bilingual prompt | API or worker |
| request_dependencies | Affected finding keys for the request generation | API or worker |
| evidence_responses | One confirmed reported response per request generation | API |
| evidence_interpretations | Typed interpretation linked to the exact response | Worker |
| investigation_plans | Candidate citations, selection, override and comparison against original routing | Worker |

Both roles can read rows in their tenant. Neither can update or delete them. The request counter survives evidence revision. The active case determines which request can accept a response. Historical requests remain available for audit. No testimony is inferred for pre-008 snapshots.

## V2 Phase 5

Drain the previous worker and resolve uncertain sandbox operations before upgrading. Use the migration owner to run `alembic upgrade head` and then restart the updated API and worker. Revision 009 preserves historical reports and does not manufacture allocations for earlier credits. Keep previously credited cases on staff review if their original approval lacks allocation evidence. Obtain fresh proposals for outstanding legacy approvals.

- `action_allocations` stores the exact positive INR amount, snapshot, case, operation and charge component. Admission locks the case and takes a PostgreSQL transaction advisory lock scoped to tenant, loan, transaction and finding before recomputing the remaining balance.
- `allocation_settlements` records a single terminal state for a reservation. No row means the reservation is frozen. A verified settlement consumes the allocated amount. A definitive rejection or pre-dispatch invalidation releases it.
- `finding_dispositions` stores reviewer identity, revision, snapshot, reason, outcome and cited facts. A new source invalidates current decisions and preserves their history.

Both restricted roles use tenant row security. Only the worker inserts reservations and settlements. Only the API inserts dispositions. Neither role can update or delete these rows. To pause financial work set `FEE_ADJUSTMENTS=false` on both processes and restart. Keep read-back running and retain revision 009. A worker that assumes exactly two entries cannot reconcile a split credit.

## V2 Phase 6

Stop old writers and drain any external submissions before upgrading. Back up PostgreSQL and object storage together. Run `alembic upgrade head` as the migration owner, check revision 010, then start the matching API and worker. Older workers cannot enforce the new claim and timer rules. For rollback, restore the pre-upgrade pair and reconcile any external submissions before accepting work.

| Record | Recovery contract |
|---|---|
| `accepted_steps` | Immutable worker output keyed by tenant, case, job and stage. A composite foreign key ties it to the same case's job. A submitted document reference is stored before polling. Each pending poll has a distinct stage. Investigation output contains the run, source snapshot and serialized checkpoint. The API role has no access. |
| `request_deadlines` | One row per registered request generation. The API and worker maintain active, answered, cancelled and escalated states in the same transaction as the case. The index orders wake times within tenant and status. Migration gives outstanding registered requests a fresh four-day window because revision 009 had no due time. |
| `tenant_dispatch` | Worker-only last claim time and tenant billing pause. The worker binds the tenant before reading or writing. A transaction advisory lock serializes PostgreSQL admission within each tenant. |
| `outbox_jobs` | The existing claim count fences stale writers. The index covers tenant, status and eligibility time. An expired lease can be reclaimed. The same claim must still be active at output persistence and application. |

Run [the query plan experiment](../tests/integration/check_due.sql) with psql on a disposable migrated database. It uses temporary synthetic tables and rolls back. The test isolates the two eligibility filters. It excludes tenant discovery, case joins, locking and remote I/O.

## V2 Phase 7

Drain the old writers, take a backup and run `alembic upgrade head` as the migration owner. Confirm revision 011 before starting the updated worker and API, then switch the frontend. Keep the new report reader during rollback or restore a matched pre-upgrade backup. An earlier reader only understands full reports.

- New `reports.data` manifests contain mutable-at-source values frozen for this revision and immutable component digests. The unique `report_parts` key includes tenant, case and digest. The reader verifies each digest, rejects missing components and applies the existing role-specific renderer. Existing full reports are unchanged.
- `upload_stages` contains server-generated object IDs. Uploads have 15 minutes to commit. The worker claims expired, unreferenced IDs in batches of up to 32. A deleting ID cannot be adopted. Cleanup runs outside SQL and a failed delete becomes eligible again after five minutes.
- `tenant_provider_requests` counts admitted provider attempts per UTC day, including retries. A rejected global admission rolls back the tenant increment. `TENANT_REQUESTS_PER_DAY` defaults to 120. The global request and page ceilings still apply.
- The assigned-case and event revision indexes support conditional reads. Cursors derive from current assignments and case revisions. No open subscription or cursor row is required.

The extraction recovery key includes the case, document, source checksum, actor, media type, schema, normalization, mode and model revision. Keep `EXTRACTION_REVISION` empty unless the live provider revision is independently pinned. An empty revision disables live reuse between jobs. Same-job recovery still resumes durable provider stages.
