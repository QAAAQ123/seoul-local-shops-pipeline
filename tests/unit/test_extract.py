from datetime import date, datetime
from unittest.mock import patch

from seoul_shops.extract.runner import run_api, run_csv

RUN_DATE = date(2026, 12, 12)
SINCE = datetime(2026, 12, 11)
UNTIL = datetime(2026, 12, 12)


def test_run_csv_default_excludes_pet_grooming():
    with patch("seoul_shops.extract.runner.extract_csv") as ex:
        assert run_csv(object(), RUN_DATE) == {}
    called = [c.args[1] for c in ex.call_args_list]
    assert len(called) == 19
    assert "pet_grooming" not in called


def test_run_api_default_all_industries():
    with patch("seoul_shops.extract.runner.extract_api") as ex:
        assert run_api(object(), RUN_DATE, SINCE, UNTIL) == {}
    assert len(ex.call_args_list) == 20


def test_run_csv_failure_continues_and_returns_errors():
    err = RuntimeError("boom")

    def fake(client, industry, run_date, bucket):
        if industry == "clinic":
            raise err

    with patch("seoul_shops.extract.runner.extract_csv", side_effect=fake) as ex:
        assert run_csv(object(), RUN_DATE) == {"clinic": err}
    assert len(ex.call_args_list) == 19


def test_run_api_failure_continues_and_returns_errors():
    err = RuntimeError("boom")

    def fake(client, industry, run_date, since, until, bucket):
        if industry == "pharmacy":
            raise err

    with patch("seoul_shops.extract.runner.extract_api", side_effect=fake) as ex:
        assert run_api(object(), RUN_DATE, SINCE, UNTIL) == {"pharmacy": err}
    assert len(ex.call_args_list) == 20


def test_industries_subset_only():
    with patch("seoul_shops.extract.runner.extract_csv") as ex:
        run_csv(object(), RUN_DATE, ["pharmacy"], bucket="b")
    ex.assert_called_once()
    assert ex.call_args.args[1:3] == ("pharmacy", RUN_DATE)
    with patch("seoul_shops.extract.runner.extract_api") as ex:
        run_api(object(), RUN_DATE, SINCE, UNTIL, ["clinic", "fitness_center"])
    assert [c.args[1] for c in ex.call_args_list] == ["clinic", "fitness_center"]
