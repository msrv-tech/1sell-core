from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml


def load_oas(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix in {".yaml", ".yml"}:
        return yaml.safe_load(text) or {}
    return json.loads(text)


def diff_paths(prev: dict, curr: dict) -> list[str]:
    out: list[str] = []
    prev_paths = set((prev.get("paths") or {}).keys())
    curr_paths = set((curr.get("paths") or {}).keys())
    added = curr_paths - prev_paths
    removed = prev_paths - curr_paths
    for p in sorted(added):
        out.append(f"ADD path {p}")
    for p in sorted(removed):
        out.append(f"REM path {p}")
    for p in sorted(prev_paths & curr_paths):
        prev_methods = set((prev["paths"][p] or {}).keys())
        curr_methods = set((curr["paths"][p] or {}).keys())
        for m in sorted(curr_methods - prev_methods):
            out.append(f"ADD method {m.upper()} {p}")
        for m in sorted(prev_methods - curr_methods):
            out.append(f"REM method {m.upper()} {p}")
    return out


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: oas_changelog.py <prev.yaml> <curr.yaml>")
        return 2
    prev = load_oas(Path(sys.argv[1]))
    curr = load_oas(Path(sys.argv[2]))
    for line in diff_paths(prev, curr):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


