# Step 1: sgis-client

## 읽어야 할 파일

먼저 아래 파일들을 읽고 프로젝트의 아키텍처와 설계 의도를 파악하라:

- `/docs/requirements/ARCHITECTURE.md`
- `/docs/requirements/ADR.md` (AD-16: SGIS 지오코딩 WGS84)
- `/src/seoul_shops/geocoding/sgis_client.py` (뼈대. 이 step에서 완성한다)
- `/src/seoul_shops/extract/extract_api.py` (기존 HTTP 호출·에러 처리 스타일)
- `/tests/unit/extract/test_extract_api.py` (기존 `requests` mock 테스트 방식)
- `/tests/unit/geocoding/test_sgis_client.py` (비어 있다. 이 step에서 작성한다)
- `/.env.example` (키 이름: `SGIS_SERVICE_ID`, `SGIS_SERVICE_SECRET`)

## 작업

SGIS 토큰 발급과 주소 1건 지오코딩을 담당하는 `SGISClient`를 완성한다. DuckDB는 다루지 않는다(step 2 범위).

### API 사실 (실제 호출로 확인함)

- 인증: `GET https://sgisapi.mods.go.kr/OpenAPI3/auth/authentication.json`, params `consumer_key`, `consumer_secret`
  - 응답: `{"errCd": 0, "errMsg": "Success", "result": {"accessToken": "...", "accessTimeout": "1797779512582"}}`
  - `accessTimeout`은 **토큰 만료 예정 시각(발급 시점 + 4시간)의 Unix epoch 밀리초 문자열**이다. 공식 문서에는 "초"라고 적혀 있지만 실제 값은 밀리초다.
- 지오코딩: `GET https://sgisapi.mods.go.kr/OpenAPI3/addr/geocodewgs84.json`, params `accessToken`, `address`
  - 성공: `{"errCd": 0, "errMsg": "Success", "result": {"resultdata": [{"x": "126.97...", "y": "37.56...", ...}], ...}}`. 좌표는 `result.resultdata[0]`의 `x`(경도), `y`(위도) 문자열.
  - 실패 예: 잘못된 토큰 `errCd: -401`, 찾을 수 없는 주소 `errCd: -200`.

### 인터페이스

```python
class SGISClient:
    def __init__(self, consumer_key: str, consumer_secret: str) -> None: ...

    @property
    def request_count(self) -> int: ...
        # 이 인스턴스가 보낸 지오코딩 요청 수. 토큰 발급 요청은 세지 않는다.

    def _is_token_valid(self) -> bool: ...
        # 토큰이 있고, 현재 시각이 만료 예정 시각(accessTimeout) 전이면 True. 확인만 하고 재발급하지 않는다.

    def _issue_token(self) -> None: ...
        # 토큰을 발급받아 토큰과 만료 예정 시각을 저장한다. 재발급만 한다(확인 로직 없음).
        # 실패(errCd != 0, 타임아웃, HTTP 에러 등)하면 5회 더 요청하고, 그래도 실패하면 예외를 낸다.

    def geocode(self, address: str) -> tuple[float | None, float | None, str]: ...
        # 요청 전에 _is_token_valid()로 확인하고, False면 _issue_token()을 호출한다.
        # 주소 1건을 요청해 (x, y, response_code)를 돌려준다.
```

핵심 규칙:

- `response_code`는 문자열이다.
  - 응답을 받았으면 `errCd`를 문자열로(성공 `"0"`, 예: `"-200"`, `"-401"`). 성공이면 x, y는 float, 실패면 None.
  - 응답 코드가 없는 실패 중 구분할 수 있는 것: 요청 타임아웃 → `"timeout"`, HTTP 5xx → `"server error"`.
  - 그 외 모든 실패(연결 에러, JSON 파싱 실패, 응답 형식 이상 등) → `"unexpected error"`.
- `geocode`는 실패해도 재요청하지 않고 예외를 내지 않는다. 실패 결과를 돌려주고 끝난다. (`_issue_token`의 재시도 후 예외는 그대로 전파된다.)
- 요청 timeout은 10초. 뼈대의 `self.timeout = 0`은 쓰지 마라(`requests`는 0 이하 timeout을 허용하지 않는다).
- 지오코딩 요청을 실제로 보낼 때마다 `request_count`가 1 늘어난다(실패 응답 포함).
- 모듈·클래스·함수에 Google Docstring을 쓴다. 뼈대의 `get_access_token`, `convert_to_coor`, `_fetch_data`는 위 인터페이스로 대체한다.

### 테스트 (먼저 작성)

`tests/unit/geocoding/test_sgis_client.py`. `requests.get`을 monkeypatch/mock으로 바꿔 실제 네트워크를 쓰지 않는다. 시각은 고정할 수 있게 작성한다.
- 토큰 발급: 토큰과 만료 시각(밀리초 → 비교 가능한 값) 저장
- `_is_token_valid`: 토큰 없음 / 만료 전 / 만료 후
- `geocode`가 토큰이 없거나 만료면 발급하고, 유효하면 발급하지 않음
- 토큰 발급 실패 시 총 6회 요청 후 예외, 중간에 성공하면 정상 진행
- 성공 응답 → (float x, float y, "0")
- `errCd` 실패(-200) → (None, None, "-200"), 재요청 없음
- 타임아웃 → "timeout", HTTP 5xx → "server error", 연결 에러·잘못된 JSON → "unexpected error"
- `request_count`: 지오코딩 요청만 셈(토큰 발급 미포함, 실패 응답 포함)

## Acceptance Criteria

```bash
uv sync
uv run ruff check
uv run ruff format --check
uv run pytest tests/unit/geocoding/test_sgis_client.py
uv run pytest -m unit
```

## 검증 절차

1. 위 AC 커맨드를 실행한다.
2. 아키텍처 체크리스트를 확인한다:
   - ARCHITECTURE.md 디렉토리 구조(`src/seoul_shops/geocoding/`)를 따르는가?
   - ADR 기술 스택을 벗어나지 않았는가(새 라이브러리 없음)?
   - CLAUDE.md CRITICAL 규칙(TDD, 가장 단순한 코드, Google Docstring)을 위반하지 않았는가?
3. 결과에 따라 `phases/13-geocoding/index.json`의 step 1을 업데이트한다:
   - 성공 → `"status": "completed"`, `"summary": "산출물 한 줄 요약"` (공개 시그니처와 response_code 값 목록 포함)
   - 수정 3회 시도 후에도 실패 → `"status": "error"`, `"error_message": "구체적 에러 내용"`
   - 사용자 개입 필요 → `"status": "blocked"`, `"blocked_reason": "구체적 사유"` 후 즉시 중단

## 금지사항

- 테스트에서 실제 SGIS API를 호출하지 마라. 이유: 키가 필요하고 결과가 외부 상태에 따라 바뀐다.
- `.env` 파일을 읽거나 수정하지 마라. 이유: 비밀값 보호(훅이 차단한다). 키는 생성자 인자로 받는다.
- 키·토큰 값을 로그·예외 메시지에 넣지 마라. 이유: 비밀값 노출.
- `geocode`에 재요청(retry)을 넣지 마라. 이유: 실패는 재요청 없이 응답 코드를 기록하고 넘어가기로 정했다.
- 일간 호출 한도 검사·중단 로직을 넣지 마라. 이유: SGIS 지오코딩은 무제한 요청 가능으로 정했다.
- `-401` 응답으로 토큰을 재발급하는 로직을 넣지 마라. 이유: 만료는 `accessTimeout`(만료 예정 시각)으로 판단하기로 정했다.
- DuckDB·runner 코드를 작성하지 마라. 이유: step 2 범위.
- `requests` 외 HTTP 라이브러리나 `responses` 같은 테스트 라이브러리를 추가하지 마라. 이유: 의존성 최소화.
- 기존 테스트를 깨뜨리지 마라
