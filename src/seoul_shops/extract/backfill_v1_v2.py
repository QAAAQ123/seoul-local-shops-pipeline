"""임시: 백필을 앞당기려고 기존 URL과 새 URL의 한도를 모두 쓴다.

기존 URL이 중지되면(2027-03-22쯤) 이 파일과 dags/backfill_incremental_v1_v2.py, 두 파일의 테스트를 삭제한다.
"""

from dataclasses import replace
from datetime import date
from unittest.mock import patch

from seoul_shops.common.industries import INDUSTRIES
from seoul_shops.common.storage import BUCKET, raw_key
from seoul_shops.extract.runner import run_history


def run_history_v1_v2(
    client, collected_date: date, industry: str
) -> dict[str, Exception]:
    """기존 URL로 변동분을 받고, 하루 한도를 넘으면 새 URL로 처음부터 다시 받는다.

    이미 받은 수집일자(manifest가 있음)는 호출하지 않고 건너뛴다.
    일간 수집이 쓰는 새 URL의 한도를 아끼려고 기존 URL을 먼저 쓴다.

    Args:
        client: S3 클라이언트.
        collected_date: 수집일자 D.
        industry: 업종 영어 키.

    Returns:
        실패한 업종 → 예외. 성공하거나 건너뛰면 빈 dict.
    """
    manifest_key = raw_key(industry, "_manifest.json", collected_date)
    if client.list_objects_v2(Bucket=BUCKET, Prefix=manifest_key)["KeyCount"]:
        return {}
    v1 = replace(INDUSTRIES[industry], api_suffix="")
    with patch.dict(INDUSTRIES, {industry: v1}):
        errors = run_history(client, collected_date, [industry])
    if INDUSTRIES[industry].api_suffix and "resultCode=22" in str(errors):
        errors = run_history(client, collected_date, [industry])
    return errors
