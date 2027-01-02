"""Exercise competing completions inside the disposable Phase 9 worker only."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from backend.api.app.core.db import bind, engine, jobs
from backend.api.app.core.settings import cfg
from backend.worker.worker import finish, next_job, tick


def main():
    if not (
        __debug__
        and cfg.mode == "replay"
        and cfg.access_mode == "demo"
        and cfg.v2_workspace
        and not cfg.v2_admissions
        and engine.url.host == "db"
        and engine.url.database == "restored"
        and engine.url.username == "workeruser"
        and cfg.bucket == "restored"
    ):
        raise RuntimeError("Requires the isolated replay restore drill")
    assert tick()  # Admit the approved action.
    expired = next_job()
    assert expired.kind == "dispatch" and expired.tenant == cfg.v2_workspace
    assert expired.data["engine_version"] == "v2"
    with engine.begin() as c:
        bind(c, expired.tenant)
        assert (
            c.execute(
                jobs.update()
                .filter_by(
                    id=expired.id,
                    tenant=expired.tenant,
                    status="leased",
                    tries=expired.tries + 1,
                )
                .values(until=0)
            ).rowcount
            == 1
        )
    current = next_job()
    assert current.id == expired.id and current.tries == expired.tries + 1
    gate = Barrier(3)

    def complete(claim):
        gate.wait(timeout=10)
        return finish(claim)

    with ThreadPoolExecutor(max_workers=3) as pool:
        stale, first, duplicate = pool.map(complete, (expired, current, current))
    assert stale == "stale" and sorted([first, duplicate]) == ["done", "stale"]
    print("One dispatch committed. Expired and duplicate completions rejected.")


if __name__ == "__main__":
    main()
