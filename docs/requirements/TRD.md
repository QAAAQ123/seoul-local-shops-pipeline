# 서울 사업체 및 지역 생명주기 파이프라인 TRD

## 1. 개요
- 대상: [PRD](./PRD.md)의 1단계 (개별 사업체)
- 원천의 필드·호출 조건: [데이터 원천](../domain/3_data_source.md)
- 상태·지표 정의: [상태 정의서](../domain/1_state_definition.md), [지표 정의서](../domain/2_metric_definition.md)

## 2. 요구사항
- **데이터**
	- 같은 관리번호가 바뀌어 들어온다. 관리번호별 최신 상태를 유지한다.
	- 휴업·영업 재개 이력이 필요하다.
	- 좌표를 지도에 표시한다.
	- 규모: 수~수십 GB (미측정)
- **비기능**
	- 재처리: raw를 보존해 이후 단계를 언제든 다시 만든다.
	- 멱등성: 같은 수집일자로 다시 돌려도 결과가 같다.
	- 실패 복구: 실패한 수집일자만 다시 돌린다.
	- 호출 한도: 일간 수집이 업종별 하루 한도(500~3,000회, [업종별 호출 한도](../profiling/2_api_profile.md#3-업종별-호출-한도)) 안에 든다. 지오코딩(SGIS)은 무제한 요청 가능하다.
	- 조회: 정적 BI
	- 비용: 월 $20 이하
- **제약**: 오케스트레이터는 Airflow

## 3. 아키텍처
- [ARCHITECTURE](./ARCHITECTURE.md)

## 4. 아키텍처 결정
- [ADR](./ADR.md)

## 5. 데이터 설계
### 5.1 수집
| 작업 | 원천 | 주기 | 방식 |
|---|---|---|---|
| 초기 적재 | 서울 열린데이터광장 CSV | 1회 | 파일 다운로드 |
| 초기 적재 (동물미용업) | 공공데이터포털 API | 1회 | CSV 없음 → `/info` 서울 전체 조회 |
| 변동분 | 공공데이터포털 API 이력조회(`/history`) | 매일 | 수집일자 D: 기준일자 D+1 + 데이터갱신시점 [D, D+1), 서울 전체(`6110000_ALL`) 조회 |
| 백필·복구 | 같은 `/history` | 필요 시 | 변동분과 같은 조회를 과거 수집일자에 실행 |

- 초기 적재 이후 변동분은 `/history`로만 받는다. `/info`는 동물미용업 초기 적재에만 쓴다
- 수집일자 D의 변동분은 D+1 이후 조회 (D+1 조회에 D의 변경이 모두 반영됨, 2026-12-14 실측)
- API 응답 코드: 정상은 `resultCode` `"0"`으로 공통 응답 코드(두 자리, 예: `"30"`)와 형식이 다르다. 게이트웨이 오류는 HTTP 4xx와 `cmmMsgHeader.returnReasonCode`로 온다 (2026-12-13 실측)
- 호출 수
	- 일간: 업종당 서울 하루 변경 100건마다 1회 (최소 1회). 2026-11-23 ~ 12-06 실측 최대는 일반음식점 254건(3회), 나머지 업종 76건 이하(1회) → 20개 업종 하루 약 22회
	- 백필(이력조회): 수집일자마다 업종당 최소 1회. 원천이 대량 갱신된 날은 하루치가 수백 회다(일반음식점 2026-05-11 672회) → 업종별 일일 한도(500~3,000회)를 넘으면 며칠에 나눠 실행

### 5.2 raw 저장 구조
- 저장소: S3 (로컬 개발은 MinIO, `docker-compose.dev.yaml`), 버킷 `seoul-shops-raw` (CSV·API 공용)
- 키 (파티션 표기 `이름=값`)
	- 초기 적재: `businesses/initial/industry={업종 영어}/`. CSV·API 구분 없음. 다운로드 시각은 `_manifest.json`에 남는다
	- 변동분·백필: `businesses/incremental/industry={업종 영어}/date=YYYY-MM-DD/`. `date`는 (데이터 포털의)수집일자 D
	- 참조 데이터: `reference/legal_dong/`. 국토교통부 법정동코드 CSV. 수동으로 받아 올리고, 갱신하면 같은 키에 덮어쓴다
- 객체 (키 폴더 안)
	- CSV: `data.csv`. 원본 그대로
	- API: `data.json`. 날짜·업종별 하나. 여러 페이지는 하나로 합치고, 변경 0건인 날은 빈 JSON
	- 수집 메타데이터: `_manifest.json`. 다운로드 시각, 원본 URL, 용량(`bytes`), 행 수(`row_count`), 요청 조건(API). 읽을 때는 `data.*`만 지정한다
	- 예: `seoul-shops-raw/businesses/initial/industry=pharmacy/data.csv`, `seoul-shops-raw/businesses/incremental/industry=pharmacy/date=2026-12-12/data.json`
- 재실행: 실패한 업종만 다시 쓴다
	- 초기 적재: 같은 업종은 같은 키에 덮어쓴다
	- 변동분·백필: 같은 수집일자는 언제 재실행해도 같은 키에 덮어쓴다
- 인코딩: 변환 없이 원본 바이트 저장
- 업종 (20개)
	- 약국(pharmacy), 의원(clinic), 안경업(optical_shop), 동물미용업(pet_grooming), 동물병원(animal_hospital)
	- 노래연습장업(karaoke_room), 인터넷컴퓨터게임시설제공업(pc_bang), 숙박업(lodging), 미용업(beauty_salon), 이용업(barber_shop)
	- 세탁업(laundry), 당구장업(billiard_hall), 체력단련장업(fitness_center), 체육도장업(martial_arts_dojo), 목욕장업(public_bath)
	- 제과점영업(bakery), 일반음식점(general_restaurant), 휴게음식점(rest_cafe), 단란주점영업(singing_bar), 유흥주점영업(entertainment_bar)
- 제외
	- 동물미용업: CSV가 없어 CSV 적재 대상에서 제외
	- 일반음식점(신)·휴게음식점(신): 모든 적재에서 제외

### 5.3 품질 체크
- 관리번호 중복
- 폐업·말소 행의 폐업일자 채움 비율
- 좌표·지번주소 결측 비율, 서울 범위 밖 위경도
- 행정동 미배정 비율
- 업종별 휴업 코드 존재 여부
- 인허가일자가 폐업일자보다 늦은 행

## 6. 비용 (서울 리전, 월)
| 항목 | 예상 |
|---|---|
| EC2 t4g.large ($0.0832/시간 × 하루 1~2시간) | $2.5 ~ $5 |
| EBS gp3 30GB | 약 $2.7 |
| 공인 IPv4, S3, CloudWatch | $1 내외 |
| GitHub Pages | 무료 (공개 저장소) |
| **합계** | **약 $5 ~ $8** (예산 $20) |

## 7. 검증
- 초기 적재 후 업종별 행 수·용량
- 초기 적재·백필·일간 배치의 실행 시간과 메모리 (t4g.large로 충분한지)
- EC2가 실제로 꺼지는지
- 정적 사이트의 지도, 사업체 검색, 로딩 시간
- GitHub Pages 한도(사이트 1GB, 월 전송량 100GB), 월 전체 비용
