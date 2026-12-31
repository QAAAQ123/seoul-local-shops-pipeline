import { describe, expect, it } from "vitest";
import { GU, INDUSTRIES, STATES, survivalText } from "../../src/labels.js";

describe("이름표", () => {
  it("업종은 20개, 자치구는 25개다", () => {
    expect(Object.keys(INDUSTRIES)).toHaveLength(20);
    expect(Object.keys(GU)).toHaveLength(25);
  });

  it("영업과 휴업은 색이 다르다", () => {
    expect(STATES["01"].color).not.toBe(STATES["02"].color);
  });
});

describe("생존기간 문구", () => {
  it("영업·휴업은 인허가 후 지난 날로 표시한다", () => {
    expect(survivalText("01", 1234)).toBe("인허가 후 1,234일째");
    expect(survivalText("02", 10)).toBe("인허가 후 10일째");
  });

  it("폐업·말소는 생존기간으로 표시한다", () => {
    expect(survivalText("03", 40)).toBe("생존기간 40일");
    expect(survivalText("04", 0)).toBe("생존기간 0일");
  });
});
