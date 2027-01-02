from tests.e2e.rehearse import configuration


def test_rehearsal_ignores_operator_configuration(monkeypatch, tmp_path):
    for name in (
        "COMPOSE_PROJECT_NAME",
        "COMPOSE_FILE",
        "POSTGRES_PASSWORD",
        "DOCKER_HOST",
        "SARVAM_API_KEY",
        "SARVAM_KEY",
        "DATABASE_URL",
        "MODE",
        "BUCKET",
        "LIVE_REQUESTS_PER_DAY",
        "LIVE_PAGES_PER_DAY",
    ):
        monkeypatch.setenv(name, "external")
    env = configuration(tmp_path)
    assert "external" not in env.values()
    assert env["MODE"] == "replay"
    assert env["LIVE_REQUESTS_PER_DAY"] == env["LIVE_PAGES_PER_DAY"] == "0"
    assert (
        env["COMPOSE_PROJECT_NAME"] != configuration(tmp_path)["COMPOSE_PROJECT_NAME"]
    )
    assert env["APP_PASSWORD"] != env["WORKER_PASSWORD"]
    assert (
        not {"SARVAM_KEY", "SARVAM_API_KEY", "DATABASE_URL", "DOCKER_HOST"} & env.keys()
    )
