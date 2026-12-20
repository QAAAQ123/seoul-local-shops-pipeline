import json
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
import requests
from botocore.exceptions import EndpointConnectionError

from seoul_shops.common import storage
from seoul_shops.extract.runner import run_api, run_csv, run_history

TEST_BUCKET = "seoul-shops-raw-extract-test"
D = date(2026, 12, 12)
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
    """API 응답 mock. pet_grooming만 1건, 나머지는 0건."""
    items = [{"MNG_NO": "1"}] if "/pet_grooming/" in url else []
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


def run_all(client):
    """초기 적재(CSV 19개 업종, API 동물 미용업)를 실행하고 실패 dict를 반환한다."""
    with patch("requests.get", side_effect=csv_resp):
        csv_errors = run_csv(client, bucket=TEST_BUCKET)
    with patch("requests.get", side_effect=api_resp):
        api_errors = run_api(client, bucket=TEST_BUCKET)
    return csv_errors, api_errors


def test_keys_match_trd(client):
    """초기 적재 결과가 TRD 키 구조(CSV 19개 업종 + API 동물미용업, 각 데이터와 manifest)와 같다."""
    assert run_all(client) == ({}, {})
    ks = keys(client)
    base = "businesses/initial/industry={}/{}"
    assert base.format("pharmacy", "data.csv") in ks
    assert base.format("pharmacy", "_manifest.json") in ks
    assert base.format("pet_grooming", "data.json") in ks
    assert base.format("pet_grooming", "data.csv") not in ks
    assert len(ks) == (19 + 1) * 2


def test_rerun_same_date_is_idempotent(client):
    """초기 적재를 다시 실행해도 키와 데이터가 같다."""
    run_all(client)
    first_keys, first = keys(client), snapshot(client)
    run_all(client)
    assert keys(client) == first_keys
    assert snapshot(client) == first


def test_failure_leaves_no_data_for_that_industry(client):
    """실패한 업종은 데이터를 남기지 않고 다른 업종은 저장되며, 그 업종만 다시 실행하면 채워진다."""

    def flaky(url, **kw):
        if "OA-16480" in url:  # clinic
            raise requests.ConnectionError("down")
        return csv_resp(url, **kw)

    with patch("requests.get", side_effect=flaky):
        errors = run_csv(client, bucket=TEST_BUCKET)
    assert list(errors) == ["clinic"]
    ks = keys(client)
    assert not any("industry=clinic/" in k for k in ks)
    assert any("industry=pharmacy/" in k and k.endswith("data.csv") for k in ks)

    with patch("requests.get", side_effect=csv_resp):
        assert run_csv(client, ["clinic"], bucket=TEST_BUCKET) == {}
    assert any("industry=clinic/" in k and k.endswith("data.csv") for k in keys(client))


def test_history_keys_and_empty_array(client):
    """이력 수집은 20개 업종 증분 키에 저장하고, 결과가 없으면 빈 배열을 저장한다."""
    with patch("requests.get", side_effect=api_resp):
        assert run_history(client, D, bucket=TEST_BUCKET) == {}
    ks = keys(client)
    base = "businesses/incremental/industry={}/date=2026-12-12/{}"
    assert base.format("clinic", "_manifest.json") in ks
    assert len(ks) == 20 * 2
    body = client.get_object(Bucket=TEST_BUCKET, Key=base.format("clinic", "data.json"))
    assert json.loads(body["Body"].read()) == []
    body = client.get_object(
        Bucket=TEST_BUCKET, Key=base.format("pet_grooming", "data.json")
    )
    assert json.loads(body["Body"].read()) == [{"MNG_NO": "1"}]


def test_history_rerun_same_date_is_idempotent(client):
    """같은 수집일자로 이력 수집을 다시 실행해도 키와 데이터가 같다."""
    with patch("requests.get", side_effect=api_resp):
        run_history(client, D, bucket=TEST_BUCKET)
        first_keys, first = keys(client), snapshot(client)
        run_history(client, D, bucket=TEST_BUCKET)
    assert keys(client) == first_keys
    assert snapshot(client) == first
