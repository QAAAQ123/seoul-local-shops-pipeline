import subprocess
from pathlib import Path

import duckdb
import pytest
from botocore.exceptions import EndpointConnectionError

from seoul_shops.common import storage

TEST_BUCKET = "seoul-shops-mart-export-test"
DBT_DIR = Path(__file__).resolve().parents[2] / "dbt"
MACRO = DBT_DIR / "macros" / "export_to_parquet.sql"

MARTS_SQL = """
create table mart_business_current_info as
select
    business_id, local_government_code, date '2020-01-01' as permit_date,
    business_id as management_number, industry, business_name,
    '지번' as lot_number_address, '도로명' as road_name_address,
    x::double as x, y::double as y,
    business_state_code, business_state_name, survival_days
from (values
    ('aa1', '3000000', 'clinic',   '영업의원',   127.0, 37.5, '01', '영업', 10),
    ('aa2', '3000000', 'clinic',   '휴업의원',   127.1, 37.6, '02', '휴업', 20),
    ('ab1', '3010000', 'clinic',   '좌표없는곳', null,  null, '01', '영업', 30),
    ('bb1', '3000000', 'clinic',   '폐업의원',   127.2, 37.7, '03', '폐업', 40),
    ('bb2', '3010000', 'pharmacy', '말소약국',   null,  null, '04', '말소', 50)
) as t(
    business_id, local_government_code, industry, business_name,
    x, y, business_state_code, business_state_name, survival_days
);

create table mart_business_state_change_history as
select
    business_id, permit_date as change_date, '01' as business_state_code,
    '영업' as business_state_name, '개업' as change_event_name
from mart_business_current_info
union all
select
    business_id, date '2026-01-01', business_state_code,
    business_state_name, business_state_name
from mart_business_current_info
where business_state_code <> '01';

create table mart_business_info_change_history as
select
    business_id, permit_date as start_effective_date,
    null::date as end_effective_date, industry, business_name,
    lot_number_address, road_name_address, x, y
from mart_business_current_info
where business_id <> 'aa1'
union all
select
    business_id, start_date, end_date, industry, business_name,
    lot_number_address, road_name_address, x, y
from mart_business_current_info
cross join (values
    (date '2020-01-01', date '2025-12-31'),
    (date '2026-01-01', null)
) as v(start_date, end_date)
where business_id = 'aa1';
"""


def run_export(workdir):
    """workdir의 seoul_shops.duckdb를 DW로 삼아 매크로를 시험용 버킷에 실행한다.

    Args:
        workdir: 시험용 DuckDB 파일이 있는 디렉터리.
    """
    # 버킷 변수가 없으면 실제 버킷을 덮어쓰므로 실행하지 않는다
    assert "mart_bucket" in MACRO.read_text(), "매크로에 var('mart_bucket')이 없음"
    result = subprocess.run(
        [
            "dbt",
            "run-operation",
            "export_to_parquet",
            "--project-dir",
            DBT_DIR,
            "--profiles-dir",
            DBT_DIR,
            "--target-path",
            workdir / "target",
            "--log-path",
            workdir / "logs",
            "--vars",
            f"{{mart_bucket: 's3://{TEST_BUCKET}'}}",
        ],
        cwd=workdir,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.fixture(scope="module")
def workdir(tmp_path_factory):
    """작은 마트 3개가 든 seoul_shops.duckdb를 만들고 그 디렉터리를 반환한다."""
    path = tmp_path_factory.mktemp("export")
    with duckdb.connect(str(path / "seoul_shops.duckdb")) as con:
        con.execute(MARTS_SQL)
    return path


@pytest.fixture(scope="module")
def client():
    """시험용 버킷을 만들고, 끝나면 버킷과 파일을 지운다."""
    c = storage.get_client()
    try:
        c.create_bucket(Bucket=TEST_BUCKET)
    except EndpointConnectionError:
        pytest.skip("MinIO에 연결할 수 없음")
    yield c
    for obj in c.list_objects_v2(Bucket=TEST_BUCKET).get("Contents", []):
        c.delete_object(Bucket=TEST_BUCKET, Key=obj["Key"])
    c.delete_bucket(Bucket=TEST_BUCKET)


@pytest.fixture(scope="module")
def exported(client, workdir):
    """매크로를 한 번 실행한 뒤의 S3 클라이언트를 반환한다."""
    run_export(workdir)
    return client


def keys(client, prefix):
    """시험용 버킷에서 prefix로 시작하는 키 집합을 반환한다.

    Args:
        client: S3 클라이언트.
        prefix: 키 앞부분.

    Returns:
        키 집합.
    """
    objs = client.list_objects_v2(Bucket=TEST_BUCKET, Prefix=prefix)
    return {o["Key"] for o in objs.get("Contents", [])}


def query(client, tmp_path, key, columns):
    """시험용 버킷의 Parquet 파일 하나에서 지정한 열을 읽는다.

    Args:
        client: S3 클라이언트.
        tmp_path: 파일을 내려받을 디렉터리.
        key: 읽을 파일의 키.
        columns: select 절에 쓸 열 목록.

    Returns:
        정렬한 행 목록.
    """
    path = tmp_path / "data.parquet"
    client.download_file(TEST_BUCKET, key, str(path))
    return duckdb.sql(f"select {columns} from '{path}' order by all").fetchall()


def test_map_has_only_open_with_coords(exported, tmp_path):
    """지도 파일에는 좌표가 있는 영업·휴업 사업체만 있고 좌표는 FLOAT다."""
    rows = query(
        exported,
        tmp_path,
        "map.parquet",
        "business_id, industry, business_state_code, business_name, typeof(x), typeof(y)",
    )
    assert rows == [
        ("aa1", "clinic", "01", "영업의원", "FLOAT", "FLOAT"),
        ("aa2", "clinic", "02", "휴업의원", "FLOAT", "FLOAT"),
    ]


def test_no_coords_has_only_open_without_coords(exported, tmp_path):
    """좌표 없는 목록에는 영업·휴업 사업체만 있고, 좌표 없는 말소 사업체는 없다."""
    rows = query(exported, tmp_path, "no_coords.parquet", "business_id")
    assert rows == [("ab1",)]


@pytest.mark.parametrize(
    ("folder", "expected"),
    [
        (
            "info_history",
            {"aa": ["aa1", "aa1", "aa2"], "ab": ["ab1"], "bb": ["bb1", "bb2"]},
        ),
        (
            "state_history",
            {
                "aa": ["aa1", "aa2", "aa2"],
                "ab": ["ab1"],
                "bb": ["bb1", "bb1", "bb2", "bb2"],
            },
        ),
    ],
)
def test_histories_split_by_id_prefix(exported, tmp_path, folder, expected):
    """이력은 사업체 ID 앞 2글자마다 파일 하나로 나뉘고 빠지거나 늘어난 행이 없다."""
    paths = {p: f"{folder}/id_prefix={p}/data_0.parquet" for p in expected}
    assert keys(exported, f"{folder}/") == set(paths.values())
    for prefix, ids in expected.items():
        rows = query(exported, tmp_path, paths[prefix], "business_id")
        assert [r[0] for r in rows] == ids


def test_state_history_has_survival_days(exported, tmp_path):
    """상태 변경 이력의 생존기간은 현재 정보 마트의 값과 같다."""
    rows = query(
        exported,
        tmp_path,
        "state_history/id_prefix=bb/data_0.parquet",
        "distinct business_id, survival_days",
    )
    assert rows == [("bb1", 40), ("bb2", 50)]


def test_closed_split_by_industry_and_gu(exported, tmp_path):
    """폐업·말소 목록은 업종과 자치구마다 파일 하나로 나뉘고 영업·휴업은 없다."""
    clinic = "closed/industry=clinic/local_government_code=3000000/data_0.parquet"
    pharmacy = "closed/industry=pharmacy/local_government_code=3010000/data_0.parquet"
    assert keys(exported, "closed/") == {clinic, pharmacy}
    assert query(exported, tmp_path, clinic, "business_id") == [("bb1",)]
    assert query(exported, tmp_path, pharmacy, "business_id") == [("bb2",)]


# 공용 마트를 바꾸므로 파일의 마지막에 둔다
def test_rerun_removes_stale_files(exported, workdir):
    """다시 내보내면 폐업·말소 사업체가 없어진 업종·자치구의 이전 파일이 없어진다."""
    with duckdb.connect(str(workdir / "seoul_shops.duckdb")) as con:
        con.execute(
            "update mart_business_current_info "
            "set business_state_code = '01', business_state_name = '영업' "
            "where business_id = 'bb2'"
        )
    run_export(workdir)
    assert keys(exported, "closed/") == {
        "closed/industry=clinic/local_government_code=3000000/data_0.parquet"
    }
