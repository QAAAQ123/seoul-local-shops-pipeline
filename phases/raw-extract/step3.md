# Step 3: extract-runner

## 읽어야 할 파일

먼저 아래 파일들을 읽고 프로젝트의 아키텍처와 설계 의도를 파악하라:

- `/docs/requirements/TRD.md` (2장 멱등성·실패 복구, 5.2 재실행)
- `/docs/requirements/ARCHITECTURE.md` (DAG는 순서만, 로직은 `src/seoul_shops`)
- `/src/seoul_shops/` 전체 (industries, storage, extract_csv, extract_api)와 `/tests/` 전체

이전 step 코드를 꼼꼼히 읽고 설계 의도를 이해한 뒤 작업하라.

## 작업

`src/seoul_shops/extract.py`: 업종을 순회하는 실행 함수. Airflow 없이 호출 가능해야 한다.

```python
def run_csv(client, run_date: date, industries: list[str] | None = None, bucket: str = BUCKET) -> dict[str, Exception]:
    """CSV를 업종별로 받는다. industries가 None이면 CSV가 있는 업종 전체. 실패한 업종 → 예외 dict를 반환한다."""

def run_api(client, run_date: date, since: datetime | None, until: datetime | None,
            industries: list[str] | None = None, bucket: str = BUCKET) -> dict[str, Exception]:
    """API를 업종별로 받는다. industries가 None이면 20개 전체. 실패한 업종 → 예외 dict를 반환한다."""
```

규칙:
- 한 업종이 실패해도 나머지는 계속 진행하고, 실패 목록을 반환한다 (TRD 실패 복구: 실패한 업종만 `industries=[...]`로 다시 실행).
- `run_csv` 기본 대상은 CSV 없는 동물미용업을 제외한 19개.
- 외부 호출은 `extract_csv`·`extract_api`에 위임한다. 중복 로직을 만들지 마라.

테스트 (먼저 작성):
- `tests/unit/test_extract.py`: `extract_csv`/`extract_api`를 patch. 기본 대상 업종 수(19/20), 한 업종 실패 시 나머지 진행과 실패 dict, `industries` 지정 시 해당 업종만.
- `tests/integration/test_extract_minio.py`: 실제 로컬 MinIO(연결 안 되면 skip, 테스트 전용 버킷 사용·정리), HTTP만 mock. 검증: ① CSV·API 저장 키가 TRD 5.2와 일치 ② 같은 `run_date`로 두 번 실행해도 키 수와 내용이 같음(멱등) ③ 다른 `run_date`는 새 `date=` 경로로 쌓임 ④ 한 업종 실패 시 그 업종의 `data.*`가 없고 나머지는 존재 ⑤ API 변경 0건이면 `data.json`이 `[]`.

## Acceptance Criteria

```bash
uv sync
uv run ruff check
uv run ruff format --check
uv run pytest
```

## 검증 절차

1. 위 AC 커맨드를 실행한다. 통합 테스트가 skip되지 않았는지 `uv run pytest -rs`로 확인한다 (로컬 MinIO는 켜져 있다).
2. 체크리스트: ARCHITECTURE.md 구조를 따르는가? CLAUDE.md의 TDD·Google Docstring 규칙을 지켰는가? DAG/Airflow 코드가 섞이지 않았는가?
3. 결과에 따라 `phases/raw-extract/index.json`의 step 3을 업데이트한다:
   - 성공 → `"status": "completed"`, `"summary": "산출물 한 줄 요약"`
   - 수정 3회 시도 후에도 실패 → `"status": "error"`, `"error_message"`
   - 사용자 개입 필요 → `"status": "blocked"`, `"blocked_reason"` 후 즉시 중단

## 금지사항

- `dags/`를 만들지 마라. 이유: DAG는 별도 task다.
- 실제 외부 API·CSV를 호출하지 마라. 이유: 호출 한도·대용량.
- 운영 버킷 `seoul-shops-raw`를 테스트에서 쓰지 마라. 이유: 실제 raw를 오염·삭제할 수 있다.
- 기존 테스트를 깨뜨리지 마라.
