# Read·Edit·Write·Grep·Glob·Bash 실행 전: Terraform 상태 파일(*.tfstate*) 접근과 상태 출력 명령 차단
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
tool_input = payload.get("tool_input", {})
text = "\n".join(str(tool_input[k]) for k in fields if k in tool_input)

patterns = (
    r"\.tfstate\b",  # terraform.tfstate, terraform.tfstate.backup
    r"\bterraform\b[^|;&\n]*\s(show|state\s+(pull|show))\b",  # plan·apply·state list는 허용
)
if any(re.search(p, text) for p in patterns):
    print(
        "Terraform 상태 파일 접근이 차단되었습니다. 필요하면 사용자에게 직접 실행을 요청하세요.",
        file=sys.stderr,
    )
    sys.exit(2)

sys.exit(0)
