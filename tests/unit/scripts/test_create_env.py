import os
import re
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[3]
SCRIPT = ROOT / "scripts" / "create_env.sh"

# 가짜 aws 명령: SSM 이름을 받아 "이름-value"를 출력하고, FAIL_NAME과 같은 이름이면 실패한다
FAKE_AWS = """#!/usr/bin/env bash
while [ $# -gt 0 ]; do
  if [ "$1" = "--name" ]; then name="$2"; fi
  shift
done
[ "${name##*/}" = "${FAIL_NAME:-}" ] && exit 254
case "$name" in
  /seoul-shops/prod/*) echo "${name##*/}-\\$value#1" ;;
  *) exit 1 ;;
esac
"""


@pytest.fixture
def run_script(tmp_path):
    """가짜 aws 명령으로 스크립트를 실행하는 함수를 돌려준다."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    aws = bin_dir / "aws"
    aws.write_text(FAKE_AWS)
    aws.chmod(0o755)

    def run(*args, **env):
        """스크립트를 실행하고 결과를 돌려준다."""
        path = f"{bin_dir}:{os.environ['PATH']}"
        return subprocess.run(
            ["bash", str(SCRIPT), *map(str, args)],
            env={**os.environ, "PATH": path, **env},
            capture_output=True,
            text=True,
        )

    return run


def test_writes_all_names_in_env_example(run_script, tmp_path):
    """.env.example에 있는 이름을 빠짐없이 쓴다."""
    output = tmp_path / "output"
    result = run_script(output)
    assert result.returncode == 0, result.stderr
    names = re.findall(r"^(\w+)=", output.read_text(), re.M)
    expected = re.findall(r"^(\w+)", (ROOT / ".env.example").read_text(), re.M)
    assert sorted(names) == sorted(expected)


def test_quotes_secret_values(run_script, tmp_path):
    """값의 $와 #을 Docker Compose가 바꾸지 않도록 작은따옴표로 감싼다."""
    output = tmp_path / "output"
    run_script(output)
    assert "POSTGRES_PASSWORD='POSTGRES_PASSWORD-$value#1'" in output.read_text()


def test_output_is_readable_only_by_owner(run_script, tmp_path):
    """비밀값이 든 파일은 소유자만 읽고 쓸 수 있다."""
    output = tmp_path / "output"
    run_script(output)
    assert stat.S_IMODE(output.stat().st_mode) == 0o600


def test_keeps_existing_file_when_ssm_fails(run_script, tmp_path):
    """SSM 조회가 하나라도 실패하면 오류로 끝나고 기존 파일을 그대로 둔다."""
    output = tmp_path / "output"
    output.write_text("기존 내용")
    result = run_script(output, FAIL_NAME="POSTGRES_PASSWORD")
    assert result.returncode != 0
    assert output.read_text() == "기존 내용"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bin", "output"]


def test_requires_output_path(run_script):
    """만들 파일 경로를 주지 않으면 오류로 끝난다."""
    assert run_script().returncode != 0
