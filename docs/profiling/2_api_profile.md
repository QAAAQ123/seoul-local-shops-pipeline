# 인허가 API 스키마 조사 (데이터 조회 /info, 이력 조회 /history)

- 원천: 공공데이터포털 인허가 API(행정안전부_{분야}_{업종} 조회서비스) 데이터 조회(`/info`), 이력 조회(`/history`) (2026-12-09 조회)
- `/history` 조회 조건: 데이터기준일자 `20261201`, 개방자치단체코드 `3220000`(서울 강남구)
- 개방자치단체코드: 시·도 전체 코드가 있다 (서울 전체 `6110000_ALL`). 자치구별로 나눠 조회할 필요 없음
- 변동분 조회 조건: `cond[DAT_UPDT_PNT::GTE]`(데이터갱신시점 이상), `cond[DAT_UPDT_PNT::LT]`(데이터갱신시점 미만), 값 형식 `YYYYMMDDHHMMSS` ([API 명세](https://www.data.go.kr/data/15154916/openapi.do))
  - 데이터갱신시점 조건은 `DAT_UPDT_PNT`가 범위 안인 행만 거른다 (SQL의 `WHERE DAT_UPDT_PNT >= 시작 AND DAT_UPDT_PNT < 끝`과 같은 역할)
  - 목적: 매일 전체를 받아 비교하지 않고 바뀐 행만 받아 쌓기 위함 (TRD 5.1 변동분 수집)
- 노트북
  - `/info`: [notebooks/2_api_info_profiling.ipynb](../../notebooks/2_api_info_profiling.ipynb)
  - `/history`: [notebooks/3_api_history_profiling.ipynb](../../notebooks/3_api_history_profiling.ipynb)
  - `/info`·`/history` 스키마 비교: [notebooks/4_api_schema_similarity.ipynb](../../notebooks/4_api_schema_similarity.ipynb)
  - `/info` 서울 일별 변경 건수: [notebooks/5_api_info_daily_changes.ipynb](../../notebooks/5_api_info_daily_changes.ipynb)
- `/info`와 `/history`의 스키마는 모든 업종에서 순서만 다르고 같다(유사도 100%). 4·5장 스키마는 둘에 공통이다.

## 1. `/info`(데이터 조회) 변동분 조회
- `DAT_UPDT_PNT` 조건이 없으면 모든 사업체의 최신 상태를 준다 (예: 서울 일반음식점 50만+ 행, 오래전에 폐업해 바뀌지 않은 행 포함)
- `DAT_UPDT_PNT` 조건을 걸면 그 기간에 마지막으로 바뀐 사업체의 현재 상태를 준다 (바뀐 사건 목록이 아님)
- 하루라도 건너뛰면 그날 바뀌고 이후 바뀌지 않은 사업체가 빠진다
- 조회 전에 다시 바뀐 사업체는 중간 상태가 남지 않는다 (예: D 휴업 → D+1 영업 재개면, D+2에 D 범위를 조회해도 나오지 않음)
- 서울 일별 변경 건수 (`6110000_ALL`, 2026-11-23 ~ 12-06, [노트북](../../notebooks/5_api_info_daily_changes.ipynb))
  - 하루 최대: 일반음식점 254건, 휴게음식점 76건, 미용업 53건, 의원 40건, 나머지 업종 21건 이하
  - 한 번에 최대 100건(명세)이므로 업종당 하루 1~3회 호출, 20개 업종 합계 약 22회
  - 주말(11-29·30, 12-06)은 0~10건으로 적다
  - 서울 전체 건수가 서울 CSV 행 수와 같다 (약국 22,515, 동물병원 2,249, 노래연습장업 12,816)

## 2. `/history`(이력 조회) 변동분 조회
- `cond[BASE_DATE::EQ]`(필수): 데이터기준일자 `YYYYMMDD` 미만의 값, 즉 그 일자 기준의 상태를 준다 (2026-01-01 이후만)
- 기준일자 미만이므로 `BASE_DATE` `20261111`은 11월 10일까지 반영된 상태다
- `cond[OPN_ATMY_GRP_CD::EQ]`(필수): 서울 전체 `6110000_ALL`
- 기준일자 + 데이터갱신시점 범위로 과거 특정일에 바뀐 사업체를 그 시점 상태로 받는다 (예: `BASE_DATE` `20261111` + `OPN_ATMY_GRP_CD` `6110000_ALL` + 갱신시점 `20261110000000` 이상 `20261111000000` 미만)
- 호출 수: 기준일자 하루에 업종당 1~3회 (1장의 서울 일별 변경 건수 기준). 백필(2026-01-01 ~ 약 340일)은 업종당 약 340~1,000회
- 기준일자가 고정되므로 나중에 조회해도 결과가 같고, 중간 상태도 남는다

## 3. 업종별 호출 한도
- 한도는 서비스(업종 API)당 하루 500회이고, 그 업종의 `/info`와 `/history`가 함께 쓴다. 업종끼리는 공유하지 않는다

| 업종                       | 제한                                                 |
| -------------------------- | --------------------------------------------------- |
| 약국                       | 500회          |
| 의원                       | 500회             |
| 안경업                     | 500회       |
| 동물미용업                 | 500회        |
| 동물병원                   | 500회    |
| 노래연습장업               | 500회       |
| 인터넷컴퓨터게임시설제공업 | 500회            |
| 숙박업                     | 500회            |
| 미용업                     | 500회       |
| 이용업                     | 500회        |
| 세탁업                     | 500회           |
| 당구장업                   | 500회      |
| 체력단련장업               | 500회    |
| 체육도장업                 | 500회   |
| 목욕장업                   | 500회        |
| 제과점영업                 | 500회            |
| 일반음식점                 | 500회  |
| 휴게음식점                 | 500회          |
| 단란주점영업               | 500회        |
| 유흥주점영업               | 500회  |


## 4. 업종-URL 매핑
- URL 뒤에 `/info`(데이터 조회) 또는 `/history`(이력 조회)를 붙인다

| 업종                       | URL                                                 |
| -------------------------- | --------------------------------------------------- |
| 약국                       | https://apis.data.go.kr/1741000/pharmacies          |
| 의원                       | https://apis.data.go.kr/1741000/clinics             |
| 안경업                     | https://apis.data.go.kr/1741000/optical_shops       |
| 동물미용업                 | https://apis.data.go.kr/1741000/pet_grooming        |
| 동물병원                   | https://apis.data.go.kr/1741000/animal_hospitals    |
| 노래연습장업               | https://apis.data.go.kr/1741000/karaoke_rooms       |
| 인터넷컴퓨터게임시설제공업 | https://apis.data.go.kr/1741000/pc_bangs            |
| 숙박업                     | https://apis.data.go.kr/1741000/lodgings            |
| 미용업                     | https://apis.data.go.kr/1741000/beauty_salons       |
| 이용업                     | https://apis.data.go.kr/1741000/barber_shops        |
| 세탁업                     | https://apis.data.go.kr/1741000/laundries           |
| 당구장업                   | https://apis.data.go.kr/1741000/billiard_halls      |
| 체력단련장업               | https://apis.data.go.kr/1741000/fitness_centers     |
| 체육도장업                 | https://apis.data.go.kr/1741000/martial_arts_dojo   |
| 목욕장업                   | https://apis.data.go.kr/1741000/public_baths        |
| 제과점영업                 | https://apis.data.go.kr/1741000/bakeries            |
| 일반음식점                 | https://apis.data.go.kr/1741000/general_restaurants |
| 휴게음식점                 | https://apis.data.go.kr/1741000/rest_cafes          |
| 단란주점영업               | https://apis.data.go.kr/1741000/singing_bars        |
| 유흥주점영업               | https://apis.data.go.kr/1741000/entertainment_bars  |

## 5. 공통 스키마와 업종별 스키마

### 공통 (19개)
```text
BPLC_NM(사업장명), CLSBIZ_YMD(폐업일자), CRD_INFO_X(좌표정보X), CRD_INFO_Y(좌표정보Y), DAT_UPDT_PNT(데이터갱신시점),
DAT_UPDT_SE(데이터갱신구분), DTL_SALS_STTS_CD(상세영업상태코드), DTL_SALS_STTS_NM(상세영업상태명), LAST_MDFCN_PNT(최종수정일자),
LCPMT_YMD(인허가일자), LCTN_ZIP(소재지우편번호), LOTNO_ADDR(지번주소), MNG_NO(관리번호), OPN_ATMY_GRP_CD(개방자치단체코드),
ROAD_NM_ADDR(도로명주소), ROAD_NM_ZIP(도로명우편번호), SALS_STTS_CD(영업상태코드), SALS_STTS_NM(영업상태명), TELNO(전화번호)
```

### 업종별 (공통 외 컬럼)

#### 약국 (5개)
```text
DSGN_YMD(지정일자), LCPMT_RTRCN_YMD(인허가취소일자), PMCY_SALS_AREA(약국영업면적), TCBIZ_BGNG_YMD(휴업시작일자),
TCBIZ_END_YMD(휴업종료일자)
```

#### 의원 (11개)
```text
BZSTAT_SE_NM(업태구분명), GFA(총면적), HCWKR_CNT(의료인수), HSPTLZRM_CNT(입원실수), LCPMT_RTRCN_YMD(인허가취소일자),
MDEXM_SBJCT_CN(진료과목내용), MDEXM_SBJCT_CN_NM(진료과목내용명), MDLCR_INST_BTP_NM(의료기관종별명), SCKBD_CNT(병상수),
TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 안경업 (13개)
```text
DSPNS_POLMCHN_CNT(조제용연마기수), EYCHRT_CNT(시력표수), GFA(총면적), GLSSS_WASHMCHN_CNT(안경세척기수), HTR_CNT(가열기수),
LCPMT_RTRCN_YMD(인허가취소일자), LNS_CTTMCHN_CNT(렌즈절단기수), MSRMT_CHAI_CNT(측정의자수),
PPL_DSTNC_MEINS_CNT(동공거리측정기수), SMPLLNS_CNT(표본렌즈수), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자),
VRTX_RFRCTMTR_CNT(정점굴절계기수)
```

#### 동물미용업 (7개)
```text
DTL_TASK_SE_NM(세부업무구분명?), LCPMT_RTRCN_YMD(인허가취소일자), LCTN_AREA(소재지면적), RGHT_MNBD_SN(권리주체일련번호),
ROBIZ_YMD(재개업일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 동물병원 (6개)
```text
LCPMT_RTRCN_YMD(인허가취소일자), LCTN_AREA(소재지면적), RGHT_MNBD_SN(권리주체일련번호), ROBIZ_YMD(재개업일자),
TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 노래연습장업 (31개)
```text
AUTO_VNTLTN_YN(자동환기여부), BLDG_USG_NM(건물용도명), CULTR_BZMN_SE_NM(문화사업자구분명),
CULTR_SPTS_TPBIZ_NM(문화체육업종명), CVNFCL_YN(편의시설여부), EMEXIT_YN(비상구여부), EMSTC_YN(비상계단여부),
EXS_GAMBIZ_ADDT_TPBIZ_NM(기존게임업외업종명), FBCTN_HNDL_ITEM_CN(제작취급품목내용), FCAR(시설면적),
FRFGT_FCLT_YN(소방시설여부), GRND_NOFL(지상층수), JVNILE_RM_CNT(청소년실수), JVNILE_RM_YN(청소년실여부),
KAROOM_RM_CNT(노래방실수), LCPMT_RTRCN_YMD(인허가취소일자), LTG_FCLT_EN(조명시설유무), LTG_FCLT_ILLMNT(조명시설조도),
PASSG_WIDTH(통로너비), PVSN_VG_NM(제공게임물명), RGN_SE_NM(지역구분명), SNDPRF_FCLT_YN(방음시설여부),
SOND_FCLT_YN(음향시설여부), SPCL_LTG_YN(특수조명여부), SURRND_ENVRNMNT_NM(주변환경명), TCBIZ_BGNG_YMD(휴업시작일자),
TCBIZ_END_YMD(휴업종료일자), TOTAL_GMCON_CNT(총게임기수), TOTAL_NOFL(총층수), UDGD_NOFL(지하층수),
VIDEO_PLYR_NM(비디오재생기명)
```

#### 인터넷컴퓨터게임시설제공업 (32개)
```text
AUTO_VNTLTN_YN(자동환기여부), BLDG_USG_NM(건물용도명), CULTR_BZMN_SE_NM(문화사업자구분명),
CULTR_SPTS_TPBIZ_NM(문화체육업종명), CVNFCL_YN(편의시설여부), EMEXIT_YN(비상구여부), EMSTC_YN(비상계단여부),
ETC_DSCTN_2(기타설명2?), EXS_GAMBIZ_ADDT_TPBIZ_NM(기존게임업외업종명), FBCTN_HNDL_ITEM_CN(제작취급품목내용), FCAR(시설면적),
FRFGT_FCLT_YN(소방시설여부), GRND_NOFL(지상층수), JVNILE_RM_CNT(청소년실수), JVNILE_RM_YN(청소년실여부),
KAROOM_RM_CNT(노래방실수), LCPMT_RTRCN_YMD(인허가취소일자), LTG_FCLT_EN(조명시설유무), LTG_FCLT_ILLMNT(조명시설조도),
PASSG_WIDTH(통로너비), PVSN_VG_NM(제공게임물명), RGN_SE_NM(지역구분명), SNDPRF_FCLT_YN(방음시설여부),
SOND_FCLT_YN(음향시설여부), SPCL_LTG_YN(특수조명여부), SURRND_ENVRNMNT_NM(주변환경명), TCBIZ_BGNG_YMD(휴업시작일자),
TCBIZ_END_YMD(휴업종료일자), TOTAL_GMCON_CNT(총게임기수), TOTAL_NOFL(총층수), UDGD_NOFL(지하층수),
VIDEO_PLYR_NM(비디오재생기명)
```

#### 숙박업 (18개)
```text
BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수), BZSTAT_SE_NM(업태구분명),
CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자), CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유), CNDNAL_PRMSN_END_YMD(조건부허가종료일자),
FML_PRCTR_CNT(여성종사자수), KSRM_CNT(한실수), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부),
ML_PRCTR_CNT(남성종사자수), SNTTN_BZSTAT_NM(위생업태명), USE_BGNG_GRND_FLR(사용시작지상층),
USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층), USE_ED_UDGD_FLR(사용끝지하층), WSRM_CNT(양실수)
```

#### 미용업 (18개)
```text
BED_CNT(침대수), BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수),
BZSTAT_SE_NM(업태구분명), CHAI_CNT(좌석수), CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자),
CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유), CNDNAL_PRMSN_END_YMD(조건부허가종료일자), FML_PRCTR_CNT(여성종사자수),
LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), SNTTN_BZSTAT_NM(위생업태명),
USE_BGNG_GRND_FLR(사용시작지상층), USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층),
USE_ED_UDGD_FLR(사용끝지하층)
```

#### 이용업 (18개)
```text
BED_CNT(침대수), BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수),
BZSTAT_SE_NM(업태구분명), CHAI_CNT(좌석수), CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자),
CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유), CNDNAL_PRMSN_END_YMD(조건부허가종료일자), FML_PRCTR_CNT(여성종사자수),
LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), SNTTN_BZSTAT_NM(위생업태명),
USE_BGNG_GRND_FLR(사용시작지상층), USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층),
USE_ED_UDGD_FLR(사용끝지하층)
```

#### 세탁업 (18개)
```text
BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수), BZSTAT_SE_NM(업태구분명),
CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자), CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유), CNDNAL_PRMSN_END_YMD(조건부허가종료일자),
FML_PRCTR_CNT(여성종사자수), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수),
RTRVL_DYER_CNT(회수건조수), SNTTN_BZSTAT_NM(위생업태명), USE_BGNG_GRND_FLR(사용시작지상층),
USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층), USE_ED_UDGD_FLR(사용끝지하층), WSMC_CNT(세탁기수)
```

#### 당구장업 (11개)
```text
BDST_BICOU(건축물동수), BDST_TFA(건축물연면적), CORP_NM(법인명), CULTR_SPTS_TPBIZ_NM(문화체육업종명),
INSRNC_JOIN_YN_CD(보험가입여부코드), LCPMT_RTRCN_YMD(인허가취소일자), LDER_CNT(지도자수),
MBR_RCRT_TOTAL_PERNE(회원모집총인원), PBP_SE_NM(공사립구분명), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 체력단련장업 (15개)
```text
BDST_BICOU(건축물동수), BDST_TFA(건축물연면적), CHARM_AREA(탈의실면적?), CORP_NM(법인명), CULTR_SPTS_TPBIZ_NM(문화체육업종명),
INSRNC_JOIN_YN_CD(보험가입여부코드), LCPMT_RTRCN_YMD(인허가취소일자), LCTN_AREA(소재지면적), LDER_CNT(지도자수),
LNGE_AREA(휴게실면적?), MBR_RCRT_TOTAL_PERNE(회원모집총인원), OFC_AREA(사무실면적?), PBP_SE_NM(공사립구분명),
TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 체육도장업 (12개)
```text
BDST_BICOU(건축물동수), BDST_TFA(건축물연면적), BZSTAT_SE_NM(업태구분명), CORP_NM(법인명),
CULTR_SPTS_TPBIZ_NM(문화체육업종명), INSRNC_JOIN_YN_CD(보험가입여부코드), LCPMT_RTRCN_YMD(인허가취소일자), LDER_CNT(지도자수),
MBR_RCRT_TOTAL_PERNE(회원모집총인원), PBP_SE_NM(공사립구분명), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 목욕장업 (18개)
```text
BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수), BTHRM_CNT(욕실수),
BZSTAT_SE_NM(업태구분명), CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자), CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유),
CNDNAL_PRMSN_END_YMD(조건부허가종료일자), FML_PRCTR_CNT(여성종사자수), LCTN_AREA(소재지면적),
MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), SNTTN_BZSTAT_NM(위생업태명), SWEATRM_YN(발한실여부),
USE_BGNG_GRND_FLR(사용시작지상층), USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층),
USE_ED_UDGD_FLR(사용끝지하층)
```

#### 제과점영업 (20개)
```text
BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), BZSTAT_SE_NM(업태구분명), FCLT_TOTAL_SCL(시설총규모),
FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수),
FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지),
LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액),
SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식),
WTRSPPL_FCLT_SE_NM(급수시설구분명)
```

#### 일반음식점 (20개)
```text
BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), BZSTAT_SE_NM(업태구분명), FCLT_TOTAL_SCL(시설총규모),
FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수),
FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지),
LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액),
SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식),
WTRSPPL_FCLT_SE_NM(급수시설구분명)
```

#### 휴게음식점 (20개)
```text
BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), BZSTAT_SE_NM(업태구분명), FCLT_TOTAL_SCL(시설총규모),
FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수),
FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지),
LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액),
SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식),
WTRSPPL_FCLT_SE_NM(급수시설구분명)
```

#### 단란주점영업 (20개)
```text
BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), BZSTAT_SE_NM(업태구분명), FCLT_TOTAL_SCL(시설총규모),
FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수),
FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지),
LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액),
SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식),
WTRSPPL_FCLT_SE_NM(급수시설구분명)
```

#### 유흥주점영업 (20개)
```text
BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), BZSTAT_SE_NM(업태구분명), FCLT_TOTAL_SCL(시설총규모),
FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수),
FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지),
LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액),
SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식),
WTRSPPL_FCLT_SE_NM(급수시설구분명)
```

## 6. 필요 스키마

### 공통 (19개/제외 4개)
- 제외: DAT_UPDT_SE(데이터갱신구분), LCTN_ZIP(소재지우편번호), ROAD_NM_ZIP(도로명우편번호), TELNO(전화번호)
```text
BPLC_NM(사업장명), CLSBIZ_YMD(폐업일자), CRD_INFO_X(좌표정보X), CRD_INFO_Y(좌표정보Y), DAT_UPDT_PNT(데이터갱신시점),
DTL_SALS_STTS_CD(상세영업상태코드), DTL_SALS_STTS_NM(상세영업상태명), LAST_MDFCN_PNT(최종수정일자), LCPMT_YMD(인허가일자),
LOTNO_ADDR(지번주소), MNG_NO(관리번호), OPN_ATMY_GRP_CD(개방자치단체코드), ROAD_NM_ADDR(도로명주소),
SALS_STTS_CD(영업상태코드), SALS_STTS_NM(영업상태명)
```

### 업종별 (공통 외 컬럼)

#### 약국 (5개/제외 2개)
- 제외: DSGN_YMD(지정일자), PMCY_SALS_AREA(약국영업면적)
```text
LCPMT_RTRCN_YMD(인허가취소일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 의원 (11개/제외 7개)
- 제외: GFA(총면적), HCWKR_CNT(의료인수), HSPTLZRM_CNT(입원실수), MDLCR_INST_BTP_NM(의료기관종별명)(업태구분명과 비슷), SCKBD_CNT(병상수), MDEXM_SBJCT_CN(진료과목내용), MDEXM_SBJCT_CN_NM(진료과목내용명)
```text
BZSTAT_SE_NM(업태구분명), LCPMT_RTRCN_YMD(인허가취소일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 안경업 (13개/제외 10개)
- 제외: DSPNS_POLMCHN_CNT(조제용연마기수), EYCHRT_CNT(시력표수), GFA(총면적), GLSSS_WASHMCHN_CNT(안경세척기수), HTR_CNT(가열기수), LNS_CTTMCHN_CNT(렌즈절단기수), MSRMT_CHAI_CNT(측정의자수), PPL_DSTNC_MEINS_CNT(동공거리측정기수), SMPLLNS_CNT(표본렌즈수), VRTX_RFRCTMTR_CNT(정점굴절계기수)
```text
LCPMT_RTRCN_YMD(인허가취소일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 동물미용업 (7개/제외 3개)
- 제외: DTL_TASK_SE_NM(세부업무구분명?), LCTN_AREA(소재지면적), RGHT_MNBD_SN(권리주체일련번호)
> 권리주체일련번호: 동일한 개설자(대표자·법인)가 운영하는 여러 사업장이나 행정 이력을 식별·연계하기 위해 부여하는 행정 관리 코드
```text
LCPMT_RTRCN_YMD(인허가취소일자), ROBIZ_YMD(재개업일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 동물병원 (6개/제외 2개)
- 제외: LCTN_AREA(소재지면적), RGHT_MNBD_SN(권리주체일련번호)
> 권리주체일련번호: 동일한 개설자(대표자·법인)가 운영하는 여러 사업장이나 행정 이력을 식별·연계하기 위해 부여하는 행정 관리 코드
```text
LCPMT_RTRCN_YMD(인허가취소일자), ROBIZ_YMD(재개업일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 노래연습장업 (31개/제외 28개)
- 제외: AUTO_VNTLTN_YN(자동환기여부), BLDG_USG_NM(건물용도명), CULTR_BZMN_SE_NM(문화사업자구분명), CULTR_SPTS_TPBIZ_NM(문화체육업종명), CVNFCL_YN(편의시설여부), EMEXIT_YN(비상구여부), EMSTC_YN(비상계단여부), EXS_GAMBIZ_ADDT_TPBIZ_NM(기존게임업외업종명), FBCTN_HNDL_ITEM_CN(제작취급품목내용), FCAR(시설면적), FRFGT_FCLT_YN(소방시설여부), GRND_NOFL(지상층수), JVNILE_RM_CNT(청소년실수), JVNILE_RM_YN(청소년실여부), KAROOM_RM_CNT(노래방실수), LTG_FCLT_EN(조명시설유무), LTG_FCLT_ILLMNT(조명시설조도), PASSG_WIDTH(통로너비), PVSN_VG_NM(제공게임물명), SNDPRF_FCLT_YN(방음시설여부), SOND_FCLT_YN(음향시설여부), SPCL_LTG_YN(특수조명여부), SURRND_ENVRNMNT_NM(주변환경명), TOTAL_GMCON_CNT(총게임기수), TOTAL_NOFL(총층수), UDGD_NOFL(지하층수), RGN_SE_NM(지역구분명), VIDEO_PLYR_NM(비디오재생기명)
```text
LCPMT_RTRCN_YMD(인허가취소일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 인터넷컴퓨터게임시설제공업 (32개/제외 29개)
- 제외: AUTO_VNTLTN_YN(자동환기여부), BLDG_USG_NM(건물용도명), CULTR_BZMN_SE_NM(문화사업자구분명), CULTR_SPTS_TPBIZ_NM(문화체육업종명), CVNFCL_YN(편의시설여부), EMEXIT_YN(비상구여부), EMSTC_YN(비상계단여부), ETC_DSCTN_2(기타설명2?), EXS_GAMBIZ_ADDT_TPBIZ_NM(기존게임업외업종명), FBCTN_HNDL_ITEM_CN(제작취급품목내용), FCAR(시설면적), FRFGT_FCLT_YN(소방시설여부), GRND_NOFL(지상층수), JVNILE_RM_CNT(청소년실수), JVNILE_RM_YN(청소년실여부), KAROOM_RM_CNT(노래방실수), LTG_FCLT_EN(조명시설유무), LTG_FCLT_ILLMNT(조명시설조도), PASSG_WIDTH(통로너비), PVSN_VG_NM(제공게임물명), SNDPRF_FCLT_YN(방음시설여부), SOND_FCLT_YN(음향시설여부), SPCL_LTG_YN(특수조명여부), SURRND_ENVRNMNT_NM(주변환경명), RGN_SE_NM(지역구분명), TOTAL_GMCON_CNT(총게임기수), TOTAL_NOFL(총층수), UDGD_NOFL(지하층수), VIDEO_PLYR_NM(비디오재생기명)
```text
LCPMT_RTRCN_YMD(인허가취소일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 숙박업 (18개/제외 18개)
- 제외: BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수), CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자), CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유), CNDNAL_PRMSN_END_YMD(조건부허가종료일자), FML_PRCTR_CNT(여성종사자수), KSRM_CNT(한실수), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), SNTTN_BZSTAT_NM(위생업태명), USE_BGNG_GRND_FLR(사용시작지상층), USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층), USE_ED_UDGD_FLR(사용끝지하층), WSRM_CNT(양실수), BZSTAT_SE_NM(업태구분명)
```text
없음
```

#### 미용업 (18개/제외 17개)
- 제외: BED_CNT(침대수), BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수), CHAI_CNT(좌석수), CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자), CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유), CNDNAL_PRMSN_END_YMD(조건부허가종료일자), FML_PRCTR_CNT(여성종사자수), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), SNTTN_BZSTAT_NM(위생업태명), USE_BGNG_GRND_FLR(사용시작지상층), USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층), USE_ED_UDGD_FLR(사용끝지하층)
```text
BZSTAT_SE_NM(업태구분명)
```

#### 이용업 (18개/제외 17개)
- 제외: BED_CNT(침대수), BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수), CHAI_CNT(좌석수), CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자), CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유), CNDNAL_PRMSN_END_YMD(조건부허가종료일자), FML_PRCTR_CNT(여성종사자수), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), SNTTN_BZSTAT_NM(위생업태명), USE_BGNG_GRND_FLR(사용시작지상층), USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층), USE_ED_UDGD_FLR(사용끝지하층)
```text
BZSTAT_SE_NM(업태구분명)
```

#### 세탁업 (18개/제외 17개)
- 제외: BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수), CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자), CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유), CNDNAL_PRMSN_END_YMD(조건부허가종료일자), FML_PRCTR_CNT(여성종사자수), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), RTRVL_DYER_CNT(회수건조수), SNTTN_BZSTAT_NM(위생업태명), USE_BGNG_GRND_FLR(사용시작지상층), USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층), USE_ED_UDGD_FLR(사용끝지하층), WSMC_CNT(세탁기수)
```text
BZSTAT_SE_NM(업태구분명)
```

#### 당구장업 (11개/제외 8개)
- 제외: BDST_BICOU(건축물동수), BDST_TFA(건축물연면적), CORP_NM(법인명), CULTR_SPTS_TPBIZ_NM(문화체육업종명), INSRNC_JOIN_YN_CD(보험가입여부코드), LDER_CNT(지도자수), MBR_RCRT_TOTAL_PERNE(회원모집총인원), PBP_SE_NM(공사립구분명)
```text
LCPMT_RTRCN_YMD(인허가취소일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 체력단련장업 (15개/제외 12개)
- 제외: BDST_BICOU(건축물동수), BDST_TFA(건축물연면적), CHARM_AREA(탈의실면적?), CORP_NM(법인명), CULTR_SPTS_TPBIZ_NM(문화체육업종명), INSRNC_JOIN_YN_CD(보험가입여부코드), LCTN_AREA(소재지면적), LDER_CNT(지도자수), LNGE_AREA(휴게실면적?), MBR_RCRT_TOTAL_PERNE(회원모집총인원), OFC_AREA(사무실면적?), PBP_SE_NM(공사립구분명)
```text
LCPMT_RTRCN_YMD(인허가취소일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 체육도장업 (12개/제외 8개)
- 제외: BDST_BICOU(건축물동수), BDST_TFA(건축물연면적), CORP_NM(법인명), CULTR_SPTS_TPBIZ_NM(문화체육업종명), INSRNC_JOIN_YN_CD(보험가입여부코드), LDER_CNT(지도자수), MBR_RCRT_TOTAL_PERNE(회원모집총인원), PBP_SE_NM(공사립구분명)
```text
BZSTAT_SE_NM(업태구분명), LCPMT_RTRCN_YMD(인허가취소일자), TCBIZ_BGNG_YMD(휴업시작일자), TCBIZ_END_YMD(휴업종료일자)
```

#### 목욕장업 (18개/제외 17개)
- 제외: BLDG_GRND_FLR_CNT(건물지상층수), BLDG_PSN_SE_NM(건물소유구분명), BLDG_UDGD_FLR_CNT(건물지하층수), BTHRM_CNT(욕실수), CNDNAL_PRMSN_BGNG_YMD(조건부허가시작일자), CNDNAL_PRMSN_DCLR_RSN(조건부허가신고사유), CNDNAL_PRMSN_END_YMD(조건부허가종료일자), FML_PRCTR_CNT(여성종사자수), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), SNTTN_BZSTAT_NM(위생업태명), SWEATRM_YN(발한실여부), USE_BGNG_GRND_FLR(사용시작지상층), USE_BGNG_UDGD_FLR(사용시작지하층), USE_ED_GRND_FLR(사용끝지상층), USE_ED_UDGD_FLR(사용끝지하층)
```text
BZSTAT_SE_NM(업태구분명)
```

#### 제과점영업 (20개/제외 19개)
- 제외: BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), FCLT_TOTAL_SCL(시설총규모), FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수), FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액), SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식), WTRSPPL_FCLT_SE_NM(급수시설구분명)
```text
BZSTAT_SE_NM(업태구분명)
```

#### 일반음식점 (20개/제외 19개)
- 제외: BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), FCLT_TOTAL_SCL(시설총규모), FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수), FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액), SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식), WTRSPPL_FCLT_SE_NM(급수시설구분명)
```text
BZSTAT_SE_NM(업태구분명)
```

#### 휴게음식점 (20개/제외 19개)
- 제외: BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), FCLT_TOTAL_SCL(시설총규모), FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수), FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액), SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식), WTRSPPL_FCLT_SE_NM(급수시설구분명)
```text
BZSTAT_SE_NM(업태구분명)
```

#### 단란주점영업 (20개/제외 19개)
- 제외: BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), FCLT_TOTAL_SCL(시설총규모), FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수), FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액), SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식), WTRSPPL_FCLT_SE_NM(급수시설구분명)
```text
BZSTAT_SE_NM(업태구분명)
```

#### 유흥주점영업 (20개/제외 19개)
- 제외: BIZPLC_SURRND_SE_NM(영업장주변구분명), BLDG_PSN_SE_NM(건물소유구분명), FCLT_TOTAL_SCL(시설총규모), FCTRY_OFJB_EMP_CNT(공장사무직종업원수), FCTRY_PRODWK_EMP_CNT(공장생산직종업원수), FCTRY_SLSPOS_EMP_CNT(공장판매직종업원수), FML_PRCTR_CNT(여성종사자수), GRD_SE_NM(등급구분명), GRNAMT(보증액), HDOFC_EMP_CNT(본사종업원수), HPG(홈페이지), LCTN_AREA(소재지면적), MLT_UTZTN_BSNSSP_YN(다중이용업소여부), ML_PRCTR_CNT(남성종사자수), MRNT_AMOUNT(월세액), SNTTN_BZSTAT_NM(위생업태명), TRDTN_BSNSSP_DSGN_NO(전통업소지정번호), TRDTN_BSNSSP_PRINC_FD(전통업소주된음식), WTRSPPL_FCLT_SE_NM(급수시설구분명)
```text
BZSTAT_SE_NM(업태구분명)
```
