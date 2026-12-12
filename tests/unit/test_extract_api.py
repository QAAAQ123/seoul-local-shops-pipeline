import json
from datetime import date, datetime
from unittest.mock import MagicMock, patch

import pytest
import requests

from seoul_shops.extract.extract_api import extract_api

RUN_DATE = date(2026, 12, 12)
SECRET = "SECRET-KEY-123"
KEY = "businesses/api/industry=pharmacy/date=2026-12-12/data.json"
MANIFEST_KEY = "businesses/api/industry=pharmacy/date=2026-12-12/_manifest.json"


class FakeClient:
    """put_object 호출 시점의 본문을 바이트로 저장하는 가짜 S3 클라이언트."""

    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body):  # noqa: N803
        self.objects[Key] = Body if isinstance(Body, bytes) else Body.read()


def page(total, items, code="00"):
    """API 응답 mock을 만든다."""
    body = {"totalCount": total}
    if items is not None:
        body["items"] = {"item": items}
    return response({"response": {"header": {"resultCode": code}, "body": body}})


def response(data, status=200):
    """HTTP 응답 mock을 만든다. data가 예외면 json()이 그 예외를 던진다."""
    resp = MagicMock(status_code=status, ok=status < 400)
    if isinstance(data, Exception):
        resp.json.side_effect = data
    else:
        resp.json.return_value = data
    return resp


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setenv("DATA_GO_KR_API_KEY", SECRET)


def test_pages_merged_into_one_array():
    client = FakeClient()
    pages = [
        page(250, [{"MNG_NO": str(i)} for i in range(100)]),
        page(250, [{"MNG_NO": str(i)} for i in range(100, 200)]),
        page(250, [{"MNG_NO": str(i)} for i in range(200, 250)]),
    ]
    with patch("requests.get", side_effect=pages) as get:
        key = extract_api(client, "pharmacy", RUN_DATE)
    assert key == KEY
    assert get.call_count == 3
    assert [c.kwargs["params"]["pageNo"] for c in get.call_args_list] == [1, 2, 3]
    rows = json.loads(client.objects[KEY])
    assert [r["MNG_NO"] for r in rows] == [str(i) for i in range(250)]
    manifest = json.loads(client.objects[MANIFEST_KEY])
    assert manifest["total_count"] == 250
    assert manifest["pages"] == 3


def test_zero_rows_stores_empty_array():
    client = FakeClient()
    with patch("requests.get", return_value=page(0, None)) as get:
        extract_api(client, "pharmacy", RUN_DATE)
    assert get.call_count == 1
    assert json.loads(client.objects[KEY]) == []


def test_single_item_dict_becomes_list_and_korean_kept():
    client = FakeClient()
    with patch("requests.get", return_value=page(1, {"BPLC_NM": "약국"})):
        extract_api(client, "pharmacy", RUN_DATE)
    assert "약국" in client.objects[KEY].decode("utf-8")
    assert json.loads(client.objects[KEY]) == [{"BPLC_NM": "약국"}]


def test_since_until_become_cond_params():
    with patch("requests.get", return_value=page(0, None)) as get:
        extract_api(
            FakeClient(),
            "pharmacy",
            RUN_DATE,
            since=datetime(2026, 12, 11),
            until=datetime(2026, 12, 12, 1, 2, 3),
        )
    params = get.call_args.kwargs["params"]
    assert params["cond[OPN_ATMY_GRP_CD::EQ]"] == "6110000_ALL"
    assert params["cond[DAT_UPDT_PNT::GTE]"] == "20261211000000"
    assert params["cond[DAT_UPDT_PNT::LT]"] == "20261212010203"
    assert params["numOfRows"] == 100
    assert params["returnType"] == "json"
    assert get.call_args.kwargs["timeout"]
    assert get.call_args.args[0].endswith("/1741000/pharmacies/info")


def test_no_dates_means_no_date_condition():
    with patch("requests.get", return_value=page(0, None)) as get:
        extract_api(FakeClient(), "pharmacy", RUN_DATE)
    params = get.call_args.kwargs["params"]
    assert not any("DAT_UPDT_PNT" in k for k in params)


def test_secret_not_in_stored_objects():
    client = FakeClient()
    with patch("requests.get", return_value=page(1, [{"a": 1}])):
        extract_api(client, "pharmacy", RUN_DATE, since=datetime(2026, 12, 11))
    assert all(SECRET.encode() not in v for v in client.objects.values())
    manifest = json.loads(client.objects[MANIFEST_KEY])
    assert manifest["conditions"]["since"]
    assert manifest["source_url"].endswith("/pharmacies/info")


def test_midway_failure_writes_nothing():
    client = FakeClient()
    first = page(250, [{"a": 1}] * 100)
    with (
        patch("requests.get", side_effect=[first, requests.ConnectionError("끊김")]),
        pytest.raises(RuntimeError),
    ):
        extract_api(client, "pharmacy", RUN_DATE)
    assert client.objects == {}


def test_non_json_response_raises_with_http_status_without_secret():
    err = requests.JSONDecodeError("Expecting value", f"<xml>{SECRET}</xml>", 0)
    resp = response(err, status=500)
    with patch("requests.get", return_value=resp), pytest.raises(RuntimeError) as exc:
        extract_api(FakeClient(), "pharmacy", RUN_DATE)
    assert "응답 형식 오류" in str(exc.value)
    assert "HTTP 500" in str(exc.value)
    assert SECRET not in str(exc.value)
    assert exc.value.__cause__ is None


def test_gateway_error_shows_http_status_and_code():
    gateway = {
        "OpenAPI_ServiceResponse": {
            "cmmMsgHeader": {
                "errMsg": "SERVICE_KEY_IS_NOT_REGISTERED_ERROR",
                "returnAuthMsg": "등록되지 않은 서비스키",
                "returnReasonCode": "30",
            }
        }
    }
    client = FakeClient()
    with (
        patch("requests.get", return_value=response(gateway, status=403)),
        pytest.raises(RuntimeError) as exc,
    ):
        extract_api(client, "pharmacy", RUN_DATE)
    msg = str(exc.value)
    assert "HTTP 403" in msg
    assert "resultCode=30" in msg
    assert "SERVICE_KEY_IS_NOT_REGISTERED_ERROR" in msg
    assert client.objects == {}


def test_api_error_code_raises_without_secret():
    client = FakeClient()
    with (
        patch("requests.get", return_value=page(0, None, code="30")),
        pytest.raises(RuntimeError) as exc,
    ):
        extract_api(client, "pharmacy", RUN_DATE)
    assert SECRET not in str(exc.value)
    assert client.objects == {}


def test_api_error_code_message_and_description():
    with (
        patch("requests.get", return_value=page(0, None, code="22")),
        pytest.raises(RuntimeError) as exc,
    ):
        extract_api(FakeClient(), "pharmacy", RUN_DATE)
    msg = str(exc.value)
    assert "HTTP 200" in msg
    assert "resultCode=22" in msg
    assert "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR" in msg
    assert "일일 호출 허용량을 초과" in msg


def test_unknown_api_error_code_still_raises():
    with (
        patch("requests.get", return_value=page(0, None, code="99")),
        pytest.raises(RuntimeError) as exc,
    ):
        extract_api(FakeClient(), "pharmacy", RUN_DATE)
    assert "resultCode=99" in str(exc.value)


def test_missing_api_key_raises(monkeypatch):
    monkeypatch.delenv("DATA_GO_KR_API_KEY")
    with patch("requests.get") as get, pytest.raises(RuntimeError):
        extract_api(FakeClient(), "pharmacy", RUN_DATE)
    get.assert_not_called()


def test_rerun_overwrites_same_key():
    client = FakeClient()
    with patch("requests.get", return_value=page(1, [{"a": 1}])):
        first = extract_api(client, "pharmacy", RUN_DATE)
    with patch("requests.get", return_value=page(1, [{"a": 2}])):
        second = extract_api(client, "pharmacy", RUN_DATE)
    assert first == second
    assert json.loads(client.objects[KEY]) == [{"a": 2}]
