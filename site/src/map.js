import { Map as MapLibre, Marker, NavigationControl, setWorkerUrl } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { STATES } from "./labels.js";

const STYLE_URL = "https://tiles.openfreemap.org/styles/positron";
const EMPTY_STYLE = {
  version: 8,
  sources: {},
  layers: [{ id: "background", type: "background", paint: { "background-color": "#eef0f2" } }],
};
const LAYER = "businesses";
const PAUSED = ["==", ["get", "state"], "02"];
const CLICK_MARGIN = 4; // 점을 정확히 누르지 않아도 되게 하는 여유(px)

setWorkerUrl(workerUrl);

/**
 * 배경지도 스타일을 받는다. 받지 못하면 배경 없이 점만 보이게 빈 스타일을 쓴다.
 * @returns {Promise<object>} MapLibre 스타일.
 */
async function loadStyle() {
  try {
    const res = await fetch(STYLE_URL, { signal: AbortSignal.timeout(5000) });
    return res.ok ? await res.json() : EMPTY_STYLE;
  } catch {
    return EMPTY_STYLE;
  }
}

/**
 * 지도를 만든다.
 * @param {HTMLElement} container 지도를 넣을 요소.
 * @param {(indexes: number[]) => void} onPick 누른 자리에 있는 점의 번호를 받는 함수.
 * @returns {Promise<{setPoints: Function, setIndustry: Function, select: Function}>} 지도 조작 함수.
 */
export async function createMap(container, onPick) {
  const map = new MapLibre({
    container,
    style: await loadStyle(),
    center: [126.986, 37.56],
    zoom: 10.5,
    minZoom: 9,
  });
  map.addControl(new NavigationControl({ showCompass: false }));
  const marker = new Marker({ className: "selected", color: "#1c2126" });
  map.on("movestart", () => (container.dataset.idle = "false"));
  map.on("idle", () => (container.dataset.idle = "true"));
  await map.once("style.load");

  map.on("click", ({ point: { x, y } }) => {
    if (!map.getLayer(LAYER)) return;
    const area = [
      [x - CLICK_MARGIN, y - CLICK_MARGIN],
      [x + CLICK_MARGIN, y + CLICK_MARGIN],
    ];
    const features = map.queryRenderedFeatures(area, { layers: [LAYER] });
    // 타일 경계의 점은 두 번 나올 수 있다
    const indexes = [...new Set(features.map((f) => f.properties.index))];
    if (indexes.length) onPick(indexes);
  });

  return {
    /**
     * 사업체를 점으로 표시한다.
     * @param {object[]} features GeoJSON 점 목록.
     * @returns {Promise<void>} 점이 모두 그려지면 끝난다.
     */
    async setPoints(features) {
      map.addSource(LAYER, { type: "geojson", data: { type: "FeatureCollection", features } });
      map.addLayer({
        id: LAYER,
        type: "circle",
        source: LAYER,
        layout: {
          // 수가 적은 휴업을 위에 그린다
          "circle-sort-key": ["case", PAUSED, 1, 0],
        },
        paint: {
          "circle-color": ["case", PAUSED, STATES["02"].color, STATES["01"].color],
          // 휴업은 100곳 정도라 넓게 볼 때도 보이게 크게 그린다
          "circle-radius": [
            "interpolate", ["linear"], ["zoom"],
            10, ["case", PAUSED, 3.5, 1.2],
            14, ["case", PAUSED, 5, 3],
            17, 6,
          ],
          "circle-opacity": [
            "interpolate", ["linear"], ["zoom"],
            10, ["case", PAUSED, 1, 0.5],
            14, ["case", PAUSED, 1, 0.85],
          ],
          "circle-stroke-color": "#fff",
          "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 13, 0, 15, 1],
        },
      });
      await map.once("idle");
    },

    /**
     * 고른 업종의 점만 남긴다.
     * @param {string} industry 업종 키. 빈 문자열이면 전체.
     */
    setIndustry(industry) {
      map.setFilter(LAYER, industry ? ["==", ["get", "industry"], industry] : null);
    },

    /**
     * 고른 사업체의 위치를 표시한다.
     * @param {number} x 경도.
     * @param {number} y 위도.
     * @param {boolean} move 그 위치로 이동할지 여부.
     */
    select(x, y, move) {
      marker.setLngLat([x, y]).addTo(map);
      if (move) map.jumpTo({ center: [x, y], zoom: 17 });
    },
  };
}
