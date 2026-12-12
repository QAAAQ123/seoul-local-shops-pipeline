import json
import os
from datetime import date
from typing import IO

import boto3
from botocore.client import BaseClient

BUCKET = "seoul-shops-raw"
REGION = "us-east-1"


def get_client() -> BaseClient:
    """환경변수 설정으로 S3(MinIO) 클라이언트를 만든다.

    Returns:
        boto3 S3 클라이언트.
    """
    return boto3.client(
        "s3",
        endpoint_url=os.environ.get("S3_ENDPOINT_URL", "http://localhost:9000"),
        aws_access_key_id=os.environ.get("S3_ACCESS_KEY", "minioadmin"),
        aws_secret_access_key=os.environ.get("S3_SECRET_KEY", "minioadmin"),
        region_name=REGION,
    )


def raw_key(source: str, industry: str, run_date: date, name: str) -> str:
    """raw 객체 키를 만든다.

    Args:
        source: 원천 ("csv" 또는 "api").
        industry: 업종 영어 키.
        run_date: 수집(다운로드 실행)일.
        name: 객체 이름 (예: "data.csv").

    Returns:
        "businesses/{source}/industry={industry}/date=YYYY-MM-DD/{name}".
    """
    return f"businesses/{source}/industry={industry}/date={run_date:%Y-%m-%d}/{name}"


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
    source: str,
    industry: str,
    run_date: date,
    manifest: dict,
    bucket: str = BUCKET,
) -> None:
    """키 폴더 안에 `_manifest.json`을 UTF-8 JSON으로 쓴다.

    Args:
        client: S3 클라이언트.
        source: 원천 ("csv" 또는 "api").
        industry: 업종 영어 키.
        run_date: 수집일.
        manifest: 수집 메타데이터.
        bucket: 버킷 이름.
    """
    body = json.dumps(manifest, ensure_ascii=False).encode("utf-8")
    put_raw(client, raw_key(source, industry, run_date, "_manifest.json"), body, bucket)
