export const MAP_PATH = "map.parquet";
export const NO_COORDS_PATH = "no_coords.parquet";
export const LIST_LIMIT = 50;

/**
 * 폴더 이름의 key=value를 열로 읽지 않도록 Parquet 읽기 구문을 만든다.
 * @param {string} path 등록한 파일 경로.
 * @returns {string} from 절에 쓸 SQL.
 */
const from = (path) => `read_parquet('${path}', hive_partitioning = false)`;

/**
 * 상태 변경 이력 파일의 경로를 만든다.
 * @param {string} id 사업체 ID.
 * @returns {string} 파일 경로.
 */
export const stateHistoryPath = (id) =>
  `state_history/id_prefix=${id.slice(0, 2)}/data_0.parquet`;

/**
 * 정보 변경 이력 파일의 경로를 만든다.
 * @param {string} id 사업체 ID.
 * @returns {string} 파일 경로.
 */
export const infoHistoryPath = (id) =>
  `info_history/id_prefix=${id.slice(0, 2)}/data_0.parquet`;

/**
 * 폐업·말소 목록 파일의 경로를 만든다.
 * @param {string} industry 업종 키.
 * @param {string} gu 개방자치단체코드.
 * @returns {string} 파일 경로.
 */
export const closedPath = (industry, gu) =>
  `closed/industry=${industry}/local_government_code=${gu}/data_0.parquet`;

/** 지도에 찍을 전체 사업체 */
export const MAP_SQL = `select * from ${from(MAP_PATH)}`;

/**
 * 목록 조회문을 만든다. 검색어에 가까운 짧은 이름을 먼저 보여준다.
 * @param {string} path 등록한 파일 경로.
 * @param {{name?: string, industry?: string}} filter 사업장명 검색어와 업종 키.
 * @returns {{sql: string, params: string[]}} SQL과 매개변수.
 */
export function listSql(path, { name = "", industry = "" } = {}) {
  return {
    sql: `
      select *, count(*) over ()::integer as total
      from ${from(path)}
      where contains(lower(business_name), lower($1))
        ${industry ? "and industry = $2" : ""}
      order by length(business_name), business_name, business_id
      limit ${LIST_LIMIT}`,
    params: industry ? [name, industry] : [name],
  };
}

/**
 * 상태 변경 이력 조회문을 만든다.
 * @param {string} id 사업체 ID.
 * @returns {{sql: string, params: string[]}} SQL과 매개변수.
 */
export function stateHistorySql(id) {
  return {
    sql: `
      select change_date::varchar as change_date, change_event_name, survival_days
      from ${from(stateHistoryPath(id))}
      where business_id = $1
      order by change_date desc`,
    params: [id],
  };
}

/**
 * 정보 변경 이력 조회문을 만든다.
 * @param {string} id 사업체 ID.
 * @returns {{sql: string, params: string[]}} SQL과 매개변수.
 */
export function infoHistorySql(id) {
  return {
    sql: `
      select
        start_effective_date::varchar as start_date,
        end_effective_date::varchar as end_date,
        business_name, road_name_address, lot_number_address
      from ${from(infoHistoryPath(id))}
      where business_id = $1
      order by start_effective_date desc`,
    params: [id],
  };
}
