"""임시: 기존 URL 중지(2027-03-22쯤) 뒤 backfill_v1_v2.py와 함께 삭제한다."""

from datetime import date
from unittest.mock import MagicMock

import pytest

from seoul_shops.common.industries import INDUSTRIES
from seoul_shops.extract import backfill_v1_v2

D = date(2026, 1, 1)
LIMIT = RuntimeError("API 오류 응답: clinic (HTTP 429, resultCode=22, ...)")
OTHER = RuntimeError("API 요청 실패: clinic (ConnectionError)")


@pytest.mark.parametrize(
    ("industry", "results", "suffixes", "expected"),
    [
        ("clinic", [None], [""], {}),
        ("clinic", [LIMIT, None], ["", "_v2"], {}),
        ("clinic", [LIMIT, LIMIT], ["", "_v2"], {"clinic": LIMIT}),
        ("clinic", [OTHER], [""], {"clinic": OTHER}),
        ("pharmacy", [LIMIT], [""], {"pharmacy": LIMIT}),
    ],
    ids=["v1_ok", "v1_limit", "both_limit", "v1_other_error", "no_v2_industry"],
)
def test_run_history_v1_v2(monkeypatch, industry, results, suffixes, expected):
    """기존 URL로 받고, 한도를 넘었을 때만 새 URL로 다시 받는다. 새 URL이 없는 업종은 한 번만 받는다."""
    original = INDUSTRIES[industry]
    used, remaining = [], iter(results)

    def fake_run_history(client, collected_date, industries):
        assert (collected_date, industries) == (D, [industry])
        used.append(INDUSTRIES[industry].api_suffix)
        error = next(remaining)
        return {industry: error} if error else {}

    client = MagicMock()
    client.list_objects_v2.return_value = {"KeyCount": 0}
    monkeypatch.setattr(backfill_v1_v2, "run_history", fake_run_history)
    assert backfill_v1_v2.run_history_v1_v2(client, D, industry) == expected
    assert used == suffixes
    assert INDUSTRIES[industry] is original


def test_skips_collected_date(monkeypatch):
    """해당 업종·수집일자의 manifest가 이미 있으면 API를 호출하지 않고 성공으로 끝낸다."""
    client, run_history = MagicMock(), MagicMock()
    client.list_objects_v2.return_value = {"KeyCount": 1}
    monkeypatch.setattr(backfill_v1_v2, "run_history", run_history)
    assert backfill_v1_v2.run_history_v1_v2(client, D, "clinic") == {}
    client.list_objects_v2.assert_called_once_with(
        Bucket="seoul-shops-raw",
        Prefix="businesses/incremental/industry=clinic/date=2026-01-01/_manifest.json",
    )
    run_history.assert_not_called()
