from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from backend.api.app.core.settings import cfg

local_objects = Path(".data")


def store(key, body=None):
    if not cfg.s3_endpoint:
        p = local_objects / key
        if body is None:
            return p.read_bytes()
        p.write_bytes(body)
        return
    s, railway = client()
    if body is None:
        with s.get_object(Bucket=cfg.bucket, Key=key)["Body"] as stream:
            return stream.read()
    if not railway:
        try:
            s.head_bucket(Bucket=cfg.bucket)
        except ClientError as e:
            if e.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                raise
            try:
                s.create_bucket(Bucket=cfg.bucket)
            except ClientError as conflict:
                # Another first upload may have created this local bucket.
                if (
                    conflict.response.get("Error", {}).get("Code")
                    != "BucketAlreadyOwnedByYou"
                ):
                    raise
                s.head_bucket(Bucket=cfg.bucket)
    s.put_object(Bucket=cfg.bucket, Key=key, Body=body)


def client():
    railway = cfg.s3_endpoint == "https://t3.storageapi.dev"
    s = boto3.client(
        "s3",
        endpoint_url=cfg.s3_endpoint,
        aws_access_key_id=cfg.s3_user,
        aws_secret_access_key=cfg.s3_password.get_secret_value(),
        region_name="auto" if railway else "us-east-1",
        config=Config(
            connect_timeout=5,
            read_timeout=20,
            retries={"total_max_attempts": 3},
            s3={"addressing_style": "virtual"} if railway else None,
        ),
    )
    return s, railway


def discard(key):
    from uuid import UUID

    if UUID(key).hex != key:
        raise ValueError("Invalid staged object ID")
    if not cfg.s3_endpoint:
        (local_objects / key).unlink(missing_ok=True)
    else:
        client()[0].delete_object(Bucket=cfg.bucket, Key=key)
