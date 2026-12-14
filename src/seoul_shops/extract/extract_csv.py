import csv
import io
import tempfile
from datetime import UTC, datetime
from typing import IO

import requests

from seoul_shops.common.industries import CSV_URL, INDUSTRIES
from seoul_shops.common.storage import BUCKET, put_manifest, put_raw, raw_key

CHUNK_SIZE = 1024 * 1024
TIMEOUT = (10, 300)


def extract_csv(client, industry: str, bucket: str = BUCKET) -> str:
    """서울 열린데이터광장 CSV를 받아 raw에 저장하고 data.csv 키를 반환한다.

    응답을 임시 파일로 스트리밍해 끝까지 받은 뒤에만 data.csv와 manifest를 쓴다.

    Args:
        client: S3 클라이언트.
        industry: 업종 영어 키.
        bucket: 버킷 이름.

    Returns:
        저장한 data.csv 객체 키.

    Raises:
        ValueError: CSV가 없는 업종일 때.
        RuntimeError: 다운로드 실패, HTTP 오류이거나 HTML 응답일 때.
    """
    csv_inf_id = INDUSTRIES[industry].csv_inf_id
    if csv_inf_id is None:
        raise ValueError(f"CSV가 없는 업종: {industry}")
    url = CSV_URL.format(csv_inf_id=csv_inf_id)
    key = raw_key(industry, "data.csv")
    with tempfile.TemporaryFile() as tmp:
        try:
            with requests.get(url, stream=True, timeout=TIMEOUT) as resp:
                # 잘못된 요청은 HTTP 200 + HTML 경고 페이지로 온다
                content_type = resp.headers.get("Content-Type", "")
                if not resp.ok or "text/html" in content_type:
                    raise RuntimeError(
                        f"CSV 오류 응답: {industry} "
                        f"(HTTP {resp.status_code}, {content_type})"
                    )
                for chunk in resp.iter_content(CHUNK_SIZE):
                    tmp.write(chunk)
        except requests.RequestException as e:
            raise RuntimeError(
                f"CSV 요청 실패: {industry} ({type(e).__name__})"
            ) from None
        size = tmp.tell()
        row_count = _count_rows(tmp)
        tmp.seek(0)
        put_raw(client, key, tmp, bucket)
    manifest = {
        "downloaded_at": datetime.now(UTC).isoformat(),
        "source_url": url,
        "bytes": size,
        "row_count": row_count,
    }
    put_manifest(client, industry, manifest, bucket=bucket)
    return key


def _count_rows(file: IO[bytes]) -> int:
    """CP949 CSV의 헤더를 뺀 행 수를 CSV 파서로 센다. 셀 안 줄바꿈은 한 행으로 친다.

    Args:
        file: 처음부터 읽을 바이너리 파일 객체.

    Returns:
        헤더를 뺀 행 수.
    """
    file.seek(0)
    text = io.TextIOWrapper(file, encoding="cp949", errors="replace", newline="")
    count = sum(1 for row in csv.reader(text) if row) - 1
    text.detach()
    return max(count, 0)
