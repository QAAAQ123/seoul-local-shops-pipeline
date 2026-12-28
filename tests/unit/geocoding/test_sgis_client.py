from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import requests

from seoul_shops.geocoding import sgis_client
from seoul_shops.geocoding.sgis_client import SGISClient

NOW = 1_797_765_112.582  # 초
TIMEOUT_MS = "1797779512582"  # NOW + 4시간 (밀리초)


def response(data, status=200):
    """HTTP 응답 mock을 만든다. data가 예외면 json()이 그 예외를 던진다."""
    resp = MagicMock(status_code=status)
    if isinstance(data, Exception):
        resp.json.side_effect = data
    else:
        resp.json.return_value = data
    return resp


def token_ok(token="TOKEN"):
    """토큰 발급 성공 응답 mock을 만든다."""
    return response(
        {
            "errCd": 0,
            "errMsg": "Success",
            "result": {"accessToken": token, "accessTimeout": TIMEOUT_MS},
        }
    )


def geo_ok():
    """지오코딩 성공 응답 mock을 만든다."""
    return response(
        {
            "errCd": 0,
            "errMsg": "Success",
            "result": {"resultdata": [{"x": "126.97", "y": "37.56", "addr_type": "6"}]},
        }
    )


@pytest.fixture(autouse=True)
def sgis_env(monkeypatch):
    """모든 테스트에 가짜 SGIS 키를 환경변수로 넣는다."""
    monkeypatch.setenv("SGIS_SERVICE_ID", "KEY")
    monkeypatch.setenv("SGIS_SERVICE_SECRET", "SECRET")


@pytest.fixture
def now(monkeypatch):
    """모듈의 현재 시각을 고정하고 바꿀 수 있게 한다."""
    clock = {"t": NOW}
    monkeypatch.setattr(sgis_client, "time", SimpleNamespace(time=lambda: clock["t"]))
    return clock


@pytest.fixture
def client(now):
    """유효한 토큰을 가진 클라이언트."""
    c = SGISClient()
    with patch("requests.get", return_value=token_ok()):
        c._issue_token()
    return c


def test_issue_token_stores_token_and_expiry(now):
    """토큰 발급 시 토큰과 만료 예정 시각(밀리초)을 저장하고, 인증 URL·키·timeout 10초로 요청한다."""
    c = SGISClient()
    with patch("requests.get", return_value=token_ok()) as get:
        c._issue_token()
    assert c._token == "TOKEN"
    assert c._expires_at_ms == int(TIMEOUT_MS)
    assert get.call_args.args[0] == SGISClient.ACCESS_TOKEN_URL
    assert get.call_args.kwargs["params"] == {
        "consumer_key": "KEY",
        "consumer_secret": "SECRET",
    }
    assert get.call_args.kwargs["timeout"] == 10


def test_token_invalid_without_token(now):
    """토큰이 없으면 유효하지 않다."""
    assert not SGISClient()._is_token_valid()


def test_token_valid_before_margin(client, now):
    """만료 예정 시각보다 여유 시간(60초) 넘게 남았으면 토큰이 유효하다."""
    now["t"] = int(TIMEOUT_MS) / 1000 - 61
    assert client._is_token_valid()


def test_token_invalid_within_margin(client, now):
    """만료 예정 시각까지 여유 시간(60초) 이내로 남으면 토큰이 유효하지 않다."""
    now["t"] = int(TIMEOUT_MS) / 1000 - 60
    assert not client._is_token_valid()


def test_token_invalid_after_expiry(client, now):
    """만료 예정 시각이 되면 토큰이 유효하지 않다."""
    now["t"] = int(TIMEOUT_MS) / 1000
    assert not client._is_token_valid()


def test_geocode_issues_token_when_missing(now):
    """토큰이 없으면 지오코딩 전에 발급하고 그 토큰으로 요청한다."""
    c = SGISClient()
    with patch("requests.get", side_effect=[token_ok(), geo_ok()]) as get:
        c.geocode("서울 중구")
    assert get.call_count == 2
    assert get.call_args.kwargs["params"]["accessToken"] == "TOKEN"


def test_geocode_reissues_token_when_expired(client, now):
    """토큰이 만료됐으면 재발급하고 새 토큰으로 요청한다."""
    now["t"] = int(TIMEOUT_MS) / 1000 + 1
    with patch("requests.get", side_effect=[token_ok("NEW"), geo_ok()]) as get:
        client.geocode("서울 중구")
    assert get.call_count == 2
    assert get.call_args.kwargs["params"]["accessToken"] == "NEW"


def test_geocode_skips_token_when_valid(client):
    """토큰이 유효하면 발급 없이 지오코딩 URL·토큰·주소·timeout 10초로 1번만 요청한다."""
    with patch("requests.get", return_value=geo_ok()) as get:
        client.geocode("서울 중구")
    assert get.call_count == 1
    assert get.call_args.args[0] == SGISClient.GEOCODING_URL
    assert get.call_args.kwargs["params"] == {
        "accessToken": "TOKEN",
        "address": "서울 중구",
    }
    assert get.call_args.kwargs["timeout"] == 10


def test_issue_token_raises_after_six_failures(now):
    """토큰 발급이 6회(최초 + 5회) 모두 실패하면 키를 노출하지 않는 RuntimeError를 낸다."""
    c = SGISClient()
    failures = [
        response({"errCd": -100, "errMsg": "fail"}),
        requests.Timeout(),
        response(ValueError(), status=500),
        requests.ConnectionError(),
        response({"errCd": -100}),
        response({"errCd": -100}),
    ]
    with patch("requests.get", side_effect=failures) as get:
        with pytest.raises(RuntimeError) as e:
            c._issue_token()
    assert get.call_count == 6
    assert "KEY" not in str(e.value) and "SECRET" not in str(e.value)


def test_issue_token_succeeds_after_retry(now):
    """토큰 발급이 중간에 성공하면 재시도를 멈추고 유효한 토큰을 갖는다."""
    c = SGISClient()
    resps = [response({"errCd": -100}), requests.Timeout(), token_ok()]
    with patch("requests.get", side_effect=resps) as get:
        c._issue_token()
    assert get.call_count == 3
    assert c._is_token_valid()


def test_geocode_success(client):
    """지오코딩 성공(addr_type 6)이면 (float x, float y, "0")을 돌려준다."""
    with patch("requests.get", return_value=geo_ok()):
        assert client.geocode("서울 중구") == (126.97, 37.56, "0")


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (response({"errCd": -200, "errMsg": "검색결과가 존재하지 않습니다"}), "-200"),
        (requests.Timeout(), "timeout"),
        (response(ValueError(), status=502), "server error"),
        (requests.ConnectionError(), "unexpected error"),
        (response(ValueError()), "unexpected error"),
        (response({"errCd": 0, "result": {}}), "unexpected error"),
        (
            response(
                {
                    "errCd": 0,
                    "result": {
                        "resultdata": [{"x": "127.02", "y": "37.62", "addr_type": "4"}]
                    },
                }
            ),
            "addr_type 4",
        ),
    ],
)
def test_geocode_failure_returns_code_without_retry(client, result, expected):
    """실패(errCd, timeout, 서버 에러, 기타 에러, addr_type 6 아님)는 재요청 없이 (None, None, 응답 코드)를 돌려준다."""
    with patch("requests.get", side_effect=[result]) as get:
        assert client.geocode("서울 중구") == (None, None, expected)
    assert get.call_count == 1


def test_geocode_reissues_token_on_401_and_retries(client):
    """-401(토큰 오류)이면 토큰을 1번 재발급하고 새 토큰으로 1번 재요청한다."""
    resps = [response({"errCd": -401}), token_ok("NEW"), geo_ok()]
    with (
        patch("requests.get", side_effect=resps) as get,
        patch.object(client, "_issue_token", wraps=client._issue_token) as issue,
    ):
        assert client.geocode("서울 중구") == (126.97, 37.56, "0")
    assert issue.call_count == 1
    assert get.call_args.kwargs["params"]["accessToken"] == "NEW"
    assert client.request_count == 2


def test_geocode_returns_401_when_retry_fails(client):
    """재발급 후 재요청도 -401이면 더 요청하지 않고 "-401"을 돌려준다."""
    resps = [response({"errCd": -401}), token_ok("NEW"), response({"errCd": -401})]
    with (
        patch("requests.get", side_effect=resps),
        patch.object(client, "_issue_token", wraps=client._issue_token) as issue,
    ):
        assert client.geocode("서울 중구") == (None, None, "-401")
    assert issue.call_count == 1
    assert client.request_count == 2


def test_request_count_counts_only_geocoding(now):
    """요청 횟수는 지오코딩 요청만 세고(실패 포함) 토큰 발급 요청은 세지 않는다."""
    c = SGISClient()
    resps = [token_ok(), geo_ok(), response({"errCd": -200}), requests.Timeout()]
    with patch("requests.get", side_effect=resps):
        c.geocode("a")
        c.geocode("b")
        c.geocode("c")
    assert c.request_count == 3
