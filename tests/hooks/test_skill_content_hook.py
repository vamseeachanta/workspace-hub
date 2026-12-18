"""The skill-content hook must emit valid JSON whatever the scanner prints (#2783)."""
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".claude/hooks/skill-content-pretooluse.sh"
BASH = os.environ.get("TEST_BASH") or shutil.which("bash")


def test_scanner_output_with_quotes_and_newlines_stays_valid_json(tmp_path):
    hooks = tmp_path / ".claude/hooks"
    hooks.mkdir(parents=True)
    shutil.copy(HOOK, hooks / HOOK.name)
    scanner = hooks / "check-skill-content.sh"
    scanner.write_bytes(b"""printf '%s\\n' 'found "quoted" text' 'back\\slash'\nexit 1\n""")
    skill = tmp_path / ".claude/skills/demo/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("demo", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    event = {"tool_name": "Read", "tool_input": {"file_path": skill.as_posix()}}
    result = subprocess.run(
        [BASH, str(hooks / HOOK.name)], input=json.dumps(event), cwd=tmp_path,
        capture_output=True, text=True, encoding="utf-8", check=True,
    )

    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == "PreToolUse"
    assert 'found "quoted" text\nback\\slash' in output["additionalContext"]
