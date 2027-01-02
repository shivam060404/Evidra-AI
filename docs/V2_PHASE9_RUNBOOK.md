# Phase 9 · Progressive deployment preparation

**Release decision — Hold.** This procedure prepares the synthetic pilot. It grants no provider spend, public rollout or authority over real financial transactions.

## Local recovery rehearsal

Use a local Docker daemon, Compose v2 or later and the project's Python environment. From the repository root run

```sh
.venv/bin/python -m tests.e2e.rehearse
```

The [runner](../tests/e2e/rehearse.py) builds one backend image, starts isolated PostgreSQL and MinIO services and applies migrations once as owner. It generates disposable credentials, ignores the project's environment file, sets live limits to zero and publishes the API on an ephemeral loopback port. The local health revision is the first 40 hexadecimal characters of the printed image digest. Record the full digest alongside the source commit and any uncommitted changes. The harness removes its Compose resources on exit.

The drill exercises concurrent commands, a mounted read-only synthetic catalog and a disputed case with six documents. It selects a single V2 workspace, confirms both owners are present and stops the API and worker at the borrower question, takes an in-memory PostgreSQL dump and copies evidence into a second bucket. It restores to another database in the same cluster. The original database and bucket stay intact during the exercise. This tests logical recovery within one installation. Disaster recovery from a lost cluster still requires an independently retained backup.

After restart with V2 admissions disabled, verify that a fresh case uses V1. Compare the full case response and read all six originals through the API. Check both service roles and shadow snapshots. Submit the typed Hindi denial, verify the same investigation resumes, propose an adjustment and have the synthetic reviewer approve. Race an expired dispatch against two completions of its replacement lease. Require one successful completion and two stale results. Simulate a timeout after ledger commit. Restart with the planner off and fee adjustments disabled. Require verified read-back with exactly one matching operation and credit. A failed assertion blocks promotion.

## Before enabling a hosted workspace

1. Review the [Phase 8 matrix](V2_PHASE8_MATRIX.md) and close outstanding gates. Record human review of labels, screen-reader results, microphone consent and a captioned synthetic fallback demonstration. Do not record participant speech without separate permission.
2. Follow the [Railway runbook](RAILWAY.md) for identity, role grants, private networking, quotas and HTTPS. Confirm the account budget before provisioning anything. Capture the candidate and previous compatible image digests, web build, deployed Git revision, schema, rules, provider mode and backup identifiers. Check health and a worker heartbeat after migration.
3. Use one isolated private synthetic workspace. Follow the ownership procedure below. Confirm the case detail reports `engine_version=v2` and the authorized projection endpoint reports `matched=true`. Verify a control workspace still receives V1 cases.
4. After replay passes and a separate live allowance is authorized, configure finite global and tenant request limits and a page limit within that allowance. Run an unseen clean case, a conflicting case and one consented speech round trip. Compare provider records with application reservations, actual pages, tokens where reported, latency and dashboard usage. Stop on disagreement, provider failure or exhaustion. Keep failed live runs visible.
5. Require role-separated HTTPS browser evidence, cross-tenant denials, read-back after a lost response, a resumed wait and a verified report. Record the deployed revision and measured results before expanding access.

## Workspace ownership

1. Keep `V2_ADMISSIONS=false` by default. Configure `V2_WORKSPACE` with the 32-character lowercase hexadecimal ID issued by private provisioning. Use the same value in the API and worker. No wildcard, bank name or client override is supported.
2. Confirm both processes support V2 before enabling admissions. Enable `V2_ADMISSIONS=true` only for the authorized pilot. The switch selects the owner when a case is created. The case keeps that owner through retries, restores, evidence deadlines and read-back. Existing V1 cases stay on V1.
3. V2 uses the shared investigation graph and sandbox executor. It requires an atomic, matching evidence projection even with `V2_SHADOW=false`. The same projection is checked at proposal, approval, admission and dispatch. V1 shadow failures remain isolated from V1 commits.
4. Set `V2_ADMISSIONS=false` to return new cases to V1. Retain the workspace ID and compatible worker for existing V2 cases. Removing the ID blocks their edits, claims and timers. Restore the original ID to resume. Never relabel a case or replay a financial submission to repair routing.
5. Check pending work and retained cases before changing the configured workspace. This release supports one V2 workspace at a time. Do not rotate the ID while any case needs future writes. The rollback drill covers a configuration change with a compatible image.

## Rollback

1. Block new mutation traffic at ingress. Preserve status reads and controlled reconciliation. Disable fee adjustments, stop new worker claims and let in-flight work settle. The fee switch alone does not stop all admissions.
2. Inventory queued, admitted, submitted and unknown actions. Preserve operation keys. Read back against the sandbox ledger before any retry. Hold unmatched entries for manual review.
3. Disable planner routing and keep a compatible worker for existing checkpoints. Restore the last tested compatible images and read projection. Retain additive schema and immutable records. Restore backups into separate targets if data repair is required.
4. Recheck tenant boundaries, report integrity, outstanding waits, queue progress, budget counters and ledger uniqueness. Reopen only after all uncertain outcomes have been reconciled and the release owner has approved resumption.
