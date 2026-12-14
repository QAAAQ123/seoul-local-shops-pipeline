from collections.abc import Callable
from datetime import date

from seoul_shops.extract.extract_api import extract_api, extract_history
from seoul_shops.extract.extract_csv import extract_csv
from seoul_shops.common.industries import INDUSTRIES
from seoul_shops.common.storage import BUCKET


def _run(task: Callable[[str], object], keys: list[str]) -> dict[str, Exception]:
    """업종별로 task를 실행하고 실패한 업종의 예외를 모은다."""
    errors = {}
    for key in keys:
        try:
            task(key)
        except Exception as e:  # noqa: BLE001 - 한 업종 실패가 나머지를 막지 않게 한다
            errors[key] = e
    return errors


def run_csv(
    client,
    industries: list[str] | None = None,
    bucket: str = BUCKET,
) -> dict[str, Exception]:
    """CSV를 업종별로 받는다.

    Args:
        client: S3 클라이언트.
        industries: 대상 업종. None이면 CSV가 있는 업종 전체.
        bucket: 버킷 이름.

    Returns:
        실패한 업종 → 예외. 전부 성공하면 빈 dict.
    """
    keys = industries or [k for k, i in INDUSTRIES.items() if i.csv_inf_id]
    return _run(lambda k: extract_csv(client, k, bucket), keys)


def run_api(
    client,
    industries: list[str] | None = None,
    bucket: str = BUCKET,
) -> dict[str, Exception]:
    """API /info 초기 적재를 업종별로 받는다.

    Args:
        client: S3 클라이언트.
        industries: 대상 업종. None이면 CSV가 없는 업종 전체.
        bucket: 버킷 이름.

    Returns:
        실패한 업종 → 예외. 전부 성공하면 빈 dict.
    """
    keys = industries or [k for k, i in INDUSTRIES.items() if not i.csv_inf_id]
    return _run(lambda k: extract_api(client, k, bucket), keys)


def run_history(
    client,
    collected_date: date,
    industries: list[str] | None = None,
    bucket: str = BUCKET,
) -> dict[str, Exception]:
    """API /history로 수집일자 D의 변동분을 업종별로 받는다.

    Args:
        client: S3 클라이언트.
        collected_date: 수집일자 D.
        industries: 대상 업종. None이면 20개 전체.
        bucket: 버킷 이름.

    Returns:
        실패한 업종 → 예외. 전부 성공하면 빈 dict.
    """
    keys = industries or list(INDUSTRIES)
    return _run(lambda k: extract_history(client, k, collected_date, bucket), keys)
