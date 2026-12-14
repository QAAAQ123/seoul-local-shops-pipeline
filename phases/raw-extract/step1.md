# Step 1: csv-extract

## 읽어야 할 파일

먼저 아래 파일들을 읽고 프로젝트의 아키텍처와 설계 의도를 파악하라:

- `/docs/requirements/TRD.md` (2장 비기능, 5.1·5.2)
- `/docs/requirements/ADR.md`
- `/src/seoul_shops/industries.py`, `/src/seoul_shops/storage.py` (step 0 산출물), 그리고 `/tests/` 하위 기존 테스트

이전 step 코드를 꼼꼼히 읽고 설계 의도를 이해한 뒤 작업하라.

## 작업

`src/seoul_shops/extract_csv.py`:

```python
def extract_csv(client, industry: str, run_date: date, bucket: str = BUCKET) -> str:
    """서울 열린데이터광장 CSV를 받아 raw에 저장하고 data.csv 키를 반환한다."""
```

규칙:
- URL은 `Industry.csv_inf_id`로 만든다. `csv_inf_id`가 None인 업종(동물미용업)은 `ValueError`.
- 저장: `businesses/csv/industry={key}/date={run_date}/data.csv`. **응답 바이트를 변환 없이 그대로** 저장한다 (원본 인코딩 cp949 유지, 디코딩·재인코딩 금지).
- 파일이 크다(일반음식점 수백 MB 가능). 응답을 스트리밍해 임시 파일 또는 스트림으로 업로드하고, 전체를 메모리에 올리지 마라.
- 다운로드가 끝까지 성공한 뒤에만 `data.csv`를 쓴다 (중간 실패 시 불완전한 파일이 남지 않게). 그 다음 `_manifest.json`을 쓴다: `downloaded_at`(UTC ISO), `source_url`, `bytes`.
- 같은 날 같은 업종 재실행은 같은 키를 덮어쓴다 (멱등).
- HTTP 오류는 `raise_for_status()`로 예외를 올린다. 타임아웃을 지정한다.

테스트 (먼저 작성, `tests/unit/test_extract_csv.py`): `requests.get`을 `unittest.mock`으로 대체하고 fake client(또는 `put_raw` patch)를 사용.
- 바이트가 변환 없이 저장됨 (cp949 바이트 샘플 사용)
- 동물미용업은 ValueError
- HTTP 오류 시 `data.csv`·manifest가 쓰이지 않음
- 재실행 시 같은 키

## Acceptance Criteria

```bash
uv run ruff check
uv run ruff format --check
uv run pytest
```

## 검증 절차

1. 위 AC 커맨드를 실행한다.
2. 체크리스트: TRD 5.2 키 구조와 일치하는가? CLAUDE.md의 TDD·Google Docstring 규칙을 지켰는가? 가장 단순한 코드인가?
3. 결과에 따라 `phases/raw-extract/index.json`의 step 1을 업데이트한다:
   - 성공 → `"status": "completed"`, `"summary": "산출물 한 줄 요약"`
   - 수정 3회 시도 후에도 실패 → `"status": "error"`, `"error_message"`
   - 사용자 개입 필요 → `"status": "blocked"`, `"blocked_reason"` 후 즉시 중단

## 금지사항

- 테스트에서 실제 서울 열린데이터광장을 호출하지 마라. 이유: 대용량이며 외부 의존으로 테스트가 불안정해진다.
- CSV를 pandas 등으로 읽거나 변환하지 마라. 이유: raw는 원본 보존이 원칙(PRD FR-1)이다.
- 기존 테스트를 깨뜨리지 마라.
