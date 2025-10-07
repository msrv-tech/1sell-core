from src.core.services.inbox_worker import InboxWorker


def test_inbox_worker_success_and_retries(monkeypatch):
    # успешный обработчик
    processed = []

    def ok(payload: dict) -> None:
        processed.append(payload["id"])  # noqa: B023 - просто побочный эффект

    # падающий обработчик первые два раза
    state = {"count": 0}

    def flaky(payload: dict) -> None:
        if state["count"] < 2:
            state["count"] += 1
            raise RuntimeError("boom")
        processed.append("flaky-ok")

    w = InboxWorker({"ok": ok, "flaky": flaky})
    w.enqueue("ok", {"id": 1})
    w.enqueue("flaky", {"id": 2}, max_attempts=3)

    # первый запуск: ok выполнится, flaky упадёт
    w.run_once()
    assert 1 in processed

    # второй запуск: flaky снова упадёт
    w.run_once()
    assert processed.count("flaky-ok") == 0

    # третий запуск: flaky восстановится
    w.run_once()
    assert "flaky-ok" in processed


