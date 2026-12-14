import json
from unittest.mock import MagicMock, patch

import pytest
import requests

from seoul_shops.extract.extract_csv import extract_csv

SAMPLE = "관리번호,사업장명\n1,약국".encode("cp949")
KEY = "businesses/initial/industry=pharmacy/data.csv"
MANIFEST_KEY = "businesses/initial/industry=pharmacy/_manifest.json"


class FakeClient:
    """put_object 호출 시점의 본문을 바이트로 저장하는 가짜 S3 클라이언트."""

    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body):  # noqa: N803
        self.objects[Key] = Body if isinstance(Body, bytes) else Body.read()


def fake_response(
    chunks=(SAMPLE,), status=200, content_type="application/x-msdownload;charset=CP949"
):
    """requests.get 대체용 응답 mock을 만든다."""
    resp = MagicMock(status_code=status, ok=status < 400)
    resp.headers = {"Content-Type": content_type}
    resp.__enter__.return_value = resp
    resp.iter_content.return_value = iter(chunks)
    return resp


def test_bytes_stored_unchanged():
    client = FakeClient()
    with patch("requests.get", return_value=fake_response([SAMPLE[:5], SAMPLE[5:]])):
        key = extract_csv(client, "pharmacy")
    assert key == KEY
    assert client.objects[KEY] == SAMPLE
    manifest = json.loads(client.objects[MANIFEST_KEY])
    assert manifest["bytes"] == len(SAMPLE)
    assert manifest["row_count"] == 1
    assert "OA-16484" in manifest["source_url"]
    assert manifest["downloaded_at"]


def test_row_count_uses_csv_parser():
    body = '관리번호,사업장명\n1,"약\n국"\n2,b\n'.encode("cp949")
    client = FakeClient()
    with patch("requests.get", return_value=fake_response([body])):
        extract_csv(client, "pharmacy")
    assert json.loads(client.objects[MANIFEST_KEY])["row_count"] == 2
    assert client.objects[KEY] == body


def test_pet_grooming_raises_value_error():
    with patch("requests.get") as get, pytest.raises(ValueError):
        extract_csv(FakeClient(), "pet_grooming")
    get.assert_not_called()


def test_http_error_shows_status_and_writes_nothing():
    client = FakeClient()
    resp = fake_response(status=500)
    with patch("requests.get", return_value=resp), pytest.raises(RuntimeError) as exc:
        extract_csv(client, "pharmacy")
    assert "HTTP 500" in str(exc.value)
    assert client.objects == {}


def test_html_response_raises_and_writes_nothing():
    client = FakeClient()
    resp = fake_response(chunks=[b"<html>alert</html>"], content_type="text/html")
    with patch("requests.get", return_value=resp), pytest.raises(RuntimeError) as exc:
        extract_csv(client, "pharmacy")
    assert "HTTP 200" in str(exc.value)
    assert "text/html" in str(exc.value)
    assert client.objects == {}


def test_midway_failure_writes_nothing():
    client = FakeClient()
    resp = fake_response()
    resp.iter_content.side_effect = requests.ConnectionError("끊김")
    with (
        patch("requests.get", return_value=resp),
        pytest.raises(RuntimeError) as exc,
    ):
        extract_csv(client, "pharmacy")
    assert "CSV 요청 실패" in str(exc.value)
    assert exc.value.__cause__ is None
    assert client.objects == {}


def test_rerun_overwrites_same_key():
    client = FakeClient()
    with patch("requests.get", return_value=fake_response()):
        first = extract_csv(client, "pharmacy")
    with patch("requests.get", return_value=fake_response([b"new"])):
        second = extract_csv(client, "pharmacy")
    assert first == second
    assert client.objects[KEY] == b"new"
