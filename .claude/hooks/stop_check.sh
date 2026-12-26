#!/usr/bin/env bash
# 응답 종료 시 ruff·pytest 실행. 설치되지 않은 도구는 건너뛴다.
# 실패하면 exit 2로 종료를 막고 결과를 Claude에게 전달한다.

# 이미 이 훅 때문에 이어서 작업 중이면 반복하지 않는다
grep -q '"stop_hook_active": *true' && exit 0

cd "$CLAUDE_PROJECT_DIR" || exit 0

has() { uv run --no-sync "$1" --version >/dev/null 2>&1; }

if has ruff; then
  out=$(uv run --no-sync ruff check -q 2>&1) || { echo "$out" | tail -30 >&2; exit 2; }
fi

if has pytest; then
  # MinIO가 꺼져 있으면 integration 테스트는 건너뛴다
  marker=()
  curl -sf -m 2 http://localhost:9000/minio/health/live >/dev/null || marker=(-m "not integration")
  out=$(uv run --no-sync pytest -q "${marker[@]}" 2>&1)
  rc=$?
  # 5: 수집된 테스트 없음
  if [ $rc -ne 0 ] && [ $rc -ne 5 ]; then echo "$out" | tail -30 >&2; exit 2; fi
fi

exit 0
