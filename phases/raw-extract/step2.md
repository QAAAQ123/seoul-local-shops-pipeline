# Step 2: api-extract

## 읽어야 할 파일

먼저 아래 파일들을 읽고 프로젝트의 아키텍처와 설계 의도를 파악하라:

- `/docs/requirements/TRD.md` (2장, 5.1·5.2)
- `/docs/profiling/2_api_profile.md` (1장 `/info` 변동분 조회, 3장 호출 한도)
- `/notebooks/5_api_info_daily_changes.ipynb` (요청 파라미터·응답 파싱 예: `serviceKey`, `pageNo`, `numOfRows`, `returnType`, `cond[...]`, `response.body.totalCount`)
- `/.env.example` (환경변수 이름만. `.env` 파일은 읽지 마라)
- `/src/seoul_shops/industries.py`, `/src/seoul_shops/storage.py`, `/src/seoul_shops/extract_csv.py`와 기존 테스트

이전 step 코드를 꼼꼼히 읽고 설계 의도를 이해한 뒤 작업하라.

## 작업

`src/seoul_shops/extract_api.py`:

```python
def extract_api(
    client,
    industry: str,
    run_date: date,
    since: datetime | None = None,
    until: datetime | None = None,
    bucket: str = BUCKET,
) -> str:
    """공공데이터포털 /info를 페이지 단위로 받아 items를 합쳐 data.json으로 저장하고 키를 반환한다."""
```

규칙:
- 엔드포인트: `https://apis.data.go.kr/1741000/{api_path}/info`. 인증키는 환경변수 `DATA_GO_KR_API_KEY`, 없으면 명확한 예외.
- 조건: 항상 `cond[OPN_ATMY_GRP_CD::EQ]=6110000_ALL`(서울 전체). `since`가 있으면 `cond[DAT_UPDT_PNT::GTE]`, `until`이 있으면 `cond[DAT_UPDT_PNT::LT]`를 `YYYYMMDDHHMMSS`로 추가한다. 둘 다 None이면 서울 전체 조회(동물미용업 초기 적재용).
- 한 번에 `numOfRows=100`, `returnType=json`, `totalCount`만큼 `pageNo`를 늘려 모두 받는다.
- 저장: `businesses/api/industry={key}/date={run_date}/data.json`. 페이지별 `items`를 **하나의 JSON 배열로 합친 것만** 저장한다 (`response` 래퍼는 저장하지 않음). 변경 0건이면 `[]`. 한글은 `ensure_ascii=False`, UTF-8.
- 응답 `items`의 실제 형태(리스트인지 `{"item": [...]}`인지 등)는 API 명세(https://www.data.go.kr/data/15154916/openapi.do)와 노트북 코드로 확인하고 처리한다. 모를 경우 추측하지 말고, 실제 호출이 필요하면 환경변수 `DATA_GO_KR_API_KEY`로 한 번만 호출해 확인한다. 키가 없어 확인할 수 없으면 blocked 처리한다.
- 모든 페이지를 받은 뒤에만 `data.json`을 쓴다 (중간 실패 시 일부만 남지 않게). 그 다음 `_manifest.json`: `downloaded_at`(UTC ISO), `source_url`(**인증키 제외**), `conditions`(since/until 포함), `total_count`, `pages`.
- 같은 날 같은 업종 재실행은 같은 키를 덮어쓴다.
- HTTP 오류·API 오류 응답은 예외. 타임아웃 지정.
- 호출 한도(업종당 하루 500회)를 넘지 않도록 불필요한 재호출을 하지 않는다 (페이지당 정확히 1회).

테스트 (먼저 작성, `tests/unit/test_extract_api.py`): `requests.get`을 `unittest.mock`으로 대체.
- 여러 페이지가 하나의 배열로 합쳐짐 (예: totalCount 250 → 3회 호출)
- 0건이면 `[]` 저장
- since/until이 `cond[...]` 파라미터로 변환됨, 둘 다 None이면 날짜 조건 없음
- manifest와 저장 내용 어디에도 인증키가 없음
- 중간 페이지 실패 시 `data.json`이 쓰이지 않음
- 인증키 환경변수 없을 때 예외

## Acceptance Criteria

```bash
uv run ruff check
uv run ruff format --check
uv run pytest
```

## 검증 절차

1. 위 AC 커맨드를 실행한다.
2. 체크리스트: TRD 5.2·5.1과 일치하는가? CLAUDE.md의 TDD·Google Docstring 규칙을 지켰는가? 가장 단순한 코드인가?
3. 결과에 따라 `phases/raw-extract/index.json`의 step 2를 업데이트한다:
   - 성공 → `"status": "completed"`, `"summary": "산출물 한 줄 요약"`
   - 수정 3회 시도 후에도 실패 → `"status": "error"`, `"error_message"`
   - 사용자 개입 필요(API 키 등) → `"status": "blocked"`, `"blocked_reason"` 후 즉시 중단

## 금지사항

- `/history` 엔드포인트를 구현하지 마라. 이유: 이번 범위는 `/info`뿐이다.
- 테스트에서 실제 API를 호출하지 마라. 이유: 일일 호출 한도(500회)를 소모한다.
- 인증키를 로그·manifest·예외 메시지·URL 저장값에 넣지 마라. 이유: 비밀값 유출.
- `.env` 파일을 읽거나 수정하지 마라. 이유: 비밀값 보호(훅이 차단한다).
- 기존 테스트를 깨뜨리지 마라.
