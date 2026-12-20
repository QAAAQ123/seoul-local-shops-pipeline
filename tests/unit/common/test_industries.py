from seoul_shops.common.industries import INDUSTRIES


def test_업종_20개():
    assert len(INDUSTRIES) == 20
    assert all(k == v.key for k, v in INDUSTRIES.items())


def test_csv_없는_업종은_동물미용업뿐():
    assert [k for k, v in INDUSTRIES.items() if v.csv_inf_id is None] == [
        "pet_grooming"
    ]


def test_신_업종_없음():
    assert "OA-23056" not in {v.csv_inf_id for v in INDUSTRIES.values()}
    assert "OA-23059" not in {v.csv_inf_id for v in INDUSTRIES.values()}


def test_중복_없음():
    ids = [v.csv_inf_id for v in INDUSTRIES.values() if v.csv_inf_id]
    paths = [v.api_path for v in INDUSTRIES.values()]
    assert len(set(ids)) == len(ids)
    assert len(set(paths)) == len(paths)
