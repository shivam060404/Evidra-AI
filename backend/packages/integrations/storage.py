from pathlib import Path

import boto3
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
    s = boto3.client(
        "s3",
        endpoint_url=cfg.s3_endpoint,
        aws_access_key_id=cfg.s3_user,
        aws_secret_access_key=cfg.s3_password.get_secret_value(),
        region_name="us-east-1",
    )
    if body is None:
        return s.get_object(Bucket=cfg.bucket, Key=key)["Body"].read()
    try:
        s.head_bucket(Bucket=cfg.bucket)
    except ClientError as e:
        if e.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
            raise
        s.create_bucket(Bucket=cfg.bucket)
    s.put_object(Bucket=cfg.bucket, Key=key, Body=body)
