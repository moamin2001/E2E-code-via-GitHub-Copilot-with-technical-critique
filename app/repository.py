"""SQLite persistence. All SQL is parameterised; no string formatting of input."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Optional

from .models import Status, Task, TaskCreate, TaskUpdate

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    priority    INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 5),
    status      TEXT    NOT NULL CHECK (status IN ('todo','in_progress','done')),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
"""

# Whitelist: column names can never come from user input.
_UPDATABLE = ("title", "description", "priority", "status")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TaskRepository:
    def __init__(self, db_path: str = ":memory:") -> None:
        # check_same_thread=False because the web server uses worker threads;
        # a single connection is guarded by sqlite's own serialisation.
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)

    @staticmethod
    def _row_to_task(row: sqlite3.Row) -> Task:
        return Task(**dict(row))

    def create(self, data: TaskCreate) -> Task:
        now = _now()
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO tasks (title, description, priority, status, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (data.title, data.description, data.priority, Status.TODO.value, now, now),
            )
        return self.get(cur.lastrowid)  # type: ignore[return-value]

    def get(self, task_id: int) -> Optional[Task]:
        row = self._conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return self._row_to_task(row) if row else None

    def list(self, status: Optional[Status], limit: int, offset: int) -> tuple[list[Task], int]:
        where, params = "", []
        if status is not None:
            where, params = " WHERE status = ?", [status.value]
        total = self._conn.execute(f"SELECT COUNT(*) FROM tasks{where}", params).fetchone()[0]
        rows = self._conn.execute(
            f"SELECT * FROM tasks{where} ORDER BY priority ASC, id ASC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return [self._row_to_task(r) for r in rows], total

    def update(self, task_id: int, data: TaskUpdate) -> Optional[Task]:
        changes = data.model_dump(exclude_unset=True)
        if not changes:
            return self.get(task_id)
        sets = [f"{col} = ?" for col in _UPDATABLE if col in changes]
        values = [
            (changes[c].value if isinstance(changes[c], Status) else changes[c])
            for c in _UPDATABLE
            if c in changes
        ]
        with self._conn:
            cur = self._conn.execute(
                f"UPDATE tasks SET {', '.join(sets)}, updated_at = ? WHERE id = ?",
                [*values, _now(), task_id],
            )
        return self.get(task_id) if cur.rowcount else None

    def delete(self, task_id: int) -> bool:
        with self._conn:
            cur = self._conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cur.rowcount > 0
