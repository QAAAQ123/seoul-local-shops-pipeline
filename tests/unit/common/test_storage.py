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
    """환경변수가 없으면 로컬 MinIO 기본값(localhost:9000, minioadmin, us-east-1)으로 클라이언트를 만든다."""
    for name in ("S3_ENDPOINT_URL", "S3_ACCESS_KEY", "S3_SECRET_KEY", "S3_REGION"):
        monkeypatch.delenv(name, raising=False)
    client = storage.get_client()
    assert client.meta.endpoint_url == "http://localhost:9000"
    assert client._request_signer._credentials.access_key == "minioadmin"
    assert client.meta.region_name == "us-east-1"


def test_get_client_env_override(monkeypatch):
    """S3 엔드포인트·접속 키·리전 환경변수가 있으면 그 값으로 클라이언트를 만든다."""
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://example:1234")
    monkeypatch.setenv("S3_ACCESS_KEY", "ak")
    monkeypatch.setenv("S3_REGION", "ap-southeast-2")
    client = storage.get_client()
    assert client.meta.endpoint_url == "http://example:1234"
    assert client._request_signer._credentials.access_key == "ak"
    assert client.meta.region_name == "ap-southeast-2"


def test_get_client_empty_keys_use_aws_default_credentials(monkeypatch):
    """접속 키가 빈 문자열이면 minioadmin 대신 AWS 기본 인증을 쓴다(EC2에서는 IAM 역할).

    단위 테스트에는 IAM 역할이 없어 AWS 기본 인증 중 하나인 환경변수로 대신 확인한다.
    """
    monkeypatch.setenv("S3_ACCESS_KEY", "")
    monkeypatch.setenv("S3_SECRET_KEY", "")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "aws-default")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "aws-default-secret")
    client = storage.get_client()
    assert client._request_signer._credentials.access_key == "aws-default"
