#!/usr/bin/env python3
import json
import pathlib
import re
import sys
from typing import Dict, List
import textwrap

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "plan.md"
STATE = ROOT / "docs" / ".planstate.json"
TASKS_DIR = ROOT / "docs" / "tasks"

STEP_RE = re.compile(r"```yaml\s*step:\s*(.*?)```", re.S)

def load_steps() -> List[Dict]:
    txt = PLAN.read_text(encoding="utf-8")
    blocks = STEP_RE.findall(txt)
    steps = []
    import yaml
    for b in blocks:
        # Нормализуем отступы: убираем все ведущие пробелы и заново отступаем двумя пробелами
        lines = []
        for line in b.splitlines():
            if not line.strip():
                continue
            lines.append("  " + line.lstrip())
        normalized = "\n".join(lines) + "\n"
        data = yaml.safe_load("step:\n" + normalized)
        steps.append(data["step"])
    return steps

def load_state() -> Dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"completed": [], "in_progress": [], "skipped": []}

def save_state(state: Dict):
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

def is_step_done(step: Dict, state: Dict) -> bool:
    if step["id"] in state["completed"]:
        return True
    for p in step.get("produces", []):
        if not (ROOT / p).exists():
            return False
    return False

def deps_satisfied(step: Dict, state: Dict) -> bool:
    return all(d in state["completed"] for d in step.get("depends_on", []))

def pick_next(steps: List[Dict], state: Dict) -> Dict | None:
    for st in steps:
        if st["id"] in state["completed"]:
            continue
        if deps_satisfied(st, state):
            return st
    return None

def write_task_md(step: Dict):
    TASKS_DIR.mkdir(parents=True, exist_ok=True)
    path = TASKS_DIR / f"{step['id']}.md"
    acceptance = "\n".join(f"- {a}" for a in step.get("acceptance", []))
    contracts = "\n".join(f"- {c}" for c in step.get("contracts", []))
    checklist = "\n".join(f"- [ ] {c}" for c in step.get("checklist", []))
    body = f"""---
id: {step['id']}
title: {step.get('title','')}
repo: repo-a
type: feature
priority: P2
size: S
contracts:
{contracts if contracts else "-"}
acceptance:
{acceptance if acceptance else "-"}
produces:
{chr(10).join(f"- {p}" for p in step.get("produces", [])) if step.get("produces") else "-"}
---

## План выполнения
{checklist if checklist else "-"}
"""
    path.write_text(body, encoding="utf-8")
    return path

def main():
    steps = load_steps()
    state = load_state()

    for st in steps:
        if is_step_done(st, state) and st["id"] not in state["completed"]:
            state["completed"].append(st["id"])

    nxt = pick_next(steps, state)
    if not nxt:
        print("Нет доступных шагов: либо всё сделано, либо зависимостей не хватает.")
        sys.exit(0)

    task_path = write_task_md(nxt)
    if nxt["id"] not in state["in_progress"]:
        state["in_progress"].append(nxt["id"])
    save_state(state)

    print(f"NEXT STEP: {nxt['id']} — {nxt.get('title','')}")
    print(f"Task file: {task_path}")

    hint = f"""
Открой {task_path.relative_to(ROOT)} и выполни чеклист.
Не выходи за рамки acceptance. После правок запусти: make verify
"""
    (ROOT / ".cursor").mkdir(exist_ok=True)
    (ROOT / ".cursor" / "next_hint.txt").write_text(hint, encoding="utf-8")
    print(hint)

if __name__ == "__main__":
    main()


