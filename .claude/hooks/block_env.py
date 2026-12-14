# Read·Edit·Write·Grep·Glob·Bash 실행 전: .env* 파일 접근 차단 (.env.example 허용, 경로·명령만 검사)
import json
import re
import sys

try:
    payload = json.load(sys.stdin)
except Exception:
    print("훅 입력 파싱 실패로 실행을 차단합니다.", file=sys.stderr)
    sys.exit(2)

# 경로·명령 필드만 검사 (Write·Edit 본문은 검사하지 않음)
fields = ("file_path", "path", "pattern", "glob", "command")
tool_input = json.dumps(
    {k: v for k, v in payload.get("tool_input", {}).items() if k in fields},
    ensure_ascii=False,
)

# .env 또는 .env.local, .env.production 등 패턴 감지 (.env.example은 허용)
cleaned = re.sub(r"\.env\.example\b", "", tool_input)
if re.search(r"(^|[\s/\"'=:])\.env(\.[A-Za-z0-9_-]+)?\b", cleaned):
    print(
        "보안 정책에 따라 .env 파일 접근 및 수정이 차단되었습니다. 대신 .env.example을 참조하세요.",
        file=sys.stderr,
    )
    sys.exit(2)

sys.exit(0)
