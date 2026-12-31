import { describe, expect, it } from "vitest";
import {
  closedPath,
  infoHistoryPath,
  listSql,
  stateHistoryPath,
} from "../../src/queries.js";

describe("파일 경로", () => {
  it("이력은 사업체 ID 앞 2글자 폴더의 파일이다", () => {
    expect(stateHistoryPath("a3f0")).toBe("state_history/id_prefix=a3/data_0.parquet");
    expect(infoHistoryPath("a3f0")).toBe("info_history/id_prefix=a3/data_0.parquet");
  });

  it("폐업·말소 목록은 업종과 자치구 폴더의 파일이다", () => {
    expect(closedPath("clinic", "3000000")).toBe(
      "closed/industry=clinic/local_government_code=3000000/data_0.parquet",
    );
  });
});

describe("목록 조회", () => {
  it("검색어는 SQL에 넣지 않고 매개변수로 넘긴다", () => {
    const { sql, params } = listSql("map.parquet", { name: "o'k", industry: "clinic" });
    expect(sql).not.toContain("o'k");
    expect(params).toEqual(["o'k", "clinic"]);
  });

  it("업종을 고르지 않으면 업종 조건이 없다", () => {
    const { sql, params } = listSql("map.parquet", { name: "가" });
    expect(sql).not.toContain("industry =");
    expect(params).toEqual(["가"]);
  });
});
