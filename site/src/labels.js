/** 업종 키와 한글 이름 (docs/requirements/PRD.md "대상 업종") */
export const INDUSTRIES = {
  pharmacy: "약국",
  clinic: "의원",
  optical_shop: "안경업",
  pet_grooming: "동물 미용업",
  animal_hospital: "동물 병원",
  karaoke_room: "노래연습장업",
  pc_bang: "인터넷컴퓨터게임시설제공업",
  lodging: "숙박업",
  beauty_salon: "미용업",
  barber_shop: "이용업",
  laundry: "세탁업",
  billiard_hall: "당구장업",
  fitness_center: "체력단련장업",
  martial_arts_dojo: "체육도장업",
  public_bath: "목욕장업",
  bakery: "제과점영업",
  general_restaurant: "일반음식점",
  rest_cafe: "휴게음식점",
  singing_bar: "단란주점영업",
  entertainment_bar: "유흥주점영업",
};

/** 개방자치단체코드와 자치구 이름 */
export const GU = {
  3000000: "종로구",
  3010000: "중구",
  3020000: "용산구",
  3030000: "성동구",
  3040000: "광진구",
  3050000: "동대문구",
  3060000: "중랑구",
  3070000: "성북구",
  3080000: "강북구",
  3090000: "도봉구",
  3100000: "노원구",
  3110000: "은평구",
  3120000: "서대문구",
  3130000: "마포구",
  3140000: "양천구",
  3150000: "강서구",
  3160000: "구로구",
  3170000: "금천구",
  3180000: "영등포구",
  3190000: "동작구",
  3200000: "관악구",
  3210000: "서초구",
  3220000: "강남구",
  3230000: "송파구",
  3240000: "강동구",
};

/** 영업 상태 코드별 이름과 색 */
export const STATES = {
  "01": { name: "영업", color: "#2a78d6" },
  "02": { name: "휴업", color: "#e0561b" },
  "03": { name: "폐업", color: "#6b6b6b" },
  "04": { name: "말소", color: "#3d3d3d" },
  99: { name: "기타", color: "#6b6b6b" },
};

/**
 * 생존기간 문구를 만든다. 영업·휴업은 아직 끝나지 않은 기간(중도절단)이라 다르게 쓴다.
 * @param {string} stateCode 영업 상태 코드.
 * @param {number} days 생존기간 또는 중도절단 일수.
 * @returns {string} 화면에 쓸 문구.
 */
export function survivalText(stateCode, days) {
  const count = days.toLocaleString("ko-KR");
  return stateCode === "01" || stateCode === "02"
    ? `인허가 후 ${count}일째`
    : `생존기간 ${count}일`;
}
