# Phase 7 performance verification

31 December 2026 · Synthetic replay · PostgreSQL 16 and MinIO in local Docker

## Conditional reads

The [measurement script](../tests/integration/measure_phase7.py) opened 20 separate demo sessions, registered six synthetic documents per tenant and exercised the Hindi dispute workflow. Each load level ran 200 unchanged analyst detail cycles. Revision 010 fetched list, detail and empty events. Revision 011 sent one cursor request after warming the detail. Elapsed times include FastAPI TestClient and database access. The harness ran in the migration container. Browser and restricted-role checks ran separately.

| Concurrent tenants | Previous p95 | Current p95 | Process CPU seconds before / after | Failed cycles |
|---:|---:|---:|---:|---:|
| 1 | 16.11 ms | 2.64 ms | 1.94 / 0.39 | 0 |
| 5 | 104.65 ms | 15.85 ms | 3.52 / 0.76 | 0 |
| 20 | 338.16 ms | 67.28 ms | 5.03 / 2.04 | 0 |

At each load level the 200 cycles transferred 4,589,800 response-body bytes before and zero after. Headers still travel. Peak process RSS across the runs was 168,436 and 167,984 KiB respectively. Case creation p95 rose from 9.54 to 13.46 ms in the paired runs, with only 20 admissions per run. This sample does not establish an admission improvement.

Chromium counted 42 GET responses, all 204, in [ten virtual idle minutes](../frontend/e2e/polling.spec.ts). The old fixed schedule implies 999 requests for 333 complete cycles, excluding the initial load. That comparison estimates a 95.8% reduction. A separate browser test verified pause and immediate refresh on visibility change. Active extraction and execution use a 1.2-second delay. Idle views can take up to 15 seconds plus network time to see a remote change. We did not measure a hosted commit-to-paint percentile.

## Extraction and fairness

Each slot experiment processed 120 replay documents across 20 tenants. Each case produced six ready documents and the expected ₹9,55,000 statement credit. The elapsed span is from first through last accepted extraction per tenant. It excludes the wait before the first acceptance.

| Concurrent consumers | Batch seconds | Tenant span p95 | Peak process RSS |
|---:|---:|---:|---:|
| 1 | 4.706 | 3,955.66 ms | 163,512 KiB |
| 2 | 4.341 | 3,875.16 ms | 161,820 KiB |
| 4 | 5.027 | 4,467.46 ms | 164,288 KiB |

The previous single-consumer batch took 4.897 seconds. The spread between first and last tenants receiving their first accepted extraction was 0.734 seconds before and 0.745 seconds after. Every tenant completed. Retain one production consumer pending repeated, quota-authorized provider measurements. Four consumers increased elapsed time and two saved only 2% on the tenant p95 span in this single run.

No Sarvam requests were admitted in either paired workload. No real billing, provider duration or provider retry cost was measured. Fault tests checked that SQL connections were returned before provider and storage calls. Pool wait percentiles, human wait and remote speech performance were outside this local measurement.

## Report storage

| Payload | Rows | JSON bytes | PostgreSQL column bytes |
|---|---:|---:|---:|
| Previous full reports | 60 | 1,474,760 | 292,331 |
| New manifests | 60 | 247,880 | 126,273 |
| New immutable parts | 40 | 412,420 | 67,336 |

Combined storage fell to 660,300 JSON bytes and 193,609 column bytes, a 33.8% reduction in stored column size. This excludes indexes and row overhead. The separate 010 to 011 upgrade preserved the checksum of all 60 original rows. All 180 legacy role renders matched rendering their original payloads directly.

## Repeat locally

Use a fresh disposable Compose project with synthetic replay credentials, an empty database and MinIO. Run from the repository root. Repeat with a fresh database for each slot count. The measurement script refuses occupied databases. The historical baseline requires the revision 010 application code.

```sh
docker compose up -d --wait db store
docker compose run --rm migrate alembic upgrade head
docker compose run --rm -T -e DISPOSABLE_REPLAY=yes -e SLOTS=1 migrate python -u - <tests/integration/measure_phase7.py
```
