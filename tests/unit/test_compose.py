from dotenv import dotenv_values

from infrastructure.docker.configure import PASSWORDS, configure


def test_configure_preserves_existing_settings(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "MODE=replay\nAPP_PASSWORD=alreadyconfigured\nS3_PASSWORD=\n# keep existing lines\n"
    )
    configure(tmp_path)
    first = env.read_bytes()
    configure(tmp_path)
    assert env.read_bytes() == first
    values = dotenv_values(env)
    assert values["APP_PASSWORD"] == "alreadyconfigured"
    assert all(values.get(name) for name in PASSWORDS)
    assert env.stat().st_mode & 0o077 == 0
