# seoul-local-shops-pipeline
서울의 소상공인·생활밀접업종을 대상으로 지역별 사업체 변화와 상권의 성장·쇠퇴를 추적하는 데이터 파이프라인

# 1. 프로젝트 목적
서울시 상권 관련 공공데이터를 지속적으로 수집하고 통합하는 데이터 파이프라인을 구축하여 상권과 개별 사업체의 변화 과정을 추적할 수 있는 데이터 흐름을 만드는 목적의 프로젝트입니다.

# 2. 프로젝트 목표
- 다중 데이터 원천 통합: 여러 공공기관에서 제공하는 서로 다른 형식과 스키마의 데이터를 수집하고 통합
- 지속적인 데이터 갱신: 데이터 원천별 갱신 주기와 제공 방식을 고려한 증분 수집 파이프라인 구축
- 사업체 이력 관리: 사업체의 신규 등록, 정보 변경, 영업 상태 및 폐업 이력을 추적할 수 있는 데이터 구조 설계
- 공간 데이터 통합: 사업체의 위치 정보를 기반으로 행정구역 및 상권별 데이터 연결
- 분석 데이터 구축: 사업체 및 상권 데이터를 통합하여 지역별·업종별 시계열 분석이 가능한 데이터 마트 구축

# 3. 아키텍처
```
서울 인허가 CSV·API ─→ Airflow 수집 ─→ S3 raw ─→ DuckDB·dbt (staging → cleansed → mart) ─→ S3 Parquet ─→ 정적 사이트 (GitHub Pages)
                                                        ↕
                                              SGIS 지오코딩 (Python)
```
- 매일 바뀐 행만 수집하고, 배치가 끝나면 EC2를 끈다.
- 지오코딩은 staging에서 좌표 없는 주소만 Python이 요청하고, 결과 테이블을 dbt가 source로 읽는다.
- 구현: 수집·raw 적재, 지오코딩, dbt(staging·cleansed·mart), DM 내보내기, 로컬 Airflow, 정적 사이트(로컬 실행). GitHub Pages 배포와 AWS는 설계 단계다.
- 상세: [ARCHITECTURE](docs/requirements/ARCHITECTURE.md), [ADR](docs/requirements/ADR.md)

# 4. 데이터 모델
- Kimball 스타 스키마. 상태 변경은 팩트로, 사업체 정보 이력은 SCD Type 2로 분리한다.

| 계층 | 테이블 |
| --- | --- |
| staging | 원천별 base 3개, `stg_businesses`, `stg_geocoding_requests` |
| cleansed | `fact_state_change`, `dim_business_key`, `dim_business_info`, `dim_state` |
| mart | `mart_business_current_info`, `mart_business_state_change_history`, `mart_business_info_change_history` |

- 상세: [DATA_MODEL](docs/requirements/DATA_MODEL.md)

# 5. 기술 스택
- Python 3.11 (uv), Airflow, dbt, DuckDB, Docker
- AWS S3·EC2
- 정적 사이트: Vite, MapLibre, DuckDB-WASM, GitHub Pages
- 모니터링·알림: CloudWatch, EventBridge, SNS

# 6. 실행 방법
```bash
uv sync
```
`.env`에 `DATA_GO_KR_API_KEY`, `SGIS_SERVICE_ID`, `SGIS_SERVICE_SECRET`를 설정한다.

```bash
docker compose -f docker-compose.dev.yaml up -d   # 로컬 S3 (MinIO)
uv run pytest -m unit                             # integration은 MinIO 필요
cd dbt && uv run dbt build
```

정적 사이트 로컬 개발 (Node.js 필요). 로컬에서는 S3 대신 MinIO의 화면용 Parquet을 복사해 쓴다. 배포는 GitHub Actions가 S3의 Parquet으로 빌드한다 (예정).
```bash
cd site && npm install
npm run extension                                 # DuckDB-WASM의 Parquet 확장
AWS_ENDPOINT_URL=http://localhost:9000 AWS_ACCESS_KEY_ID=minioadmin AWS_SECRET_ACCESS_KEY=minioadmin AWS_DEFAULT_REGION=us-east-1 npm run data
npm run dev
npm test                                          # 단위 테스트
npx playwright install chromium firefox && npm run test:e2e
```
