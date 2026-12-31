// 복사한 실제 데이터(npm run data)로 빌드 결과를 확인한다
import { readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { expect, test } from "@playwright/test";

const MB = 1_000_000;
// 2026-12-29에 사업장명이 바뀌었고 같은 이름이 없는 사업체
const CHANGED = { before: "(주)커피빈코리아 여의도신영증권별관점", now: "커피서울 여의도신영증권별관점" };

/**
 * 사이트를 열고 지도의 점이 모두 표시될 때까지 기다린다.
 * @param {import("@playwright/test").Page} page 브라우저 페이지.
 */
async function openSite(page) {
  await page.goto("./");
  await expect(page.locator("#map-status")).toContainText("곳 표시", { timeout: 60_000 });
}

/**
 * 사업장명으로 찾아 상세를 연다.
 * @param {import("@playwright/test").Page} page 브라우저 페이지.
 * @param {string} name 사업장명.
 */
async function openDetail(page, name) {
  await page.getByLabel("사업장명").fill(name);
  await page.locator("#list button", { hasText: name }).first().click();
}

/**
 * 사이트에서 받은 파일의 크기를 GitHub Pages처럼 gzip한 크기로 센다. 배경지도는 빼고 센다.
 * @param {import("@playwright/test").Page} page 브라우저 페이지.
 * @returns {() => number} 지난 호출 뒤에 받은 바이트 수를 주는 함수.
 */
function countBytes(page) {
  const paths = [];
  page.on("response", (res) => {
    const [, path] = decodeURIComponent(res.url()).split("/seoul-local-shops-pipeline/");
    if (path !== undefined) paths.push(path || "index.html");
  });
  return () =>
    paths.splice(0).reduce((sum, path) => sum + gzipSync(readFileSync(`dist/${path}`)).length, 0);
}

test("사업장명으로 찾아 상세와 정보 변경 이력을 본다", async ({ page }) => {
  await openSite(page);
  await openDetail(page, CHANGED.now);
  await expect(page.locator("#detail")).toContainText("인허가 후");
  await expect(page.locator("#state-history")).toContainText("개업");
  await expect(page.locator("#info-history")).toContainText(CHANGED.now);
  await expect(page.locator("#info-history")).toContainText(CHANGED.before);
});

test("지도의 점을 누르면 그 자리의 사업체가 나온다", async ({ page }) => {
  await openSite(page);
  await openDetail(page, CHANGED.now);
  await expect(page.locator("#map")).toHaveAttribute("data-idle", "true");
  await page.getByRole("button", { name: "목록으로" }).click();
  await page.getByLabel("사업장명").fill("");
  const box = await page.locator("#map").boundingBox();
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(page.locator("#list, #detail").filter({ visible: true })).toContainText(CHANGED.now);
});

test("업종을 고르면 지도와 검색 결과가 그 업종만 남는다", async ({ page }) => {
  await openSite(page);
  const all = await page.locator("#map-status").textContent();
  await page.getByLabel("업종").selectOption("pharmacy");
  await expect(page.locator("#map-status")).not.toHaveText(all);
  await page.getByLabel("사업장명").fill("온누리");
  await expect(page.locator("#list button").first()).toContainText("온누리");
  for (const text of await page.locator("#list button small").allTextContents()) {
    expect(text).toContain("약국");
  }
});

test("따옴표가 든 검색어도 오류가 나지 않는다", async ({ page }) => {
  await openSite(page);
  await page.getByLabel("사업장명").fill("'\") 없는이름");
  await expect(page.locator("#list-status")).toHaveText("0곳");
});

test("폐업·말소는 업종과 자치구를 골라 찾는다", async ({ page }) => {
  await openSite(page);
  await page.getByRole("tab", { name: "폐업·말소" }).click();
  await expect(page.locator("#list-status")).toContainText("골라 주세요");
  await page.getByLabel("업종").selectOption("clinic");
  await page.getByLabel("자치구").selectOption("3000000");
  await page.locator("#list button").first().click();
  await expect(page.locator("#detail")).toContainText("생존기간");
  await expect(page.locator("#state-history")).toContainText(/폐업|말소/);
});

test("좌표 없는 곳은 따로 보여준다", async ({ page }) => {
  await openSite(page);
  await page.getByRole("tab", { name: "좌표 없는 곳" }).click();
  await page.locator("#list button").first().click();
  await expect(page.locator("#detail")).toContainText("인허가 후");
});

test("데이터 출처를 링크와 함께 보여준다", async ({ page }) => {
  await page.goto("./");
  const source = page.locator("#source");
  await expect(source).toBeVisible();
  for (const name of ["행정안전부", "서울 열린데이터광장", "국토교통부", "국가데이터처 SGIS"]) {
    await expect(source.getByRole("link", { name })).toHaveAttribute("href", /^https:/);
  }
});

test("안내 문구를 보여준다", async ({ page }) => {
  await openSite(page);
  await page.getByText("데이터 안내").click();
  await expect(page.locator("#notice")).toContainText("1900-01-01");
});

test("배경지도를 받지 못해도 점과 검색은 동작한다", async ({ page }) => {
  await page.route("https://tiles.openfreemap.org/**", (route) => route.abort());
  await openSite(page);
  await page.getByLabel("사업장명").fill(CHANGED.now);
  await expect(page.locator("#list button").first()).toContainText(CHANGED.now);
});

test("배경지도 말고는 다른 서버에서 받지 않는다", async ({ page }) => {
  const hosts = new Set();
  page.on("request", (req) => {
    if (req.url().startsWith("http")) hosts.add(new URL(req.url()).host);
  });
  await openSite(page);
  expect([...hosts].sort()).toEqual(["localhost:4173", "tiles.openfreemap.org"]);
});

test("받는 양이 한도를 넘지 않는다", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "크기는 브라우저와 무관해 한 번만 잰다");
  const bytes = countBytes(page);
  await openSite(page);
  const first = bytes();
  await openDetail(page, CHANGED.now);
  await expect(page.locator("#info-history")).toContainText(CHANGED.before);
  const click = bytes();
  await page.getByRole("tab", { name: "폐업·말소" }).click();
  await page.getByLabel("사업장명").fill("");
  await page.getByLabel("업종").selectOption("general_restaurant");
  await page.getByLabel("자치구").selectOption("3220000");
  await expect(page.locator("#list button").first()).toBeVisible();
  const search = bytes();
  console.log("받은 양(byte)", { first, click, search });
  expect(first).toBeGreaterThan(16 * MB); // DuckDB-WASM과 지도 파일이 모두 세어졌는지 확인
  expect(first).toBeLessThan(18 * MB);
  expect(click).toBeLessThan(1 * MB);
  expect(search).toBeLessThan(10 * MB);
});
