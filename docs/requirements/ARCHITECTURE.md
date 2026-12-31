# 아키텍처

- 대상: [PRD](./PRD.md)의 1단계 (개별 사업체)
- 결정과 근거: [ADR](./ADR.md)

## 1. 구성도
```mermaid
flowchart LR
    subgraph SRC["원천"]
        CSV["서울 열린데이터광장<br/>인허가 CSV"]
        API["공공데이터포털<br/>인허가 API"]
        GEO["SGIS<br/>지오코딩 API"]
        DONG["국토교통부<br/>법정동코드 CSV"]
    end

    EB["EventBridge Scheduler<br/>EC2 시작"]
    STOP["EventBridge Scheduler<br/>안전 종료"]
    SSM["SSM Parameter Store"]

    subgraph EC2["EC2 · 배치 실행 환경"]
        BOOT["부팅 및 서비스 시작"]
        AF["Airflow"]
        PG["PostgreSQL<br/>Airflow 메타데이터"]
        TR["Python<br/>지오코딩"]
        CH["DW<br/>DuckDB"]
        EBS["EBS<br/>영속 저장소"]
    end

    subgraph S3["S3"]
        RAW["Raw<br/>CSV·JSON 원본"]
        DM["DM · Parquet"]
    end

    CW["CloudWatch<br/>로그 및 모니터링"]
    BUILD["GitHub Actions<br/>정적 사이트 빌드·배포"]
    GP["GitHub Pages<br/>정적 조회 사이트"]
    USER["사용자"]

    EB --> BOOT
    BOOT --> AF
    STOP --> EC2

    SSM -.-> AF
    CSV --> AF
    API --> AF

    AF <--> PG
    AF --> RAW
    DONG -->|수동 업로드| RAW
    RAW --> CH
    GEO --> TR
    CH <--> TR
    CH <--> EBS
    CH --> DM
    DM --> BUILD
    AF -.->|실행 요청| BUILD
    BUILD --> GP

    AF -.-> CW
    CH -.-> CW
    USER --> GP
```
- Airflow가 수집부터 DM 내보내기까지 실행하고 GitHub Actions에 사이트 배포를 요청한 뒤, 마지막 작업에서 EC2를 끈다.
- DuckDB가 raw를 읽고 dbt가 변환한다(좌표계 변환 포함). Python은 dbt staging에서 좌표 없는 주소를 읽어 지오코딩하고, 결과를 DuckDB에 저장한다 (AD-3).
- GitHub Actions가 S3의 DM을 읽어 사이트를 빌드하고 GitHub Pages에 배포한다. S3는 공개하지 않고 Actions에 읽기 권한만 준다(OIDC).

## 2. 디렉토리 구조
```
src/seoul_shops/      # 수집·적재 로직 (Python 패키지)
  common/             # 업종 매핑, 객체 저장소 접근, 공공데이터포털 응답 코드
  extract/            # CSV·API 수집, 업종별 실행
  geocoding/          # SGIS 지오코딩, 결과 테이블 저장
dags/                 # Airflow DAG
dbt/                  # dbt 프로젝트 (models, tests, macros)
site/                 # 정적 조회 사이트 (Vite)
  src/                # 화면, 데이터 조회
  tests/              # Vitest(단위), Playwright(e2e)
  public/data/        # S3에서 복사한 화면용 Parquet (git 제외)
infra/                # 인프라 코드 (AD-15 결정 후)
tests/                # pytest (src·dags 대상)
notebooks/            # 조사 근거
docs/                 # 문서
scripts/              # 실행 스크립트
phases/               # harness step 기록
```
- DAG는 실행 순서만 정의하고 로직은 `src/seoul_shops`를 호출한다. Airflow 없이 테스트하기 위해서다.
- `src/seoul_shops`는 `pyproject.toml`에 패키지로 등록한다.
- `infra/`는 아직 만들지 않았다. `infra/`는 도구가 정해진 뒤 만든다.
