import tempfile
from datetime import UTC, date, datetime

import requests

from seoul_shops.common.industries import CSV_URL, INDUSTRIES
from seoul_shops.common.storage import BUCKET, put_manifest, put_raw, raw_key

CHUNK_SIZE = 1024 * 1024
TIMEOUT = (10, 300)


def extract_csv(client, industry: str, run_date: date, bucket: str = BUCKET) -> str:
    """서울 열린데이터광장 CSV를 받아 raw에 저장하고 data.csv 키를 반환한다.

    응답을 임시 파일로 스트리밍해 끝까지 받은 뒤에만 data.csv와 manifest를 쓴다.

    Args:
        client: S3 클라이언트.
        industry: 업종 영어 키.
        run_date: 수집(다운로드 실행)일.
        bucket: 버킷 이름.

    Returns:
        저장한 data.csv 객체 키.

    Raises:
        ValueError: CSV가 없는 업종일 때.
        requests.RequestException: 다운로드 실패 시.
    """
    csv_inf_id = INDUSTRIES[industry].csv_inf_id
    if csv_inf_id is None:
        raise ValueError(f"CSV가 없는 업종: {industry}")
    url = CSV_URL.format(csv_inf_id=csv_inf_id)
    key = raw_key("csv", industry, run_date, "data.csv")
    with tempfile.TemporaryFile() as tmp:
        with requests.get(url, stream=True, timeout=TIMEOUT) as resp:
            resp.raise_for_status()
            for chunk in resp.iter_content(CHUNK_SIZE):
                tmp.write(chunk)
        size = tmp.tell()
        tmp.seek(0)
        put_raw(client, key, tmp, bucket)
    manifest = {
        "downloaded_at": datetime.now(UTC).isoformat(),
        "source_url": url,
        "bytes": size,
    }
    put_manifest(client, "csv", industry, run_date, manifest, bucket)
    return key
