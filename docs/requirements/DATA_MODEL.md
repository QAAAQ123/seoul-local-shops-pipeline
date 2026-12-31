# 데이터 모델

## 1. 방법론: Kimball 차원 모델링(스타 스키마)
- 소비자가 정적 BI 사이트라 조회·집계용 스타 스키마를 DM(Parquet)으로 바로 내보낼 수 있다 (AD-6·7)
- 1→2→3단계로 나눠 개발해도 버스 매트릭스에 프로세스만 추가하면 앞 단계를 고치지 않는다
- 공통 차원(행정동·분기·업종)으로 단계 간 결합 기준을 하나로 맞춘다
- 상태 변경·주소 이동 이력을 팩트와 SCD로 다룬다
- ELT + dbt(AD-3)의 계층 구조와 맞는다

## 2. 설계 결정

### 1. 하이브리드 킴벌 모델링
- 차원 속성인 상태를 차원이 아닌 별도 팩트(상태 변경 사건)로 관리하는 Kimball 변형 방식
- 사업체 상태(영업/휴업/폐업/말소)는 차원 속성이라, 정석은 `dim_business_info`의 SCD Type 2로만 관리한다
- 그러나 핵심 분석 목적은 기간별 개·폐업 및 휴업 전환 추이(상태 변화 이벤트) 관찰이다
- SCD Type 2만으로는 상태 전환을 집계할 때마다 윈도우 함수(LAG)나 자기 조인이 필요해 쿼리 복잡도와 연산 비용이 높다
- 따라서 가변 속성(사업장명, 주소 등)의 시점별 스냅샷은 `dim_business_info`(SCD Type 2)로, 상태 변경 사건은 `fact_state_change`로 분리한다

### 2. 3키를 UNIQUE로 선택한 이유
1. 과거 수기 대장 전산화 과정의 오류
   - 1990년대~2000년대 초반 지자체가 종이 대장의 인허가 기록을 새올행정시스템 등으로 전산화할 때, 수기 입력이나 시스템 이관(Migration) 과정에서 서로 다른 업소에 같은 관리번호가 잘못 부여된 데이터가 그대로 남아 있다. 이 경우 인허가일자는 서로 다르다.
2. 행정구역 통폐합 및 코드 변경 이력
   - 시·군 통합(예: 마산·창원·진해 통합)이나 행정구역 개편 시, 기존 관리번호 체계를 그대로 승계하고 개방자치단체코드만 일괄 변경한 경우가 있다. 이때 통합 대상 지자체와 번호 대역이 겹쳐 중복이 생긴다.
3. 업종 간 데이터 병합 시 번호 체계 충돌
   - 같은 지자체 안에서도 담당 부서나 세부 업종(예: 일반음식점과 휴게음식점, 구 법령과 신 법령)에 따라 채번 규칙이 달라 번호가 우연히 겹치는 경우가 있다.

### 3. 테이블 구성: 불변·가변 차원 분리, 불변에는 3키만
- **결정**
  - 불변 차원: 사업체당 1행, 3키만 둔다
  - 가변 차원: 사업체 정보(업종·사업장명·주소·좌표) 이력 행. 유효 시작일·유효 종료일을 둔다
- **이유**
  1. 불변값과 가변값을 분리한다
  2. 테이블 하나로 만들면 같은 구 안에서 주소만 바뀔 때 SCD2가 행을 추가해 3키 UNIQUE가 깨진다. 분리하면 가변 차원에만 행이 추가되어 **사업체당 1행을 제약으로 보장**한다
  3. 사업체 수·생존기간처럼 주소가 필요 없는 지표는 불변 차원과 팩트만으로 계산할 수 있다
  4. raw → cleansed에서 팩트를 만들 때 3키를 해시하면 차원에 접근하지 않고도 사업체를 구분할 수 있다
- **불변 차원에 유효 시작일을 넣지 않는 이유**
  - 유효 시작일은 주소나 사업체 정보가 바뀔 때마다 늘어나는 값이다. 불변 차원에 넣으면 가변 차원처럼 행이 늘어 분리한 의미가 없다
  - 3키만 두면 3키가 바뀌지 않는 한 같은 값이 유지된다

### 4. 키 방식: 불변은 3키 해시 PK, 가변은 (불변 FK, 유효 시작일) 복합 PK
- **결정**
  - 불변 차원 PK: hash(3키)
  - 가변 차원 PK: (불변 차원 FK, 유효 시작일) 복합키. 따로 해시하지 않는다
- **대리키를 쓰는 이유**: 3키를 복합 자연키로 쓰면 조인과 WHERE 조건이 복잡해지고, 하나라도 빠뜨리면 결과가 틀린다
- **해시를 쓰는 이유**
  - 시퀀스는 재빌드(개발, 운영, 장애 후 처음부터 다시 적재)할 때마다 id가 달라질 수 있어 복잡하다
  - 해시는 입력이 같으면 결과가 같아 재빌드해도 id가 유지된다. 이 규모에서는 충돌이 사실상 없다
  - 팩트를 만들 때 3키로 바로 계산할 수 있다. 시퀀스는 팩트를 적재할 때마다 차원 조인이 필요하다
- **가변 차원을 해시하지 않는 이유**
  - 해시하면 해시 계산이 하나 늘고, (FK, 유효 시작일) UNIQUE 제약도 따로 걸어야 한다
  - 팩트에는 `business_id`·`start_effective_date`가 있어 복합 FK로 바로 연결된다. 해시하면 팩트에 해시 컬럼을 따로 계산해 넣어야 한다
  - 유효 시작일이 바뀌면 PK가 바뀌는 것은 복합키든 해시든 같다

### 5. 이력 관리: 현재 행은 `유효 종료일 IS NULL`로 판단
- **결정**: is_current 같은 현재 여부 컬럼을 두지 않는다
- **이유**: 유효 종료일과 같은 정보를 두 번 저장하면 두 값이 어긋날 위험이 있고, 이를 막는 테스트 비용이 추가된다

### 6. 검증: 3키 유일성 (2026-12-16, 서울 CSV 19개 업종 전수)
- 동물미용업은 CSV가 없어 제외한다
- **업종 안**: 휴게음식점 외 18개 업종은 3키 중복 0
- **휴게음식점**: 3키 중복 323그룹. 정제 단계에서 중복 제거가 필요하다
  - 모든 컬럼이 같음 242, 공백만 다름 69, 전화번호만 다름 12
  - 전화번호 외 컬럼이 다른 그룹은 없다
- **업종 간**: 3키가 두 업종 이상에 나오는 경우 0
  - "관리번호가 업종 간에 겹치는 경우는 고려하지 않는다"는 가정이 현재 데이터에서 성립한다
- **인허가일자가 빈 행**: 0

## 3. 논리 모델링

### 0. staging 계층

#### 1. base
- 원천별로 열 이름·타입을 맞추고 공백을 정리한다

| 모델 | 원천 |
| --- | --- |
| `base_raw__initial_csv` | 초기 적재 CSV |
| `base_raw__initial_api` | 초기 적재 API (동물미용업) |
| `base_raw__incremental_api` | 변동분 API |

#### 2. staging

| 모델 | 역할 |
| --- | --- |
| `stg_businesses` | base 3개를 합치고 서울 사업체만 남긴 뒤 주소 정제·좌표 변환 |
| `stg_legal_dong` | 서울 법정동의 구·동 이름과 폐지 여부 |
| `stg_geocoding_requests` | 지오코딩할 주소 (좌표가 없는 행) |
| `stg_geocoding_results` | 지오코딩 결과. 원천은 Python이 만드는 `geocoding_results` |

### 1. cleansed 계층

#### 1. 분석 질문
1. 현재 사업체는 5개 중(05 제외) 어떤 상태인가
2. 사업체는 언제 5개 중(05 제외) 하나가 되었는가
3. 사업체의 주소와 좌표는 어디인가 (+ 주소 → 좌표 변환이 성공하였는가)
4. 사업체의 생존기간(중도절단)은 얼마인가
5. 사업체의 업종은 무엇인가
6. 사업체의 주소는 어떻게 변화하였는가

#### 2. 비즈니스 프로세스와 Grain
- 상태 변경: 1행 = 사업체 하나의 상태 변경 한 번 (트랜잭션)

#### 3. 차원
- 사업체
  1. 불변 차원: `dim_business_key`
     - 사업체당 1행
  2. 가변 차원: `dim_business_info`
     - 업종·사업장명·주소·좌표 이력
     - SCD Type 2
     - 주소 변경 이력(분석 질문 6)은 이 차원에서 조회한다
     - 좌표가 null이면 주소 → 좌표 변환 실패
- 상태
  1. `dim_state`
     - 팩트에는 변경 후 상태를 상태 번호로 적는다

#### 4. 버스 매트릭스
| 팩트 \ 차원 | `dim_business_key` | `dim_business_info` | `dim_state` |
| --- | --- | --- | --- |
| `fact_state_change` | O | O | O |

- `dim_business_info`는 복합 FK(`business_id` + `start_effective_date`)로 연결한다

#### 5. 팩트 테이블

##### fact_state_change
- 사업체별 상태 변경 팩트 테이블
- PK: `business_id` + `change_date` + `business_state_code`
- FK: `business_id` + `start_effective_date` → `dim_business_info`
- 스키마

| 컬럼 | 설명 | 타입 | NULL | FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `business_id` | 사업체 ID | VARCHAR | NOT NULL | `dim_business_key.business_id` | 중복 허용 |
| `change_date` | 변경 발생일 | DATE | NOT NULL | | |
| `business_state_code` | 영업 상태 코드 | VARCHAR | NOT NULL | `dim_state.business_state_code` | |
| `prev_business_state_code` | 이전 영업 상태 코드 | VARCHAR | nullable | `dim_state.business_state_code` | 첫 개업 시 이전 상태 없음 |
| `start_effective_date` | `change_date` 시점에 유효한 `dim_business_info` 행의 유효 시작일 | DATE | NOT NULL | | |

- 주석
  - 상세 영업 상태 코드는 쓰지 않는다
  - 관리번호가 업종 간에 겹치는 경우는 고려하지 않는다 (3키 기준 업종 간 중복 0, 2026-12-16 확인)
  - 휴업·영업 재개는 휴업 필드가 있는 10개 업종만 있다. 2026-01-01 이전은 사업체마다 마지막 휴업 구간 하나만, 이후는 전체 이력이 있다 (원천 정의서 1·3장)
  - 인허가일자보다 이른 사건은 원천 오류로 보고 제외한다
  - 미분류(05) 행은 제외한다. 최신 행이 05인 사업체는 이전 이력까지 staging(`stg_businesses`)에서 제거해 사업체 차원·팩트·마트에 모두 없다
    - 이유: 05는 기록이 제외·삭제되었거나 다른 지역으로 전출된 사업체다. 서울로 다시 들어오면 `business_id`를 만드는 3개 필드가 달라져 `business_id` 자체가 달라진다
  - `/history`는 사업체마다 요청일의 마지막 상태만 준다고 가정한다. 20개 업종 30일 확인 결과 같은 사업체의 하루 2회 이상 상태 변경은 0건. 2행 이상 들어오면 PK로 막는다 (UNIQUE만 지정하는 방법도 있음)

#### 6. 차원 테이블

##### dim_business_key
- 사업체의 키(불변)
- PK: `business_id`
- UNIQUE: `local_government_code` + `permit_date` + `management_number`
- 스키마

| 컬럼 | 설명 | 타입 | NULL | FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `business_id` | 사업체 ID | VARCHAR | NOT NULL | | PK. 아래 3개 필드를 hash |
| `local_government_code` | 개방자치단체코드 | VARCHAR | NOT NULL | | |
| `permit_date` | 인허가일자 | DATE | NOT NULL | | |
| `management_number` | 관리번호 | VARCHAR | NOT NULL | | |

- 해시 함수: MD5
- 해시 입력: 3개 필드를 `local_government_code` → `permit_date` → `management_number` 순서로 구분자 `|`를 넣어 concat해 MD5에 넣는다. `permit_date`는 VARCHAR로 변환한다. 공백 제거는 base 모델의 trim을 믿고 따로 하지 않는다.
- 주석
  - 이관은 새로운(다른) 상권에서 새롭게 시작하는 것으로 보고 다른 사업체로 판단한다.
  - 이관 로직을 구현하면 (이관 사업체/전체 사업장) 비율에 비해 복잡성이 매우 커져 구현 대비 이익이 적다. 향후 정말 필요한 경우 작성한다.

##### dim_business_info
- 사업체의 정보(가변)
- SCD Type 2 적용
- PK: `business_id` + `start_effective_date`
- 스키마

| 컬럼 | 설명 | 타입 | NULL | FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `business_id` | 사업체 ID | VARCHAR | NOT NULL | `dim_business_key.business_id` | 중복 허용 |
| `start_effective_date` | 유효 시작일 | DATE | NOT NULL | | PK |
| `end_effective_date` | 유효 종료일 | DATE | nullable | | |
| `industry` | 업종 | VARCHAR | NOT NULL | | |
| `business_name` | 사업장명 | VARCHAR | NOT NULL | | |
| `lot_number_address` | 지번 주소 | VARCHAR | | | |
| `road_name_address` | 도로명 주소 | VARCHAR | | | |
| `x` | x좌표 | DOUBLE | | | |
| `y` | y좌표 | DOUBLE | | | |

- 유효 시작일, 종료일 판단 조건
  - 업종 변경
  - 사업장명 변경
  - 도로명 주소 추가
  - 지번 주소 추가
  - 지번 주소, 도로명 주소, x, y 변경
- 주석
  - 이름이 null인 사업장은 사업장 자체를 DW에 저장하지 않는다.
  - 첫 버전의 유효 시작일은 인허가일자다.
  - 하루에 여러 행이 들어오면 그날 마지막 행만 쓴다.
  - 주소는 staging에서 정제한 주소, `x`·`y`는 경도·위도(EPSG:4326)다.

##### dim_state
- 사업체의 상태
- dbt seed(`dim_state.csv`)로 관리한다
- PK: `business_state_code`
- 스키마

| 컬럼 | 설명 | 타입 | NULL | FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `business_state_code` | 영업 상태 코드 | VARCHAR | NOT NULL | | PK |
| `business_state_name` | 영업 상태명 | VARCHAR | NOT NULL | | |

- 코드

| 코드 | 상태명 | 설명 |
| --- | --- | --- |
| 01 | 영업 | 인허가가 유효하고 휴업 신고가 없는 상태 |
| 02 | 휴업 | 휴업 신고 기간 중인 상태 |
| 03 | 폐업 | 폐업 신고로 사업장이 종료된 상태 |
| 04 | 말소 | 허가 취소·말소로 사업장이 종료된 상태 |
| 05 | 제외 | 원천 상태명 '제외/삭제/전출'. 관찰 대상에서 제외 |
| 99 | 기타 | 01~05 외 모든 코드 (2026-12-16 CSV 19개 업종에는 없음) |

#### 7. 관찰 대상: 서울 밖 사업체 제거
- 현재 주소가 서울 밖인 사업체는 staging(`stg_businesses`)에서 제거한다. 그래서 cleansed의 팩트·차원에도 들어가지 않는다 (관측 규칙, [상태 정의서](../domain/1_state_definition.md))
- 판단은 staging의 원본 지번·도로명 주소로 한다. 정제 주소는 `…도`로 시작하는 주소를 NULL로 만들어 서울 밖인지 알 수 없다
- 지번·도로명 중 하나라도 다른 시·도로 시작하면 서울 밖이다. 서울 동 이름이 다른 지역에도 있어 이 판단을 먼저 한다
- 나머지는 지번·도로명 중 하나라도 서울 시·구·동 이름과 LIKE로 맞으면 서울이다
- 둘 다 아니면(UNKNOWN, 주소 없음 포함) 서울인지 알 수 없으므로 서울 밖과 똑같이 제거한다
- 서울 시·구·동 이름: 국토교통부 법정동코드 CSV를 S3 raw에 원본 그대로 두고 source(`read_csv`, CP949)로 읽어, staging에서 법정동명을 시·구·동으로 나눈다
- 근거: [11번 노트북](../../notebooks/11_seoul_address_judgment.ipynb)

### 2. mart 계층
- cleansed의 팩트·차원을 화면(FR-7)용으로 펼치고, 화면용 파일로 나눠 DM(Parquet)으로 내보낸다 (7. 내보내기).

#### 1. 분석 질문
- "무엇을, 어떤 단위로 보는가"
1. 개별 사업체의 현재 상태를 본다.
2. 개별 사업체의 상태 변경 이력을 본다.
3. 개별 사업체의 생존기간(중도절단)을 본다.
4. 개별 사업체의 위치를 지도에서 본다.
5. 개별 사업체를 사업장명·업종으로 찾는다.
6. 개별 사업체의 정보(사업장명·위치) 변경 이력을 본다.

#### 2. 지표
- BI에서 보여줄 값 중 계산해서 만드는 값
- 생존기간 = 폐업일 또는 말소일 − 인허가 날짜
- 중도절단 = 현재 날짜 − 인허가 날짜

#### 3. Grain
- `mart_business_current_info`: 1행 = 사업체 하나의 현재 시점 정보
- `mart_business_state_change_history`: 1행 = 사업체 하나의 상태 변경 한 번
- `mart_business_info_change_history`: 1행 = 사업체 정보(업종·사업장명·주소·좌표) 한 버전

#### 4. 테이블

##### mart_business_current_info
- 사업체 현재 정보 마트 (분석 질문 1·3·4·5)
- PK: `business_id`
- 스키마

| 컬럼 | 설명 | 타입 | NULL | FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `business_id` | 사업체 ID | VARCHAR | NOT NULL | `dim_business_key.business_id` | PK |
| `local_government_code` | 개방자치단체코드 | VARCHAR | NOT NULL | | |
| `permit_date` | 인허가일자 | DATE | NOT NULL | | |
| `management_number` | 관리번호 | VARCHAR | NOT NULL | | |
| `industry` | 업종 | VARCHAR | NOT NULL | | |
| `business_name` | 사업장명 | VARCHAR | NOT NULL | | |
| `lot_number_address` | 지번 주소 | VARCHAR | | | |
| `road_name_address` | 도로명 주소 | VARCHAR | | | |
| `x` | x좌표 | DOUBLE | | | |
| `y` | y좌표 | DOUBLE | | | |
| `business_state_code` | 영업 상태 코드 | VARCHAR | NOT NULL | | |
| `business_state_name` | 영업 상태명 | VARCHAR | NOT NULL | | |
| `survival_days` | 중도절단/생존기간 | INTEGER | NOT NULL | | 영업/폐업 여부는 상태코드로 판단 |

##### mart_business_state_change_history
- 사업체 영업 상태 변경 이력 마트 (분석 질문 2)
- PK: `business_id` + `change_date` + `business_state_code`
- 스키마

| 컬럼 | 설명 | 타입 | NULL | FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `business_id` | 사업체 ID | VARCHAR | NOT NULL | | `mart_business_current_info`와 연결하는 키 |
| `change_date` | 변경 발생일 | DATE | NOT NULL | | |
| `business_state_code` | 변경 후 영업 상태 코드 | VARCHAR | NOT NULL | | |
| `business_state_name` | 변경 후 영업 상태명 | VARCHAR | NOT NULL | | `dim_state`에서 가져옴 |
| `change_event_name` | 상태 변경명 | VARCHAR | NOT NULL | | 개업·휴업·영업 재개·폐업·말소 중 하나 |

##### mart_business_info_change_history
- 사업체 정보 변경 이력 마트 (분석 질문 6)
- PK: `business_id` + `start_effective_date`
- 스키마

| 컬럼 | 설명 | 타입 | NULL | FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `business_id` | 사업체 ID | VARCHAR | NOT NULL | | `mart_business_current_info`와 연결하는 키 |
| `start_effective_date` | 유효 시작일 | DATE | NOT NULL | | |
| `end_effective_date` | 유효 종료일 | DATE | | | 현재 버전이면 null |
| `industry` | 업종 | VARCHAR | NOT NULL | | |
| `business_name` | 사업장명 | VARCHAR | NOT NULL | | |
| `lot_number_address` | 지번 주소 | VARCHAR | | | |
| `road_name_address` | 도로명 주소 | VARCHAR | | | |
| `x` | x좌표 | DOUBLE | | | |
| `y` | y좌표 | DOUBLE | | | |

#### 5. 원천 제약 반영
- 휴업 없는 업종: 원천에 휴업 상태가 없으므로 원천 그대로 따른다 (마트에서 따로 구분하지 않음)
- 2026년 이전 휴업: 사업체마다 마지막 휴업 구간 하나만 파악할 수 있어 부정확함을 대시보드 안내 문구로 표시한다 (마트에 컬럼을 두지 않음)
- 인허가일자 `1900-01-01`: 실제 날짜가 아닐 수 있어 생존기간·중도절단이 부정확함을 대시보드 안내 문구로 표시한다
- 원천의 상태와 날짜가 서로 맞지 않는 사업체: 상태가 원천과 다를 수 있음을 대시보드 안내 문구로 표시한다
- 감지일 대체 날짜: 최종 수정일자로 대체한다
- 05(제외): 마트에 넣지 않는다
- 좌표 null(지오코딩 실패): 지도가 아닌 목록에 별도로 표시한다

#### 6. 검증
- 분석 질문마다 SQL 한 번으로 답할 수 있는지 확인한다. => 완료

#### 7. 내보내기
- 브라우저가 한 번에 받는 양을 줄이려고, 마트를 통째로 내보내지 않고 화면에서 쓰는 단위로 나눈다
- 마트 테이블은 그대로 두고 `export_to_parquet` 매크로가 S3에 저장할 때 나눈다

| 파일 | 담는 사업체 | 나누는 기준 |
| --- | --- | --- |
| 지도 (사업체 ID, 업종, 상태, 좌표, 사업장명) | 영업·휴업, 좌표 있음 | 나누지 않음 |
| 정보 변경 이력 | 전체 | 사업체 ID 앞 2글자 |
| 상태 변경 이력 (생존기간 포함) | 전체 | 사업체 ID 앞 2글자 |
| 폐업·말소 목록 | 폐업·말소 | 업종 + 자치구(`local_government_code`) |
| 좌표 없는 목록 | 영업·휴업, 좌표 없음 | 나누지 않음 |

- 지도 파일의 좌표는 크기를 줄이려고 FLOAT로 저장한다
