from io import BytesIO
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from backend.api.app.core.settings import Settings
from backend.packages.integrations import storage


def test_railway_uses_preprovisioned_bucket(monkeypatch):
    settings = Settings(
        _env_file=None,
        s3_endpoint="https://t3.storageapi.dev",
        bucket="synthetic-evidence",
        s3_user="test-access",
        s3_password="test-secret",
    )
    bucket = Mock()
    bucket.get_object.return_value = {"Body": BytesIO(b"synthetic")}
    client = Mock(return_value=bucket)
    monkeypatch.setattr(storage, "cfg", settings)
    monkeypatch.setattr(storage.boto3, "client", client)

    storage.store("evidence", b"synthetic")
    assert storage.store("evidence") == b"synthetic"
    assert client.call_args.kwargs["region_name"] == "auto"
    assert client.call_args.kwargs["config"].s3["addressing_style"] == "virtual"
    bucket.put_object.assert_called_once_with(
        Bucket="synthetic-evidence", Key="evidence", Body=b"synthetic"
    )
    bucket.head_bucket.assert_not_called()
    bucket.create_bucket.assert_not_called()


def test_hosted_pilot_requires_persistent_evidence_storage():
    with pytest.raises(ValidationError, match="require persistent object storage"):
        Settings(
            _env_file=None,
            origin="https://demo.example.test",
            database_url="postgresql+psycopg://api@db/postgres",
            access_mode="private",
            shared_http_limits=True,
            s3_endpoint="",
        )


@pytest.mark.parametrize("owned", [True, False])
def test_local_concurrent_bucket_creation(monkeypatch, owned):
    monkeypatch.setattr(storage.cfg, "s3_endpoint", "http://store:9000")
    bucket = Mock()
    missing = storage.ClientError(
        {"ResponseMetadata": {"HTTPStatusCode": 404}}, "HeadBucket"
    )
    bucket.head_bucket.side_effect = [missing, None]
    code = "BucketAlreadyOwnedByYou" if owned else "BucketAlreadyExists"
    bucket.create_bucket.side_effect = storage.ClientError(
        {"Error": {"Code": code}}, "CreateBucket"
    )
    monkeypatch.setattr(storage, "client", lambda: (bucket, False))
    if owned:
        storage.store("doc", b"synthetic")
        assert bucket.head_bucket.call_count == 2
        bucket.put_object.assert_called_once()
    else:
        with pytest.raises(storage.ClientError):
            storage.store("doc", b"synthetic")
        bucket.put_object.assert_not_called()
