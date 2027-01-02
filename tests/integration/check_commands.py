"""Run only inside the disposable demo replay API container."""

import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import httpx


def race(client, calls):
    gate = Barrier(len(calls))

    def submit(call):
        url, body, key = call
        gate.wait(timeout=10)
        return client.post(url, json=body, headers={"Idempotency-Key": key})

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(submit, calls))


def main():
    with httpx.Client(
        base_url="http://127.0.0.1:8000/api/v1/",
        timeout=20,
        headers={"x-bank": "Aster Bank", "x-role": "analyst"},
    ) as client:
        session = client.post("session").raise_for_status().json()
        assert session["mode"] == "replay" and not session.get("private")
        same = ("cases", {"variant": "clean"}, uuid4().hex)
        created = race(client, [same, same])
        assert all(r.status_code == 200 for r in created)
        assert created[0].json() == created[1].json()
        paths = [
            "cases/" + created[0].json()["id"],
            "cases/"
            + client.post("cases", json={}, headers={"Idempotency-Key": uuid4().hex})
            .raise_for_status()
            .json()["id"],
        ]
        key = uuid4().hex
        calls = [(p + "/documents", {"version": 1}, key) for p in paths]
        replies = race(client, calls)
        codes = sorted(r.status_code for r in replies)
        assert codes == [202, 409], codes
        winner = next(i for i, r in enumerate(replies) if r.status_code == 202)
        path = paths[winner]
        other = paths[1 - winner]
        assert client.get(paths[1 - winner]).json()["version"] == 1
        for _ in range(100):
            row = client.get(path).raise_for_status().json()
            if all(doc["status"] == "ready" for doc in row["data"]["docs"].values()):
                break
            time.sleep(0.2)
        else:
            raise AssertionError("Extraction did not finish")
        version = row["version"]
        edits = [
            (
                path + "/corrections",
                {
                    "version": version,
                    "kind": "kfs",
                    "field": "fee",
                    "value": value,
                    "reason": "Synthetic concurrency check",
                },
                uuid4().hex,
            )
            for value in ("11200", "11201")
        ]
        replies = race(client, edits)
        assert sorted(r.status_code for r in replies) == [200, 409]
        assert client.get(path).json()["version"] == version + 1
        winner = next(i for i, r in enumerate(replies) if r.status_code == 200)
        url, body, token = edits[winner]
        retry = client.post(url, json=body, headers={"Idempotency-Key": token})
        assert retry.raise_for_status().json() == replies[winner].json()
        assert client.get(path).json()["version"] == version + 1
        client.post(
            path + "/investigations",
            json={"version": version + 1},
            headers={"Idempotency-Key": uuid4().hex},
        ).raise_for_status()
        url = path + "/projection-status"
        for _ in range(100):
            status = client.get(url)
            if status.status_code != 409:
                break
            time.sleep(0.2)
        assert status.raise_for_status().json()["matched"] is True
        assert client.get(url, headers={"x-role": "reviewer"}).json()["matched"] is True
        assert client.get(url, headers={"x-role": "borrower"}).status_code == 404
        assert client.get(url, headers={"x-bank": "Nila Bank"}).status_code == 404
        client.post(
            other + "/documents",
            json={"version": 1},
            headers={"Idempotency-Key": uuid4().hex},
        ).raise_for_status()
        print(
            "Concurrent creation, cross-case key reuse, competing revisions and retry passed"
        )


if __name__ == "__main__":
    main()
