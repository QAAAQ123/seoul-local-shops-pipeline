import * as duckdb from "@duckdb/duckdb-wasm";
import wasmUrl from "@duckdb/duckdb-wasm/dist/duckdb-eh.wasm?url";
import workerUrl from "@duckdb/duckdb-wasm/dist/duckdb-browser-eh.worker.js?url";

const files = new Map();
let connection;

/**
 * DuckDB-WASM을 시작한다. 여러 번 불러도 한 번만 시작한다.
 * @returns {Promise<{db: duckdb.AsyncDuckDB, conn: duckdb.AsyncDuckDBConnection}>} DB와 연결.
 */
export function startDb() {
  connection ??= (async () => {
    const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), new Worker(workerUrl));
    await db.instantiate(wasmUrl);
    const conn = await db.connect();
    // Parquet 확장을 외부 서버가 아니라 사이트에서 받는다 (npm run extension)
    const repository = new URL(`${import.meta.env.BASE_URL}duckdb`, location.href);
    await conn.query(`set custom_extension_repository = '${repository}'`);
    return { db, conn };
  })();
  return connection;
}

/**
 * Parquet 파일을 통째로 받아 DuckDB에 등록한다. 한 번 받은 파일은 다시 받지 않는다.
 * 부분 읽기는 Firefox에서 실패해 쓰지 않는다.
 * @param {string} path data 폴더 안의 파일 경로.
 * @returns {Promise<boolean>} 파일이 없으면(404) false.
 */
export function loadFile(path) {
  if (!files.has(path)) {
    const job = (async () => {
      const [{ db }, res] = await Promise.all([
        startDb(),
        fetch(`${import.meta.env.BASE_URL}data/${path}`),
      ]);
      if (res.status === 404) return false;
      if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
      await db.registerFileBuffer(path, new Uint8Array(await res.arrayBuffer()));
      return true;
    })();
    job.catch(() => files.delete(path)); // 실패하면 다음에 다시 받는다
    files.set(path, job);
  }
  return files.get(path);
}

/**
 * SQL을 실행한다. 값은 매개변수로만 넘긴다.
 * @param {string} sql 실행할 SQL.
 * @param {string[]} params 매개변수.
 * @returns {Promise<import("apache-arrow").Table>} 조회 결과.
 */
export async function query(sql, params = []) {
  const { conn } = await startDb();
  const statement = await conn.prepare(sql);
  try {
    return await statement.query(...params);
  } finally {
    await statement.close();
  }
}
