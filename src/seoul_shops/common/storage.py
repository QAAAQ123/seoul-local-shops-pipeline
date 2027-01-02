import json
import os
from datetime import date
from typing import IO

import boto3
from botocore.client import BaseClient

BUCKET = "seoul-shops-raw"


def get_client() -> BaseClient:
    """환경변수 설정으로 S3(MinIO) 클라이언트를 만든다.

    Returns:
        boto3 S3 클라이언트.
    """
    return boto3.client(
        "s3",
        endpoint_url=os.environ.get("S3_ENDPOINT_URL", "http://localhost:9000"),
        aws_access_key_id=os.environ.get("S3_ACCESS_KEY", "minioadmin") or None,
        aws_secret_access_key=os.environ.get("S3_SECRET_KEY", "minioadmin") or None,
        region_name=os.environ.get("S3_REGION", "us-east-1"),
    )


def raw_key(industry: str, name: str, collected_date: date | None = None) -> str:
    """raw 객체 키를 만든다. 수집일자가 없으면 초기 적재, 있으면 증분 키다.

    Args:
        industry: 업종 영어 키.
        name: 객체 이름 (예: "data.csv").
        collected_date: 증분의 수집일자 D. None이면 초기 적재.

    Returns:
        "businesses/initial/industry={industry}/{name}" 또는
        "businesses/incremental/industry={industry}/date=YYYY-MM-DD/{name}".
    """
    if collected_date is None:
        return f"businesses/initial/industry={industry}/{name}"
    return f"businesses/incremental/industry={industry}/date={collected_date:%Y-%m-%d}/{name}"


def put_raw(
    client: BaseClient, key: str, body: bytes | IO[bytes], bucket: str = BUCKET
) -> None:
    """객체를 저장한다. 같은 키가 있으면 덮어쓴다(같은 날 재실행이 멱등해진다)

    Args:
        client: S3 클라이언트.
        key: 객체 키.
        body: 바이트 또는 바이너리 파일 객체.
        bucket: 버킷 이름.
    """
    client.put_object(Bucket=bucket, Key=key, Body=body)


def put_manifest(
    client: BaseClient,
    industry: str,
    manifest: dict,
    collected_date: date | None = None,
    bucket: str = BUCKET,
) -> None:
    """키 폴더 안에 `_manifest.json`을 UTF-8 JSON으로 쓴다.

    Args:
        client: S3 클라이언트.
        industry: 업종 영어 키.
        manifest: 수집 메타데이터.
        collected_date: 증분의 수집일자 D. None이면 초기 적재.
        bucket: 버킷 이름.
    """
    body = json.dumps(manifest, ensure_ascii=False).encode("utf-8")
    put_raw(client, raw_key(industry, "_manifest.json", collected_date), body, bucket)
