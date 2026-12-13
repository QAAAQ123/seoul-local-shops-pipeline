import json
from datetime import date, datetime
from unittest.mock import MagicMock, patch

import pytest
import requests
from botocore.exceptions import EndpointConnectionError

from seoul_shops.common import storage
from seoul_shops.extract.runner import run_api, run_csv

TEST_BUCKET = "seoul-shops-raw-extract-test"
D1 = date(2026, 12, 12)
D2 = date(2026, 12, 13)
SINCE = datetime(2026, 12, 11)
UNTIL = datetime(2026, 12, 12)
CSV_BYTES = b"\xb0\xa1,\xb3\xaa\n1,2\n"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATA_GO_KR_API_KEY", "test-key")
    c = storage.get_client()
    try:
        c.create_bucket(Bucket=TEST_BUCKET)
    except EndpointConnectionError:
        pytest.skip("MinIO에 연결할 수 없음")
    yield c
    for obj in c.list_objects_v2(Bucket=TEST_BUCKET).get("Contents", []):
        c.delete_object(Bucket=TEST_BUCKET, Key=obj["Key"])
    c.delete_bucket(Bucket=TEST_BUCKET)


def csv_resp(url, **_):
    """CSV 다운로드 응답 mock."""
    resp = MagicMock(status_code=200, ok=True)
    resp.headers = {"Content-Type": "application/x-msdownload;charset=CP949"}
    resp.__enter__.return_value = resp
    resp.iter_content.return_value = [CSV_BYTES]
    return resp


def api_resp(url, **_):
    """API 응답 mock. pharmacy만 1건, 나머지는 변경 0건."""
    items = [{"MNG_NO": "1"}] if "/pharmacies/" in url else []
    resp = MagicMock(status_code=200, ok=True)
    resp.json.return_value = {
        "response": {
            "header": {"resultCode": "0"},
            "body": {"totalCount": len(items), "items": {"item": items}},
        }
    }
    return resp


def snapshot(client):
    """버킷의 {키: 본문} (manifest 제외)."""
    objs = client.list_objects_v2(Bucket=TEST_BUCKET).get("Contents", [])
    return {
        o["Key"]: client.get_object(Bucket=TEST_BUCKET, Key=o["Key"])["Body"].read()
        for o in objs
        if not o["Key"].endswith("_manifest.json")
    }


def keys(client):
    """버킷의 전체 키 집합."""
    return {
        o["Key"] for o in client.list_objects_v2(Bucket=TEST_BUCKET).get("Contents", [])
    }


def run_all(client, run_date):
    """CSV·API를 전체 업종으로 실행하고 실패 dict를 반환한다."""
    with patch("requests.get", side_effect=csv_resp):
        csv_errors = run_csv(client, run_date, bucket=TEST_BUCKET)
    with patch("requests.get", side_effect=api_resp):
        api_errors = run_api(client, run_date, SINCE, UNTIL, bucket=TEST_BUCKET)
    return csv_errors, api_errors


def test_keys_match_trd(client):
    assert run_all(client, D1) == ({}, {})
    ks = keys(client)
    base = "businesses/{}/industry={}/date=2026-12-12/{}"
    assert base.format("csv", "pharmacy", "data.csv") in ks
    assert base.format("csv", "pharmacy", "_manifest.json") in ks
    assert base.format("api", "pharmacy", "data.json") in ks
    assert base.format("api", "pet_grooming", "data.json") in ks
    assert base.format("csv", "pet_grooming", "data.csv") not in ks
    assert len(ks) == (19 + 20) * 2


def test_rerun_same_date_is_idempotent(client):
    run_all(client, D1)
    first_keys, first = keys(client), snapshot(client)
    run_all(client, D1)
    assert keys(client) == first_keys
    assert snapshot(client) == first


def test_other_date_adds_new_partition(client):
    run_all(client, D1)
    before = keys(client)
    run_all(client, D2)
    after = keys(client)
    assert before < after
    assert len(after) == len(before) * 2
    assert all("date=2026-12-13" in k for k in after - before)


def test_failure_leaves_no_data_for_that_industry(client):
    def flaky(url, **kw):
        if "OA-16480" in url:  # clinic
            raise requests.ConnectionError("down")
        return csv_resp(url, **kw)

    with patch("requests.get", side_effect=flaky):
        errors = run_csv(client, D1, bucket=TEST_BUCKET)
    assert list(errors) == ["clinic"]
    ks = keys(client)
    assert not any("industry=clinic/" in k for k in ks)
    assert any("industry=pharmacy/" in k and k.endswith("data.csv") for k in ks)

    with patch("requests.get", side_effect=csv_resp):
        assert run_csv(client, D1, ["clinic"], bucket=TEST_BUCKET) == {}
    assert any("industry=clinic/" in k and k.endswith("data.csv") for k in keys(client))


def test_api_zero_changes_writes_empty_array(client):
    run_all(client, D1)
    key = "businesses/api/industry=clinic/date=2026-12-12/data.json"
    body = client.get_object(Bucket=TEST_BUCKET, Key=key)["Body"].read()
    assert json.loads(body) == []
    key = "businesses/api/industry=pharmacy/date=2026-12-12/data.json"
    body = client.get_object(Bucket=TEST_BUCKET, Key=key)["Body"].read()
    assert json.loads(body) == [{"MNG_NO": "1"}]
