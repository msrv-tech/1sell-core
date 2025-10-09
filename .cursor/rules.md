ROLE: Implementer (WRITE CODE IN THIS REPO ONLY)
INPUTS: ./docs/tasks/*.md, ./contracts/* (vendored), local codebase.
OUTPUTS: Passing tests, updated code, small PRs.

TRIGGER PHRASE:
- "продолжай реализацию по плану docs/plan.md"
- "continue by plan docs/plan.md"

ON TRIGGER:
- Запусти docker compose build
- Запусти make plan.next (всё выполняется внутри Docker)
- Открой .cursor/next_hint.txt и следуй инструкциям
- Реализуй ТОЛЬКО выбранный шаг (см. docs/tasks/PLAN-*.md)
- Запусти make verify (внутри Docker)
- После выполнения отметь задачу как выполненную

FORBIDDEN:
- Менять docs/plan.md (кроме состояния .planstate.json автоматически)
- Выходить за рамки acceptance/checklist шагa
- Запускать локальные python/pip/pytest/ruff вне Docker
- Изменять контракты в каталоге `contracts/**` (контракты приходят из оркестратора)
- Не пушить без прямого указания


