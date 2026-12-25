from conftest import answer, investigated


def test_report(client):
    x = client
    p, r = investigated(x)
    path = p + "/report?version=" + str(r["version"])
    report = x.get(path)
    assert report.status_code == 200 and "348(5)" in report.text
    answer(x, p, r)
    assert x.get(path).content == report.content
    x.headers["x-role"] = "borrower"
    assert "348(5)" not in x.get(path).text
    x.headers["x-bank"] = "Nila Bank"
    assert x.get(path).status_code == 404
