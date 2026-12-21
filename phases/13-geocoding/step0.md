# Step 0: geocoding-requests

## 읽어야 할 파일

먼저 아래 파일들을 읽고 프로젝트의 아키텍처와 설계 의도를 파악하라:

- `/docs/requirements/ARCHITECTURE.md`
- `/docs/requirements/ADR.md` (AD-3: ELT, Python 지오코딩은 dbt staging 결과를 읽는다)
- `/dbt/models/staging/stg_businesses.sql` (입력 모델. 열 `normalized_lot_number_address`, `normalized_road_name_address`, `epsg_4326_x`, `epsg_4326_y`)
- `/dbt/models/staging/_stg__models.yml` (기존 dbt unit test 작성 형식)
- `/dbt/models/staging/_geocoding__sources.yml` (결과 테이블 source 등록. 이 step에서는 수정하지 않는다)
- `/dbt/models/staging/stg_geocoding_requests.sql` (비어 있다. 이 step에서 작성한다)

## 작업

지오코딩 요청 대상 주소를 고르는 dbt 모델 `stg_geocoding_requests`를 만든다. 이후 Python(step 2)이 이 모델을 DuckDB에서 직접 조회한다.

1. 테스트 먼저: `dbt/models/staging/_stg__models.yml`의 `unit_tests`에 `stg_geocoding_requests` unit test를 추가한다. 입력 `ref('stg_businesses')`에 아래 경우를 넣고 기대 결과를 적는다.
   - x, y 둘 다 NULL + 주소 있음 → 포함
   - x 또는 y가 있음 → 제외
   - x, y 둘 다 NULL + 두 주소 모두 NULL → 제외
   - 도로명주소만 있음 / 지번주소만 있음 → 포함 (없는 쪽은 NULL 그대로)
   - 같은 (지번, 도로명) 쌍이 여러 행 → 1행으로
2. `dbt/models/staging/stg_geocoding_requests.sql`:
   - 입력: `{{ ref('stg_businesses') }}`
   - 조건: `epsg_4326_x`와 `epsg_4326_y`가 둘 다 NULL이고, `normalized_lot_number_address`나 `normalized_road_name_address` 중 하나라도 NULL이 아닌 행
   - 출력 열(이 두 개만, 이 이름 그대로): `normalized_lot_number_address`, `normalized_road_name_address`
   - 키: 두 열의 복합키. 같은 쌍은 한 행만 남긴다(`distinct`).
   - 구체화: `{{ config(materialized='table') }}`. 이유: view로 두면 Python이 조회할 때 S3(raw) 접속 설정이 필요하다. 테이블이면 Python은 DuckDB 파일만 읽으면 된다.
   - 파일 맨 아래에 기존 `stg_businesses.sql`처럼 출력 열 설명 주석을 단다.
3. `_stg__models.yml`의 models에 이 모델 설명을 기존 형식대로 추가한다(있으면).

## Acceptance Criteria

```bash
uv sync
cd dbt && uv run dbt parse --profiles-dir . && cd ..
cd dbt && uv run dbt test --select test_type:unit --profiles-dir . && cd ..   # MinIO(docker-compose.dev.yaml) 필요
uv run ruff check
uv run pytest -m unit
```

unit test가 `stg_businesses` relation이 없어 실패하면 `cd dbt && uv run dbt run --select stg_businesses --profiles-dir .`로 상위 모델을 먼저 만든 뒤 다시 실행한다.

## 검증 절차

1. 위 AC 커맨드를 실행한다.
2. 아키텍처 체크리스트를 확인한다:
   - ARCHITECTURE.md 디렉토리 구조를 따르는가?
   - ADR 기술 스택(dbt, DuckDB)을 벗어나지 않았는가?
   - CLAUDE.md CRITICAL 규칙(TDD, 가장 단순한 코드)을 위반하지 않았는가?
3. 결과에 따라 `phases/13-geocoding/index.json`의 step 0을 업데이트한다:
   - 성공 → `"status": "completed"`, `"summary": "산출물 한 줄 요약"` (모델 이름, 출력 열, 구체화 방식 포함)
   - 수정 3회 시도 후에도 실패 → `"status": "error"`, `"error_message": "구체적 에러 내용"`
   - 사용자 개입 필요 (MinIO 미실행 등) → `"status": "blocked"`, `"blocked_reason": "구체적 사유"` 후 즉시 중단

## 금지사항

- 출력 열을 추가하지 마라(좌표, 응답 코드 등). 이유: 요청 테이블 스키마는 두 주소 열로 정해져 있다. 좌표·응답 코드는 Python이 만드는 결과 테이블 `geocoding_results`에 있다.
- `geocoding_results`를 dbt 모델로 만들지 마라. 이유: Python이 만들고 누적하는 테이블이라, dbt가 다시 만들면(`--full-refresh` 등) 결과가 지워진다.
- `stg_businesses.sql`과 base 모델을 수정하지 마라. 이유: 이 step의 범위 밖이다.
- incremental 구체화를 쓰지 마라. 이유: 이미 처리한 주소는 Python이 결과 테이블과 anti join으로 거른다. 요청 모델은 매번 전체를 다시 만들어도 된다.
- 기존 테스트를 깨뜨리지 마라
