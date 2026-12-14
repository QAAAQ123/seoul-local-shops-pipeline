from datetime import date

from seoul_shops.common import storage


def test_raw_key_초기():
    key = storage.raw_key("pharmacy", "data.csv")
    assert key == "businesses/initial/industry=pharmacy/data.csv"


def test_raw_key_증분():
    key = storage.raw_key("pharmacy", "data.json", date(2026, 12, 12))
    assert key == "businesses/incremental/industry=pharmacy/date=2026-12-12/data.json"


def test_get_client_기본값(monkeypatch):
    for name in ("S3_ENDPOINT_URL", "S3_ACCESS_KEY", "S3_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)
    client = storage.get_client()
    assert client.meta.endpoint_url == "http://localhost:9000"
    assert client._request_signer._credentials.access_key == "minioadmin"


def test_get_client_환경변수_오버라이드(monkeypatch):
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://example:1234")
    monkeypatch.setenv("S3_ACCESS_KEY", "ak")
    client = storage.get_client()
    assert client.meta.endpoint_url == "http://example:1234"
    assert client._request_signer._credentials.access_key == "ak"
