import json
from datetime import date

import pytest
from botocore.exceptions import EndpointConnectionError

from seoul_shops.common import storage

TEST_BUCKET = "seoul-shops-raw-test"


@pytest.fixture
def client():
    c = storage.get_client()
    try:
        c.create_bucket(Bucket=TEST_BUCKET)
    except EndpointConnectionError:
        pytest.skip("MinIO에 연결할 수 없음")
    yield c
    for obj in c.list_objects_v2(Bucket=TEST_BUCKET).get("Contents", []):
        c.delete_object(Bucket=TEST_BUCKET, Key=obj["Key"])
    c.delete_bucket(Bucket=TEST_BUCKET)


def test_put_raw(client):
    storage.put_raw(client, "a/b.csv", b"\xb0\xa1", bucket=TEST_BUCKET)
    assert (
        client.get_object(Bucket=TEST_BUCKET, Key="a/b.csv")["Body"].read()
        == b"\xb0\xa1"
    )


def test_put_manifest(client):
    manifest = {"url": "http://x", "시각": "2026-12-12"}
    storage.put_manifest(
        client, "csv", "pharmacy", date(2026, 12, 12), manifest, bucket=TEST_BUCKET
    )
    key = "businesses/csv/industry=pharmacy/date=2026-12-12/_manifest.json"
    body = client.get_object(Bucket=TEST_BUCKET, Key=key)["Body"].read()
    assert json.loads(body.decode("utf-8")) == manifest
