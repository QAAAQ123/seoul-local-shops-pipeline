# Step 2: geocoding-runner

## 읽어야 할 파일

먼저 아래 파일들을 읽고 프로젝트의 아키텍처와 설계 의도를 파악하라:

- `/docs/requirements/ARCHITECTURE.md`
- `/docs/requirements/ADR.md` (AD-2 raw 보존, AD-3 ELT)
- `/src/seoul_shops/geocoding/sgis_client.py` (step 1 산출물. `SGISClient.geocode(address) -> (x, y, response_code)`)
- `/dbt/models/staging/stg_geocoding_requests.sql` (step 0 산출물. 요청 테이블, 열 `normalized_lot_number_address`, `normalized_road_name_address`)
- `/dbt/models/staging/_geocoding__sources.yml` (결과 테이블 `geocoding_results`를 dbt source로 등록, 스키마 `main`)
- `/src/seoul_shops/extract/runner.py` (기존 runner 스타일)
- `/src/seoul_shops/geocoding/runner.py`, `/tests/unit/geocoding/test_geocoding_runner.py` (비어 있다. 이 step에서 작성한다)

## 작업

요청 테이블에서 아직 처리하지 않은 주소를 읽어 `SGISClient`로 지오코딩하고, 결과를 DuckDB 결과 테이블 `geocoding_results`에 누적 저장한다.

### 결과 테이블 `geocoding_results` (main 스키마, 이 열 이름·순서 그대로)

| 열 | 타입 | 의미 |
|---|---|---|
| `normalized_lot_number_address` | VARCHAR | 정규화 지번주소 (요청 테이블 값 그대로) |
| `normalized_road_name_address` | VARCHAR | 정규화 도로명주소 (요청 테이블 값 그대로) |
| `epsg_4326_x` | DOUBLE | 경도, 실패면 NULL |
| `epsg_4326_y` | DOUBLE | 위도, 실패면 NULL |
| `response_code` | VARCHAR | `geocode`가 돌려준 응답 코드(`"0"`, `"-200"`, `"timeout"`, `"server error"`, `"unexpected error"` 등) |
| `responded_at` | TIMESTAMP | 마지막 응답을 받은 시각 |

키는 두 주소 열의 복합키. 한 주소 쌍당 한 행.

### 인터페이스

```python
def run_geocoding(con: duckdb.DuckDBPyConnection, client: SGISClient, batch_size: int = 5000) -> int: ...
    # 처리(저장)한 주소 쌍 수를 돌려준다.
```

핵심 규칙:

1. `geocoding_results`가 없으면 `create table if not exists`로 만든다. 있으면 그대로 둔다(절대 drop·truncate·덮어쓰기 하지 않는다).
2. 대상: `stg_geocoding_requests` 중 `geocoding_results`에 없는 주소 쌍만 읽는다. 두 주소 열 모두 `is not distinct from`으로 비교하는 anti join을 쓴다(한쪽 주소가 NULL일 수 있다). 이미 결과가 있는 주소는 성공·실패 상관없이 다시 요청하지 않는다.
3. 주소 쌍마다: 도로명주소가 있으면 먼저 `client.geocode(도로명)`. 결과 `response_code`가 `"0"`이 아니거나 도로명주소가 없으면 지번주소가 있을 때 `client.geocode(지번)`. 저장하는 값은 마지막으로 받은 결과(x, y, response_code)와 그 응답 시각.
4. 결과는 Python 리스트에 모으고 `batch_size`(기본 5000)건마다 저장한다. 저장은 반드시 아래 방식(열별 리스트 + `unnest`, 쿼리 1번)으로 한다.
   ```python
   cols = [list(c) for c in zip(*results)]  # 행 목록 → 열별 리스트 6개
   con.execute(
       """
       insert into geocoding_results
       select unnest(?), unnest(?), unnest(?), unnest(?), unnest(?), unnest(?)
       """,
       cols,
   )
   ```
5. 마지막 묶음이나 예외(예: 토큰 발급 최종 실패) 직전까지 모은 결과는 `try/finally`로 남김없이 저장한다. 예외는 저장 후 그대로 전파한다.
6. 같은 입력으로 다시 실행하면 새로 요청하는 주소가 없고 결과 테이블이 바뀌지 않는다(멱등성).
7. Google Docstring을 쓴다.

### 테스트 (먼저 작성)

`tests/unit/geocoding/test_geocoding_runner.py`. `duckdb.connect()`(메모리 DB)에 `stg_geocoding_requests` 테이블을 직접 만들고, 가짜 client(주소 → 정해진 결과를 돌려주는 객체)를 넘긴다. 실제 SGIS를 호출하지 않는다.
- 결과 테이블이 없으면 생성, 있으면 기존 행 유지
- 이미 결과가 있는 주소(실패 포함)는 요청하지 않음, NULL 주소가 섞인 쌍도 anti join이 맞게 동작
- 도로명 성공 → 지번 요청 안 함 / 도로명 실패 → 지번 요청, 지번 결과 저장 / 도로명 없음 → 지번만 요청
- `batch_size`보다 많으면 여러 번 나눠 저장(예: batch_size=2, 주소 5개 → 전부 저장)
- 처리 중 client가 예외를 내면 그 전까지의 결과는 저장되고 예외가 전파됨
- 두 번 실행해도 결과 행 수가 같음, 반환값이 처리한 주소 수

## Acceptance Criteria

```bash
uv sync
uv run ruff check
uv run ruff format --check
uv run pytest tests/unit/geocoding/test_geocoding_runner.py
uv run pytest -m unit
```

## 검증 절차

1. 위 AC 커맨드를 실행한다.
2. 아키텍처 체크리스트를 확인한다:
   - ARCHITECTURE.md 디렉토리 구조(`src/seoul_shops/geocoding/`)를 따르는가?
   - ADR 기술 스택을 벗어나지 않았는가(새 라이브러리 없음)?
   - CLAUDE.md CRITICAL 규칙(TDD, 가장 단순한 코드, Google Docstring)을 위반하지 않았는가?
3. 결과에 따라 `phases/13-geocoding/index.json`의 step 2를 업데이트한다:
   - 성공 → `"status": "completed"`, `"summary": "산출물 한 줄 요약"` (시그니처, 결과 테이블 스키마 포함)
   - 수정 3회 시도 후에도 실패 → `"status": "error"`, `"error_message": "구체적 에러 내용"`
   - 사용자 개입 필요 → `"status": "blocked"`, `"blocked_reason": "구체적 사유"` 후 즉시 중단

## 금지사항

- pandas·pyarrow를 쓰거나 추가하지 마라. 이유: 실제로 느린 게 확인되기 전까지 Python 기본 타입과 unnest로 저장하기로 정했다.
- `executemany`나 여러 행 VALUES로 저장하지 마라. 이유: 저장 방식은 unnest로 정했다(1만 건 기준 executemany 1.9초, unnest 0.06초).
- `geocoding_results`를 drop·truncate·`create or replace` 하거나 기존 행을 update·delete 하지 마라. 이유: 다시 만들 수 없는 외부 API 결과라 누적만 한다.
- 실패한 주소를 재요청하지 마라. 이유: 실패는 재요청 없이 응답 코드를 기록하고 넘어가기로 정했다.
- `sgis_client.py`를 수정하지 마라. 이유: step 1 산출물이고 이 step 범위 밖이다. 문제가 있으면 `error`로 기록한다.
- dbt 파일을 수정하지 마라. 이유: 범위 밖이다.
- DuckDB 파일 경로나 `.env`를 이 모듈 안에 하드코딩하지 마라. 이유: 연결과 client는 호출자(이후 Airflow DAG)가 만들어 넘긴다.
- 기존 테스트를 깨뜨리지 마라
