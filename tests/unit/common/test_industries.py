from seoul_shops.common.industries import INDUSTRIES


def test_업종_20개():
    """업종은 20개이고, dict 키와 Industry.key가 같다."""
    assert len(INDUSTRIES) == 20
    assert all(k == v.key for k, v in INDUSTRIES.items())


def test_csv_없는_업종은_동물미용업뿐():
    """CSV(csv_inf_id)가 없는 업종은 동물미용업(pet_grooming) 하나뿐이다."""
    assert [k for k, v in INDUSTRIES.items() if v.csv_inf_id is None] == [
        "pet_grooming"
    ]


def test_신_업종_없음():
    """일반음식점(신)·휴게음식점(신) CSV(OA-23056, OA-23059)는 포함하지 않는다."""
    assert "OA-23056" not in {v.csv_inf_id for v in INDUSTRIES.values()}
    assert "OA-23059" not in {v.csv_inf_id for v in INDUSTRIES.values()}


def test_중복_없음():
    """CSV infId와 API 경로에 중복이 없다."""
    ids = [v.csv_inf_id for v in INDUSTRIES.values() if v.csv_inf_id]
    paths = [v.api_path for v in INDUSTRIES.values()]
    assert len(set(ids)) == len(ids)
    assert len(set(paths)) == len(paths)
