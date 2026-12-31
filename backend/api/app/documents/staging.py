"""Reserve unique object IDs, upload without SQL and atomically adopt or expire."""

import logging
import time

from fastapi import HTTPException

from backend.packages.integrations import storage

from ..core.db import bind, documents, engine, org, select, stages, uid
from ..core.http import session, write


class UploadRequired(Exception):
    pass


class Batch:
    def __init__(self):
        self.objects = {}
        self.ids = {}

    def prepare(self, objects):
        if not self.ids:
            self.objects = objects
            self.ids = {kind: uid() for kind in objects}
            raise UploadRequired()
        if objects != self.objects:
            raise HTTPException(409, "Upload source changed")
        return self.ids


def staged_write(req, cid, body, roles, handler):
    batch = Batch()

    def run(c, row, actor):
        return handler(c, row, actor, batch)

    with session(req) as ctx:
        c, t, a, role, _ = ctx
        try:
            with c.begin_nested():
                return write(ctx, cid, body, roles, run)
        except UploadRequired:
            c.execute(
                stages.insert(),
                [
                    {
                        "id": key,
                        "tenant": t,
                        "cid": cid,
                        "expires": time.time() + 900,
                        "state": "writing",
                    }
                    for key in batch.ids.values()
                ],
            )
    try:
        for name, key in batch.ids.items():
            storage.store(key, batch.objects[name])
    except Exception as exc:
        raise HTTPException(
            503, "Document storage unavailable. Retry the upload."
        ) from exc
    with session(req) as ctx:
        if ctx[1:4] != (t, a, role):
            raise HTTPException(403, "Identity changed")
        c = ctx[0]
        result = write(ctx, cid, body, roles, run)
        # A concurrent idempotent winner may have bound different object IDs.
        if result.get("status") in ("duplicate", "quarantined"):
            return result
        linked = (
            select(documents.c.id)
            .filter_by(tenant=t, cid=cid)
            .where(documents.c.id.in_(batch.ids.values()))
        )
        if c.scalar(linked) is not None:
            adopted = c.execute(
                stages.delete().where(
                    stages.c.tenant == t,
                    stages.c.cid == cid,
                    stages.c.id.in_(linked),
                    stages.c.state == "writing",
                    stages.c.expires > time.time(),
                )
            )
            if adopted.rowcount != len(batch.ids):
                raise HTTPException(409, "Upload expired. Retry with fresh evidence.")
        return result


def sweep():
    """Fence expired keys against adoption. Deletion is retryable after a crash."""
    expired = []
    with engine.begin() as c:
        for t in c.scalars(select(org.c.id)).all():
            bind(c, t)
            keys = c.scalars(
                select(stages.c.id)
                .where(
                    stages.c.tenant == t,
                    stages.c.expires <= time.time(),
                    ~select(documents.c.id)
                    .where(documents.c.id == stages.c.id, documents.c.tenant == t)
                    .exists(),
                )
                .limit(32)
                .with_for_update(skip_locked=True)
            ).all()
            if keys:
                c.execute(
                    stages.update()
                    .where(stages.c.tenant == t, stages.c.id.in_(keys))
                    .values(state="deleting", expires=time.time() + 300)
                )
                expired.extend((t, key) for key in keys)
                break
    for t, key in expired:
        try:
            storage.discard(key)
        except Exception:  # noqa: BLE001 - keep the deletion claim for later retry
            logging.getLogger("evidra.worker").warning("Staged object cleanup deferred")
            continue
        with engine.begin() as c:
            bind(c, t)
            c.execute(
                stages.delete().where(
                    stages.c.tenant == t,
                    stages.c.id == key,
                    stages.c.state == "deleting",
                )
            )
