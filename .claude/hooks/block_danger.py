# Bash 실행 전: rm -rf/-fr, git push --force/-f, git reset --hard, DROP TABLE/SCHEMA/DATABASE 차단
import json
import re
import sys

try:
    payload = json.load(sys.stdin)
except Exception:
    print("훅 입력 파싱 실패로 실행을 차단합니다.", file=sys.stderr)
    sys.exit(2)

command = payload.get("tool_input", {}).get("command", "")

patterns = (
    r"\brm\s+-[a-zA-Z]*(rf|fr)",
    r"\bgit\s+push\b.*\s(--force|-f)\b",
    r"\bgit\s+reset\s+--hard\b",
    r"\bDROP\s+(TABLE|SCHEMA|DATABASE)\b",
)
if any(re.search(p, command, re.IGNORECASE) for p in patterns):
    print(
        "위험한 명령어가 감지되어 차단했습니다. 필요하면 사용자에게 직접 실행을 요청하세요.",
        file=sys.stderr,
    )
    sys.exit(2)

sys.exit(0)
