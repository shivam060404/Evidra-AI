-- Run with psql -v ON_ERROR_STOP=1 on a disposable migrated database.
BEGIN;
SELECT indexdef FROM pg_indexes WHERE indexname IN ('ix_jobs_due','ix_deadlines_due');
CREATE TEMP TABLE sample_jobs (LIKE outbox_jobs);
CREATE TEMP TABLE sample_timers (LIKE request_deadlines);
INSERT INTO sample_jobs (tenant,cid,id,kind,status,until,tries,data)
SELECT (n%50)::text,'case',n::text,'extract',CASE WHEN n%17=0 THEN 'pending' ELSE 'done' END,n,0,'{}'
FROM generate_series(1,50000) n;
INSERT INTO sample_timers (tenant,cid,request_id,generation,status,wake,due,data)
SELECT tenant,cid,id,1,CASE WHEN status='pending' THEN 'active' ELSE 'cancelled' END,until,until,'{}' FROM sample_jobs;
ANALYZE sample_jobs;
ANALYZE sample_timers;
PREPARE ready_jobs AS SELECT * FROM sample_jobs WHERE tenant='1' AND status IN ('pending','leased') AND until<=10000 ORDER BY until-CASE WHEN kind='verify' THEN 60 ELSE 0 END,until,id LIMIT 1;
PREPARE ready_timers AS SELECT * FROM sample_timers WHERE tenant='1' AND status='active' AND wake<=10000 ORDER BY wake LIMIT 32;
EXPLAIN (ANALYZE, BUFFERS) EXECUTE ready_jobs;
EXPLAIN (ANALYZE, BUFFERS) EXECUTE ready_timers;
CREATE INDEX ON sample_jobs(tenant,status,until);
CREATE INDEX ON sample_timers(tenant,status,wake);
EXPLAIN (ANALYZE, BUFFERS) EXECUTE ready_jobs;
EXPLAIN (ANALYZE, BUFFERS) EXECUTE ready_timers;
DEALLOCATE ready_jobs;
DEALLOCATE ready_timers;
ROLLBACK;
