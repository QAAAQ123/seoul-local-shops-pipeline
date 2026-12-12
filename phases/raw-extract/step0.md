# Step 0: storage-config

## 읽어야 할 파일

먼저 아래 파일들을 읽고 프로젝트의 아키텍처와 설계 의도를 파악하라:

- `/docs/requirements/ARCHITECTURE.md`
- `/docs/requirements/ADR.md`
- `/docs/requirements/TRD.md` (특히 5.1 수집, 5.2 raw 저장 구조)
- `/docs/profiling/1_csv_profile.md` (1장 업종-CSV URL), `/docs/profiling/2_api_profile.md` (4장 업종-API URL)
- `/docker-compose.dev.yml` (로컬 MinIO), `/pyproject.toml`, `/.env.example`

`src/seoul_shops/`, `tests/{unit,integration,e2e}/`는 비어 있다.

## 작업

raw 저장소(로컬 MinIO)에 접근하는 공통 기반을 만든다. 이후 step이 이 모듈을 사용한다.

1. 의존성: `uv add boto3`. 이 외 라이브러리는 추가하지 마라.
2. 패키지 등록: `src/seoul_shops`를 pytest·`uv run`에서 import 가능하게 `pyproject.toml`에 등록한다 (src 레이아웃, 최소 설정).
3. `src/seoul_shops/industries.py`: 업종 매핑.
   ```python
   @dataclass(frozen=True)
   class Industry:
       key: str            # 영어 키 (예: "pharmacy")
       csv_inf_id: str | None   # 서울 열린데이터광장 infId (예: "OA-16484"), CSV 없으면 None
       api_path: str       # 공공데이터포털 API 경로 (예: "pharmacies")

   INDUSTRIES: dict[str, Industry]   # key → Industry, 20개
   ```
   매핑은 TRD 5.2의 업종 영어 키와 두 프로파일 문서의 URL을 대조해 만든다. 동물미용업(`pet_grooming`)은 `csv_inf_id=None`. `일반음식점(신)`, `휴게음식점(신)`은 넣지 않는다.
   CSV URL: `https://datafile.seoul.go.kr/bigfile/iot/sheet/csv/download.do?infId={csv_inf_id}`, API URL: `https://apis.data.go.kr/1741000/{api_path}/info`.
4. `src/seoul_shops/storage.py`:
   ```python
   BUCKET = "seoul-shops-raw"

   def get_client() -> BaseClient: ...   # boto3 S3 클라이언트
   def raw_key(source: str, industry: str, run_date: date, name: str) -> str: ...
       # "businesses/{source}/industry={industry}/date=YYYY-MM-DD/{name}"
   def put_raw(client, key: str, body: bytes | IO[bytes]) -> None: ...
   def put_manifest(client, source: str, industry: str, run_date: date, manifest: dict) -> None: ...
       # 키 폴더 안 _manifest.json (JSON, UTF-8)
   ```
   - 접속 설정은 환경변수로 받는다: `S3_ENDPOINT_URL`(기본 `http://localhost:9000`), `S3_ACCESS_KEY`·`S3_SECRET_KEY`(기본 `minioadmin`). 리전은 고정값으로 둔다.
   - 모듈은 버킷을 만들지 않는다. 버킷은 통합 테스트 fixture에서만 만든다.
5. 테스트 (먼저 작성):
   - `tests/unit/test_industries.py`: 업종 20개, CSV 없는 업종은 `pet_grooming` 하나, 신 업종 없음, 키·infId 중복 없음.
   - `tests/unit/test_storage.py`: `raw_key` 형식, 환경변수 기본값/오버라이드.
   - `tests/integration/test_storage.py`: 실제 MinIO(`localhost:9000`)에 `put_raw`·`put_manifest` 후 읽어 일치 확인. MinIO에 연결되지 않으면 skip. 테스트 전용 버킷(예: `seoul-shops-raw-test`)을 fixture에서 만들고 끝나면 비우고 지운다. `BUCKET`을 바꿔 쓸 수 있도록 `put_raw`·`put_manifest`는 bucket 인자(기본 `BUCKET`)를 받게 하라.

## Acceptance Criteria

```bash
uv sync
uv run ruff check
uv run ruff format --check
uv run pytest
```

## 검증 절차

1. 위 AC 커맨드를 실행한다.
2. 체크리스트: ARCHITECTURE.md 디렉토리 구조(`src/seoul_shops`, `tests`)를 따르는가? CLAUDE.md의 TDD·Google Docstring 규칙을 지켰는가? 불필요한 추상화가 없는가?
3. 결과에 따라 `phases/raw-extract/index.json`의 step 0을 업데이트한다:
   - 성공 → `"status": "completed"`, `"summary": "산출물 한 줄 요약"` (함수 시그니처 포함)
   - 수정 3회 시도 후에도 실패 → `"status": "error"`, `"error_message"`
   - 사용자 개입 필요 → `"status": "blocked"`, `"blocked_reason"` 후 즉시 중단

## 금지사항

- `.env` 파일을 읽거나 수정하지 마라. 이유: 비밀값 보호(훅이 차단한다).
- AWS S3 전용 설정(IAM, 리전 탐색 등)을 넣지 마라. 이유: 지금은 로컬 MinIO만 쓴다.
- 업종 매핑을 문서에 없는 값으로 채우지 마라. 이유: URL 오류는 이후 수집 전체를 깨뜨린다.
- 기존 테스트를 깨뜨리지 마라.
