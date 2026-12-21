from datetime import date
from unittest.mock import patch

from seoul_shops.extract.runner import run_api, run_csv, run_history

D = date(2026, 12, 12)


def test_run_csv_default_excludes_pet_grooming():
    """업종을 지정하지 않으면 CSV가 있는 19개 업종만 받고 동물미용업은 제외한다."""
    with patch("seoul_shops.extract.runner.extract_csv") as ex:
        assert run_csv(object()) == {}
    called = [c.args[1] for c in ex.call_args_list]
    assert len(called) == 19
    assert "pet_grooming" not in called


def test_run_api_default_only_industries_without_csv():
    """업종을 지정하지 않으면 API 초기 적재는 CSV가 없는 동물미용업만 받는다."""
    with patch("seoul_shops.extract.runner.extract_api") as ex:
        assert run_api(object()) == {}
    assert [c.args[1] for c in ex.call_args_list] == ["pet_grooming"]


def test_run_history_default_all_industries():
    """업종을 지정하지 않으면 이력 수집은 20개 업종 전체를 같은 수집일자로 받는다."""
    with patch("seoul_shops.extract.runner.extract_history") as ex:
        assert run_history(object(), D) == {}
    assert len(ex.call_args_list) == 20
    assert all(c.args[2] == D for c in ex.call_args_list)


def test_run_csv_failure_continues_and_returns_errors():
    """한 업종 CSV 수집이 실패해도 나머지 업종을 계속 받고, 실패한 업종의 예외를 돌려준다."""
    err = RuntimeError("boom")

    def fake(client, industry, bucket):
        if industry == "clinic":
            raise err

    with patch("seoul_shops.extract.runner.extract_csv", side_effect=fake) as ex:
        assert run_csv(object()) == {"clinic": err}
    assert len(ex.call_args_list) == 19


def test_run_history_failure_continues_and_returns_errors():
    """한 업종 이력 수집이 실패해도 나머지 업종을 계속 받고, 실패한 업종의 예외를 돌려준다."""
    err = RuntimeError("boom")

    def fake(client, industry, collected_date, bucket):
        if industry == "pharmacy":
            raise err

    with patch("seoul_shops.extract.runner.extract_history", side_effect=fake) as ex:
        assert run_history(object(), D) == {"pharmacy": err}
    assert len(ex.call_args_list) == 20


def test_industries_subset_only():
    """업종을 지정하면 지정한 업종만 순서대로 받는다."""
    with patch("seoul_shops.extract.runner.extract_csv") as ex:
        run_csv(object(), ["pharmacy"], bucket="b")
    ex.assert_called_once()
    assert ex.call_args.args[1] == "pharmacy"
    with patch("seoul_shops.extract.runner.extract_history") as ex:
        run_history(object(), D, ["clinic", "fitness_center"])
    assert [c.args[1] for c in ex.call_args_list] == ["clinic", "fitness_center"]
