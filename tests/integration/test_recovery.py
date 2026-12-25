from conftest import drain, post

from backend.worker import worker


def test_only_failed_doc_retried(client, monkeypatch):
    path = "cases/" + post(client, "cases").json()["id"]
    post(client, path + "/documents", version=1)
    real = worker.extract
    attempted = []

    def interrupt(row, p):
        attempted.append(p["doc"])
        if p["kind_name"] == "kfs" and attempted.count(p["doc"]) == 1:
            raise TimeoutError()
        return real(row, p)

    monkeypatch.setattr(worker, "extract", interrupt)
    drain()
    before = client.get(path).json()
    doc = before["data"]["docs"]["kfs"]
    assert doc["status"] == "failed"
    assert (
        post(client, path + "/investigations", version=before["version"]).status_code
        == 409
    )
    retry = path + "/documents/retry"
    client.headers["x-role"] = "borrower"
    assert post(client, retry, version=before["version"]).status_code == 403
    client.headers["x-role"] = "analyst"
    assert len(post(client, retry, version=before["version"]).json()["jobs"]) == 1
    drain()
    after = client.get(path).json()
    assert len(attempted) == 7 and attempted.count(doc["id"]) == 2
    assert after["data"]["docs"]["kfs"]["status"] == "ready"
    assert "error" not in after["data"]
    assert post(client, retry, version=after["version"]).status_code == 409


def test_replay_jobs_cannot_use_provider(client, monkeypatch):
    path = "cases/" + post(client, "cases").json()["id"]
    post(client, path + "/documents", version=1)
    monkeypatch.setattr(worker.cfg, "mode", "live")
    monkeypatch.setattr(
        worker, "extract", lambda *_: (_ for _ in ()).throw(AssertionError())
    )
    drain()
    assert all(
        d["status"] == "failed"
        for d in client.get(path).json()["data"]["docs"].values()
    )


def test_resume_retry_preserves_reply(client, monkeypatch):
    from conftest import answer, investigated

    path, row = investigated(client)

    def outage(*args):
        raise TimeoutError()

    with monkeypatch.context() as m:
        m.setattr(worker, "run", outage)
        failed = answer(client, path, row)
    assert failed["data"]["failed_investigation"]
    run = row["data"]["run"]
    client.headers["x-role"] = "borrower"
    assert (
        post(
            client,
            "investigations/" + run + "/clarifications",
            case=row["id"],
            version=failed["version"],
            language="hi-IN",
            text="दूसरा जवाब",
            confirmed=True,
        ).status_code
        == 409
    )
    client.headers["x-role"] = "analyst"
    assert (
        post(client, path + "/investigations", version=failed["version"]).json()["run"]
        == run
    )
    drain()
    current = client.get(path).json()
    assert current["status"] == "Review"
    assert current["data"]["messages"] == failed["data"]["messages"]
    assert "error" not in current["data"]
