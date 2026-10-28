#!/usr/bin/env python3
"""Печатает следующую разблокированную задачу из plan/backlog.yaml.

Агенту не нужно угадывать порядок: он берёт то, что вывела эта команда.

    python3 scripts/next_task.py           # следующая задача
    python3 scripts/next_task.py --id A-05 # карточка конкретной задачи
    python3 scripts/next_task.py --all     # все разблокированные
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "plan" / "backlog.yaml"

MILESTONE_ORDER = {"M1": 1, "M2": 2, "M3": 3, "M4": 4, "M5": 5}


def load() -> dict:
    return yaml.safe_load(SRC.read_text(encoding="utf-8"))


def render(task: dict, status: dict[str, str]) -> str:
    deps = task.get("depends_on") or []
    dep_lines = ", ".join(f"{d} ({status.get(d, '?')})" for d in deps) or "—"
    scope = (task.get("scope") or {}).get("files") or []
    acceptance = task.get("acceptance") or []
    out_of_scope = task.get("out_of_scope") or []

    lines = [
        f"{task['id']} — {task['title']}",
        f"  этап:      {task.get('milestone', '—')}",
        f"  зависит:   {dep_lines}",
        "  приёмка:",
        *(f"    - {a}" for a in acceptance),
        f"  файлы:     {', '.join(scope) if scope else '—'}",
    ]
    if out_of_scope:
        lines.append(f"  не делать: {', '.join(out_of_scope)}")
    return "\n".join(lines)


def main() -> int:
    data = load()
    tasks = data["tasks"]
    status = {t["id"]: t.get("status", "todo") for t in tasks}

    if "--id" in sys.argv:
        wanted = sys.argv[sys.argv.index("--id") + 1]
        match = [t for t in tasks if t["id"] == wanted]
        if not match:
            print(f"нет задачи {wanted}", file=sys.stderr)
            return 1
        print(render(match[0], status))
        return 0

    ready = [
        t
        for t in tasks
        if status[t["id"]] != "done"
        and all(status.get(d) == "done" for d in (t.get("depends_on") or []))
    ]
    ready.sort(key=lambda t: (MILESTONE_ORDER.get(t.get("milestone", "M5"), 9), t["id"]))

    done_count = sum(1 for v in status.values() if v == "done")
    print(f"закрыто {done_count} из {len(tasks)}\n")

    if not ready:
        print("разблокированных задач нет — проверь зависимости или обнови бэклог")
        return 1

    if "--all" in sys.argv:
        for task in ready:
            print(render(task, status))
            print()
        return 0

    print(render(ready[0], status))
    return 0


if __name__ == "__main__":
    sys.exit(main())
