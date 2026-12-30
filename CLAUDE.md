# seoul-local-shops-pipeline

## 프로젝트
서울 인허가 공공데이터로 사업체와 지역(행정동)의 생명주기를 추적하는 데이터 파이프라인.
- 도메인 정의: `docs/domain/` (상태·지표·데이터 원천)
- 요구사항: `docs/requirements/` (PRD·TRD·ARCHITECTURE·ADR)
- 데이터 조사: `docs/profiling/`, 근거 노트북 `notebooks/`
- API 키: `.env` (형식: `.env.example`)
- 진행 순서·남은 결정: `todo.md` (git 제외)

## 개발 프로세스
- CRITICAL: 새 기능 구현 시 반드시 테스트를 먼저 작성하고, 테스트가 통과하는 구현을 작성할 것 (TDD)
- CRITICAL: 동일한 기능을 구현한다면 가장 적고 단순한 코드로 작성할 것
- CRITICAL: 새 기능을 구현하거나 기능 수정 시 문서를 먼저 확인한 후 작성할 것(SDD)
- 모든 함수에는 Google Docstring으로 함수 주석을 작성할 것
- `src/seoul_shops/`의 모듈은 기능별 하위 패키지로 분리할 것
- 검사: `uv run pytest`, `uv run ruff check`, `uv run ruff format`. 커밋 시 pre-commit이 ruff 린트·포맷을 실행한다.
- 테스트는 `tests/unit·integration·e2e/` 디렉터리로 마커가 붙는다. `uv run pytest -m unit`으로 골라 실행. integration은 MinIO(`docker-compose.dev.yaml`)가 필요하다.

## 기술 스택
- Python 3.11 (uv), Airflow, dbt, DuckDB, docker, AWS (S3·EC2), Vite, MapLibre, DuckDB-WASM, GitHub Pages
- 변환: ELT. raw를 DuckDB로 읽어 dbt에서 변환한다(좌표계 변환은 `ST_Transform`). 지오코딩(SGIS)만 dbt staging 뒤 Python에서 하고, 결과 테이블을 dbt가 source로 읽는다.

## 규칙
- 데이터 모델링·스키마·아키텍처 핵심 결정은 사용자가 직접 설계한다. 요청 없이 답이나 추천을 먼저 쓰지 않는다.
- 승인한 것만 수정한다. 선택이 필요하면 추천안과 함께 한 번만 묻는다.
- 문서는 한국어로, 목적에 맞는 내용만 쓴다. 지나치게 세부적인 내용은 쓰지 않는다.

## 커밋 규칙
- `타입(범위): 한국어 제목` (타입: docs, feat, fix, test, chore 등), 상세는 본문에 목록으로.
- 커밋할 파일이 많으면 작업 단위로 쪼개서 커밋한다.
- 같은 목적의 변경은 코드·테스트·문서를 나누지 않고 한 커밋으로 묶는다.
- 작업량이 많은 작업을 시작하기 전에는 반드시 커밋하고 작업을 시작한다.

## 브랜치·PR 규칙
- CRITICAL: 요청하지 않은 브랜치를 만들거나 PR을 열고 닫지 않는다. GitHub PR은 삭제할 수 없다.
- 커밋·push 전에 현재 브랜치를 확인하고, 요청은 현재 브랜치 기준으로 한다.
- 하위 이슈 PR의 대상은 상위 기능 브랜치(예: `feat/14-dbt-staging`)다. main이 아니다.
- 이미 병합됨, 브랜치 없음, 다른 브랜치에 체크아웃 등 예상과 다르면 멈추고 묻는다.

