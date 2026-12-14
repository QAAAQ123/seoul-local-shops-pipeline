from datetime import date
from unittest.mock import patch

from seoul_shops.extract.runner import run_api, run_csv, run_history

D = date(2026, 12, 12)


def test_run_csv_default_excludes_pet_grooming():
    with patch("seoul_shops.extract.runner.extract_csv") as ex:
        assert run_csv(object()) == {}
    called = [c.args[1] for c in ex.call_args_list]
    assert len(called) == 19
    assert "pet_grooming" not in called


def test_run_api_default_only_industries_without_csv():
    with patch("seoul_shops.extract.runner.extract_api") as ex:
        assert run_api(object()) == {}
    assert [c.args[1] for c in ex.call_args_list] == ["pet_grooming"]


def test_run_history_default_all_industries():
    with patch("seoul_shops.extract.runner.extract_history") as ex:
        assert run_history(object(), D) == {}
    assert len(ex.call_args_list) == 20
    assert all(c.args[2] == D for c in ex.call_args_list)


def test_run_csv_failure_continues_and_returns_errors():
    err = RuntimeError("boom")

    def fake(client, industry, bucket):
        if industry == "clinic":
            raise err

    with patch("seoul_shops.extract.runner.extract_csv", side_effect=fake) as ex:
        assert run_csv(object()) == {"clinic": err}
    assert len(ex.call_args_list) == 19


def test_run_history_failure_continues_and_returns_errors():
    err = RuntimeError("boom")

    def fake(client, industry, collected_date, bucket):
        if industry == "pharmacy":
            raise err

    with patch("seoul_shops.extract.runner.extract_history", side_effect=fake) as ex:
        assert run_history(object(), D) == {"pharmacy": err}
    assert len(ex.call_args_list) == 20


def test_industries_subset_only():
    with patch("seoul_shops.extract.runner.extract_csv") as ex:
        run_csv(object(), ["pharmacy"], bucket="b")
    ex.assert_called_once()
    assert ex.call_args.args[1] == "pharmacy"
    with patch("seoul_shops.extract.runner.extract_history") as ex:
        run_history(object(), D, ["clinic", "fitness_center"])
    assert [c.args[1] for c in ex.call_args_list] == ["clinic", "fitness_center"]
