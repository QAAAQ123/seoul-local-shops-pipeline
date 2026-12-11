# DW 선정: PostgreSQL vs DuckDB vs ClickHouse

- 결정 항목: [4_PRD.md](../planning/4_PRD.md) 7장
- 관련: [5_TRD.md](../planning/5_TRD.md) AD-3, AD-5, AD-8

## 1. 배경
- 기존 TRD AD-5는 DW를 ClickHouse로 계획했지만, 근거(열 지향, 추가 비용 없음)를 다른 무료 선택지와 비교하지 않았다
- 규모: 20개 업종 서울 전체 994,672행 (API `totalCount` 합계, 2026-12-11 조회, [노트북 8](../../notebooks/8_api_seoul_row_count.ipynb)), 일간 변동분 하루 수백 건 (TRD 5.1)

## 2. 후보
| 후보 | 저장 방식 | dbt 어댑터 (2026-12-11 PyPI) |
|---|---|---|
| PostgreSQL | 행 지향 | `dbt-postgres` 1.11.0, dbt Labs |
| DuckDB | 열 지향, 내장형 | `dbt-duckdb` 1.11.1, DuckDB 조직 저장소 |
| ClickHouse | 열 지향, 서버형 | `dbt-clickhouse` 1.10.4, ClickHouse Inc. |

## 3. 비교 항목
| 항목 | 근거 |
|---|---|
| 같은 변환 쿼리의 실행 시간 | - |
| 메모리 사용량 (EC2 t4g.large 8GiB 안에서 동작하는지) | AD-8 |
| 운영 부담 (서버 실행 여부, 설정) | AD-8 |
| dbt 어댑터의 필요 기능 지원 | AD-3 |
| raw 읽기 | [1_raw_storage_format.md](1_raw_storage_format.md) 결과에 따름 |

## 4. 방법
- 같은 데이터와 같은 변환 쿼리를 세 DB에서 실행해 3장 항목을 기록한다

## 5. 판단 기준
- (미정)

## 6. 결과
- (미정)

## 7. 결정
- (미정)
