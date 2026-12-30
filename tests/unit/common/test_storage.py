from datetime import date

from seoul_shops.common import storage


def test_raw_key_initial():
    """수집일자가 없으면 초기 적재 키(businesses/initial/industry=X/파일명)를 만든다."""
    key = storage.raw_key("pharmacy", "data.csv")
    assert key == "businesses/initial/industry=pharmacy/data.csv"


def test_raw_key_incremental():
    """수집일자가 있으면 증분 키(businesses/incremental/industry=X/date=YYYY-MM-DD/파일명)를 만든다."""
    key = storage.raw_key("pharmacy", "data.json", date(2026, 12, 12))
    assert key == "businesses/incremental/industry=pharmacy/date=2026-12-12/data.json"


def test_get_client_defaults(monkeypatch):
    """환경변수가 없으면 로컬 MinIO 기본값(localhost:9000, minioadmin)으로 클라이언트를 만든다."""
    for name in ("S3_ENDPOINT_URL", "S3_ACCESS_KEY", "S3_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)
    client = storage.get_client()
    assert client.meta.endpoint_url == "http://localhost:9000"
    assert client._request_signer._credentials.access_key == "minioadmin"


def test_get_client_env_override(monkeypatch):
    """S3 엔드포인트·접속 키 환경변수가 있으면 그 값으로 클라이언트를 만든다."""
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://example:1234")
    monkeypatch.setenv("S3_ACCESS_KEY", "ak")
    client = storage.get_client()
    assert client.meta.endpoint_url == "http://example:1234"
    assert client._request_signer._credentials.access_key == "ak"
