from pathlib import Path
import textwrap
import subprocess
import sys


def write(tmp: Path, name: str, content: str) -> Path:
    p = tmp / name
    p.write_text(textwrap.dedent(content).strip() + "\n", encoding="utf-8")
    return p


def test_oas_changelog_basic(tmp_path: Path):
    prev = write(
        tmp_path,
        "prev.yaml",
        """
        openapi: 3.1.0
        paths:
          /a:
            get: {}
        """,
    )
    curr = write(
        tmp_path,
        "curr.yaml",
        """
        openapi: 3.1.0
        paths:
          /a:
            get: {}
            post: {}
          /b:
            get: {}
        """,
    )
    out = subprocess.check_output([
        sys.executable,
        str(Path("scripts/oas_changelog.py")),
        str(prev),
        str(curr),
    ], text=True)
    lines = set(out.strip().splitlines())
    assert "ADD method POST /a" in lines
    assert "ADD path /b" in lines


