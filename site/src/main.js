import "./style.css";
import { loadFile, query } from "./db.js";
import { detailContent, el, loadHistory } from "./detail.js";
import { GU, INDUSTRIES, STATES } from "./labels.js";
import { createMap } from "./map.js";
import { closedPath, LIST_LIMIT, listSql, MAP_PATH, MAP_SQL, NO_COORDS_PATH } from "./queries.js";

const $ = (id) => document.getElementById(id);
const tabs = [...document.querySelectorAll("[role=tab]")];
const count = (n) => `${n.toLocaleString("ko-KR")}곳`;

let tab = "map";
let request = 0; // 늦게 끝난 이전 조회가 화면을 덮지 않게 하는 번호
let map;
let businesses; // 지도 파일 전체. 점의 index가 행 번호다

/**
 * 고르는 상자에 항목을 넣는다.
 * @param {HTMLSelectElement} select 고르는 상자.
 * @param {string} first 아무것도 고르지 않았을 때의 글자.
 * @param {Record<string, string>} labels 값과 이름.
 */
function fillSelect(select, first, labels) {
  select.append(new Option(first, ""));
  for (const [value, label] of Object.entries(labels)) select.append(new Option(label, value));
}

/**
 * 목록과 상세 중 하나만 보여준다.
 * @param {boolean} detail 상세를 보여줄지 여부.
 */
function showDetail(detail) {
  $("results").hidden = detail;
  $("detail").hidden = !detail;
}

/**
 * 사업체 목록을 그린다.
 * @param {object[]} rows 보여줄 사업체.
 * @param {number} total 전체 사업체 수.
 */
function renderList(rows, total) {
  showDetail(false);
  $("list-status").textContent =
    total > rows.length ? `${count(total)} 중 ${rows.length}곳 표시` : count(total);
  $("list").replaceChildren(
    ...rows.map((b) => {
      const button = el("button", b.business_name, { type: "button" });
      const address = b.road_name_address ?? b.lot_number_address;
      const parts = [STATES[b.business_state_code].name, INDUSTRIES[b.industry], address];
      button.append(el("small", parts.filter(Boolean).join(" · ")));
      button.addEventListener("click", () => openBusiness(b));
      const item = el("li");
      item.append(button);
      return item;
    }),
  );
}

/**
 * 목록 대신 안내 글자만 보여준다.
 * @param {string} text 안내 글자.
 */
function renderMessage(text) {
  showDetail(false);
  $("list-status").textContent = text;
  $("list").replaceChildren();
}

/**
 * 사업체의 상세를 연다. 지도에 있는 사업체면 그 위치로 이동한다.
 * @param {object} business 고른 사업체.
 * @param {boolean} move 지도를 움직일지 여부.
 */
async function openBusiness(business, move = true) {
  const current = ++request;
  if (business.x != null) map?.select(business.x, business.y, move);
  const back = el("button", "← 목록으로", { type: "button", className: "back" });
  back.addEventListener("click", () => {
    request++;
    showDetail(false);
  });
  const show = (...content) => {
    if (current !== request) return;
    $("detail").replaceChildren(back, ...content);
    showDetail(true);
  };
  show(el("p", "이력을 받는 중…"));
  try {
    show(...detailContent(business, await loadHistory(business.business_id)));
  } catch (error) {
    console.error(error);
    show(el("p", "이력을 받지 못했습니다. 다시 눌러 주세요."));
  }
}

/** 지금 탭과 조건에 맞는 목록을 조회한다. */
async function search() {
  const current = ++request;
  const [industry, gu, name] = [$("industry").value, $("gu").value, $("name").value.trim()];
  const closed = tab === "closed";
  if (tab === "map" && !name) {
    return renderMessage("사업장명을 입력하거나 지도의 점을 눌러 주세요.");
  }
  if (closed && !(industry && gu)) {
    return renderMessage("업종과 자치구를 골라 주세요.");
  }
  const path = { map: MAP_PATH, closed: closedPath(industry, gu), noCoords: NO_COORDS_PATH }[tab];
  renderMessage("찾는 중…");
  try {
    // 폐업·말소 파일은 업종으로 이미 나뉘어 업종 열이 없다
    const { sql, params } = listSql(path, closed ? { name } : { name, industry });
    // 폐업·말소가 한 곳도 없는 업종·자치구는 파일이 없다
    const found = (await loadFile(path)) ? (await query(sql, params)).toArray() : [];
    const rows = closed ? found.map((b) => ({ ...b.toJSON(), industry })) : found;
    if (current === request) renderList(rows, rows[0]?.total ?? 0);
  } catch (error) {
    console.error(error);
    if (current === request) renderMessage("데이터를 받지 못했습니다. 새로고침해 주세요.");
  }
}

/** 고른 업종의 점만 지도에 남기고 개수를 표시한다. */
function filterMap() {
  if (!businesses || !map) return;
  const industry = $("industry").value;
  map.setIndustry(industry);
  const column = businesses.getChild("industry");
  let shown = businesses.numRows;
  if (industry) {
    shown = 0;
    for (const value of column) if (value === industry) shown++;
  }
  $("map-status").textContent = `${count(shown)} 표시`;
}

/**
 * 지도에서 누른 자리의 사업체를 보여준다. 여러 곳이면 목록에서 고르게 한다.
 * @param {number[]} indexes 지도 파일의 행 번호.
 */
function pick(indexes) {
  request++;
  if (indexes.length === 1) return openBusiness(businesses.get(indexes[0]), false);
  const rows = indexes.slice(0, LIST_LIMIT).map((i) => businesses.get(i));
  renderList(rows, indexes.length);
}

/** 지도 파일을 받아 점으로 표시한다. */
async function startMap() {
  const [created, table] = await Promise.all([
    createMap($("map"), pick),
    loadFile(MAP_PATH).then(() => query(MAP_SQL)),
  ]);
  const column = (name) => table.getChild(name);
  const [x, y, state, industry] = ["x", "y", "business_state_code", "industry"].map(column);
  const features = Array.from({ length: table.numRows }, (_, index) => ({
    type: "Feature",
    geometry: { type: "Point", coordinates: [x.get(index), y.get(index)] },
    properties: { index, state: state.get(index), industry: industry.get(index) },
  }));
  await created.setPoints(features);
  map = created;
  businesses = table;
  filterMap();
}

fillSelect($("industry"), "전체", INDUSTRIES);
fillSelect($("gu"), "선택", GU);

for (const button of tabs) {
  button.addEventListener("click", () => {
    tab = button.dataset.tab;
    for (const t of tabs) t.setAttribute("aria-selected", String(t === button));
    $("gu-field").hidden = tab !== "closed";
    search();
  });
}

let timer;
$("name").addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(search, 200); // 입력이 멈춘 뒤 한 번만 찾는다
});
$("gu").addEventListener("change", search);
$("industry").addEventListener("change", () => {
  filterMap();
  search();
});
$("filters").addEventListener("submit", (event) => event.preventDefault());

search();
startMap().catch((error) => {
  console.error(error);
  $("map-status").textContent = "지도를 표시하지 못했습니다. 새로고침해 주세요.";
});
