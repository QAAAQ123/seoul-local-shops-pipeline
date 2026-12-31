import { loadFile, query } from "./db.js";
import { INDUSTRIES, STATES, survivalText } from "./labels.js";
import {
  infoHistoryPath,
  infoHistorySql,
  stateHistoryPath,
  stateHistorySql,
} from "./queries.js";

/**
 * 글자를 담은 요소를 만든다. 데이터는 HTML로 해석하지 않는다.
 * @param {string} tag 태그 이름.
 * @param {string} text 넣을 글자.
 * @param {object} props 요소에 지정할 속성.
 * @returns {HTMLElement} 만든 요소.
 */
export function el(tag, text = "", props = {}) {
  return Object.assign(document.createElement(tag), { textContent: text }, props);
}

/**
 * 사업체의 이력 두 가지를 읽는다.
 * @param {string} id 사업체 ID.
 * @returns {Promise<{states: object[], infos: object[]}>} 상태 변경 이력과 정보 변경 이력(최신순).
 */
export async function loadHistory(id) {
  await Promise.all([loadFile(stateHistoryPath(id)), loadFile(infoHistoryPath(id))]);
  const state = stateHistorySql(id);
  const info = infoHistorySql(id);
  const [states, infos] = [
    await query(state.sql, state.params),
    await query(info.sql, info.params),
  ];
  return { states: states.toArray(), infos: infos.toArray() };
}

/**
 * 상세 화면의 내용을 만든다.
 * @param {object} business 목록이나 지도에서 고른 사업체.
 * @param {{states: object[], infos: object[]}} history 사업체의 이력.
 * @returns {HTMLElement[]} 화면에 넣을 요소 목록.
 */
export function detailContent(business, { states, infos }) {
  const code = business.business_state_code;
  const stateList = el("ol", "", { id: "state-history", className: "history" });
  for (const s of states) {
    const item = el("li");
    item.append(el("time", s.change_date), el("strong", s.change_event_name));
    stateList.append(item);
  }

  const infoList = el("ol", "", { id: "info-history", className: "history" });
  for (const i of infos) {
    const item = el("li");
    item.append(
      el("time", `${i.start_date} ~ ${i.end_date ?? "현재"}`),
      el("strong", i.business_name),
      el("span", i.road_name_address ?? i.lot_number_address ?? "주소 없음"),
    );
    infoList.append(item);
  }

  const summary = el("p", "", { className: "summary" });
  const badge = el("span", STATES[code].name, { className: "badge" });
  badge.style.background = STATES[code].color;
  summary.append(badge, survivalText(code, states[0].survival_days));

  return [
    el("h2", business.business_name),
    el("p", INDUSTRIES[business.industry], { className: "muted" }),
    summary,
    el("h3", "상태 변경 이력"),
    stateList,
    el("h3", "정보 변경 이력"),
    infoList,
  ];
}
