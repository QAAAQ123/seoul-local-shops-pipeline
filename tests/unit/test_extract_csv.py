import json
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
import requests

from seoul_shops.extract.extract_csv import extract_csv

RUN_DATE = date(2026, 12, 12)
SAMPLE = "관리번호,사업장명\n1,약국".encode("cp949")
KEY = "businesses/csv/industry=pharmacy/date=2026-12-12/data.csv"
MANIFEST_KEY = "businesses/csv/industry=pharmacy/date=2026-12-12/_manifest.json"


class FakeClient:
    """put_object 호출 시점의 본문을 바이트로 저장하는 가짜 S3 클라이언트."""

    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body):  # noqa: N803
        self.objects[Key] = Body if isinstance(Body, bytes) else Body.read()


def fake_response(chunks=(SAMPLE,), error=None):
    """requests.get 대체용 응답 mock을 만든다."""
    resp = MagicMock()
    resp.__enter__.return_value = resp
    resp.iter_content.return_value = iter(chunks)
    if error:
        resp.raise_for_status.side_effect = error
    return resp


def test_bytes_stored_unchanged():
    client = FakeClient()
    with patch("requests.get", return_value=fake_response([SAMPLE[:5], SAMPLE[5:]])):
        key = extract_csv(client, "pharmacy", RUN_DATE)
    assert key == KEY
    assert client.objects[KEY] == SAMPLE
    manifest = json.loads(client.objects[MANIFEST_KEY])
    assert manifest["bytes"] == len(SAMPLE)
    assert "OA-16484" in manifest["source_url"]
    assert manifest["downloaded_at"]


def test_pet_grooming_raises_value_error():
    with patch("requests.get") as get, pytest.raises(ValueError):
        extract_csv(FakeClient(), "pet_grooming", RUN_DATE)
    get.assert_not_called()


def test_http_error_writes_nothing():
    client = FakeClient()
    resp = fake_response(error=requests.HTTPError("500"))
    with patch("requests.get", return_value=resp), pytest.raises(requests.HTTPError):
        extract_csv(client, "pharmacy", RUN_DATE)
    assert client.objects == {}


def test_midway_failure_writes_nothing():
    client = FakeClient()
    resp = fake_response()
    resp.iter_content.side_effect = requests.ConnectionError("끊김")
    with (
        patch("requests.get", return_value=resp),
        pytest.raises(requests.ConnectionError),
    ):
        extract_csv(client, "pharmacy", RUN_DATE)
    assert client.objects == {}


def test_rerun_overwrites_same_key():
    client = FakeClient()
    with patch("requests.get", return_value=fake_response()):
        first = extract_csv(client, "pharmacy", RUN_DATE)
    with patch("requests.get", return_value=fake_response([b"new"])):
        second = extract_csv(client, "pharmacy", RUN_DATE)
    assert first == second
    assert client.objects[KEY] == b"new"
