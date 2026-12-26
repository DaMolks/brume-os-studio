"""Persistance SQLite et calcul des étapes d’un plan, sans exécuter de tâches."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


TASK_STATUSES = {"pending", "in_progress", "blocked", "completed", "failed", "cancelled"}
_ALLOWED_TASK_FIELDS = {
    "id",
    "title",
    "description",
    "phase",
    "priority",
    "requirement_ids",
    "dependencies",
    "subtasks",
}
_TRANSITIONS = {
    "pending": {"pending", "in_progress", "blocked", "completed", "failed", "cancelled"},
    "in_progress": {"pending", "in_progress", "blocked", "completed", "failed", "cancelled"},
    "blocked": {"pending", "in_progress", "blocked", "cancelled"},
    "completed": {"completed"},
    "failed": {"pending", "failed", "cancelled"},
    "cancelled": {"cancelled"},
}


class PlanningConflict(Exception):
    """Une clé d’idempotence est réutilisée avec un contenu différent."""


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _identifier(value: object, field: str, *, maximum: int = 200) -> str:
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or len(value) > maximum
        or any(ord(character) < 32 for character in value)
    ):
        raise ValueError(f"Identifiant invalide pour {field}.")
    return value


def _text(value: object, field: str, *, default: str = "", maximum: int = 4000) -> str:
    if value is None:
        return default
    if not isinstance(value, str):
        raise ValueError(f"Texte invalide pour {field}.")
    result = value.strip()
    if len(result) > maximum:
        raise ValueError(f"Texte trop long pour {field}.")
    return result


def _id_list(value: object, field: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"Liste invalide pour {field}.")
    result = [_identifier(item, field) for item in value]
    if len(set(result)) != len(result):
        raise ValueError(f"Identifiants répétés pour {field}.")
    return result


def _normalize_tasks(raw_tasks: object) -> list[dict]:
    if not isinstance(raw_tasks, list) or not raw_tasks:
        raise ValueError("Le plan doit contenir au moins une tâche.")

    tasks: list[dict] = []
    known_ids: set[str] = set()

    def visit(raw: object, parent_id: str | None) -> None:
        if not isinstance(raw, dict):
            raise ValueError("Chaque tâche doit être un objet valide.")
        unknown = set(raw) - _ALLOWED_TASK_FIELDS
        if unknown:
            raise ValueError(f"Champ inconnu dans une tâche : {sorted(unknown)[0]}.")

        task_id = _identifier(raw.get("id"), "tâche")
        if task_id in known_ids:
            raise ValueError(f"Identifiant de tâche répété : {task_id}.")
        known_ids.add(task_id)

        title = _text(raw.get("title"), "titre", maximum=300)
        if not title:
            raise ValueError("Le titre d’une tâche est obligatoire.")
        description = _text(raw.get("description"), "description")
        phase = _text(raw.get("phase"), "phase", default="Planification", maximum=100)
        priority = raw.get("priority", 0)
        if type(priority) is not int or not 0 <= priority <= 100:
            raise ValueError("La priorité doit être un entier entre 0 et 100.")

        subtasks = raw.get("subtasks", [])
        if not isinstance(subtasks, list):
            raise ValueError(f"Les sous-tâches de {task_id} doivent être une liste.")

        tasks.append(
            {
                "id": task_id,
                "parent_id": parent_id,
                "position": len(tasks),
                "title": title,
                "description": description,
                "phase": phase,
                "priority": priority,
                "requirement_ids": _id_list(raw.get("requirement_ids"), "exigence"),
                "dependencies": _id_list(raw.get("dependencies"), "dépendance"),
            }
        )
        for subtask in subtasks:
            visit(subtask, task_id)

    for task in raw_tasks:
        visit(task, None)

    dependencies_by_id = {task["id"]: task["dependencies"] for task in tasks}
    for task in tasks:
        for dependency in task["dependencies"]:
            if dependency not in known_ids:
                raise ValueError(f"Dépendance inconnue pour {task['id']} : {dependency}.")
            if dependency == task["id"]:
                raise ValueError(f"Une tâche ne peut pas dépendre d’elle-même : {task['id']}.")

    visiting: set[str] = set()
    visited: set[str] = set()

    def check_cycle(task_id: str) -> None:
        if task_id in visiting:
            raise ValueError("Le plan contient un cycle de dépendances.")
        if task_id in visited:
            return
        visiting.add(task_id)
        for dependency in dependencies_by_id[task_id]:
            check_cycle(dependency)
        visiting.remove(task_id)
        visited.add(task_id)

    for task in tasks:
        check_cycle(task["id"])
    return tasks


def _decode_task(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "parent_id": row["parent_id"],
        "position": row["position"],
        "title": row["title"],
        "description": row["description"],
        "phase": row["phase"],
        "priority": row["priority"],
        "requirement_ids": json.loads(row["requirement_ids_json"]),
        "dependencies": json.loads(row["dependencies_json"]),
        "status": row["status"],
        "blocker": row["blocker"],
        "result": row["result"],
        "evidence": row["evidence"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


class PlanningStore:
    """Registre local de plans; les états décrivent le suivi, jamais l’exécution."""

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _session(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._session() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS planning_plans (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    request_id TEXT NOT NULL,
                    payload_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, request_id)
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS planning_tasks (
                    plan_id TEXT NOT NULL REFERENCES planning_plans(id) ON DELETE CASCADE,
                    id TEXT NOT NULL,
                    parent_id TEXT,
                    position INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    phase TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    requirement_ids_json TEXT NOT NULL,
                    dependencies_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    blocker TEXT,
                    result TEXT,
                    evidence TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (plan_id, id),
                    FOREIGN KEY (plan_id, parent_id)
                        REFERENCES planning_tasks(plan_id, id) ON DELETE CASCADE
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS planning_task_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    plan_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    event_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    blocker TEXT,
                    result TEXT,
                    evidence TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE (plan_id, task_id, event_id),
                    FOREIGN KEY (plan_id, task_id)
                        REFERENCES planning_tasks(plan_id, id) ON DELETE CASCADE
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS planning_tasks_by_plan_order "
                "ON planning_tasks(plan_id, position)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS planning_tasks_by_plan_status "
                "ON planning_tasks(plan_id, status)"
            )

    @staticmethod
    def _load_plan(connection: sqlite3.Connection, plan_id: str) -> dict | None:
        row = connection.execute(
            "SELECT * FROM planning_plans WHERE id = ?", (plan_id,)
        ).fetchone()
        if row is None:
            return None
        task_rows = connection.execute(
            "SELECT * FROM planning_tasks WHERE plan_id = ? ORDER BY position", (plan_id,)
        ).fetchall()
        decoded = [_decode_task(task_row) for task_row in task_rows]
        by_id = {task["id"]: {**task, "subtasks": []} for task in decoded}
        roots = []
        for task in decoded:
            item = by_id[task["id"]]
            if task["parent_id"] is None:
                roots.append(item)
            else:
                by_id[task["parent_id"]]["subtasks"].append(item)
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "title": row["title"],
            "request_id": row["request_id"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "tasks": roots,
        }

    def create_plan(
        self,
        project_id: str,
        tasks: object,
        *,
        title: str = "Plan de réalisation",
        request_id: str,
        _transaction_hook: Callable[[sqlite3.Connection, dict, bool], None] | None = None,
    ) -> dict:
        project_id = _identifier(project_id, "projet")
        request_id = _identifier(request_id, "requête idempotente")
        title = _text(title, "titre du plan", maximum=300)
        if not title:
            raise ValueError("Le titre du plan est obligatoire.")
        normalized_tasks = _normalize_tasks(tasks)
        canonical_payload = json.dumps(
            {"title": title, "tasks": normalized_tasks},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        payload_digest = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
        now = _timestamp()
        plan_id = uuid.uuid4().hex

        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                """SELECT id, payload_digest FROM planning_plans
                   WHERE project_id = ? AND request_id = ?""",
                (project_id, request_id),
            ).fetchone()
            if existing is not None:
                if existing["payload_digest"] != payload_digest:
                    raise PlanningConflict(
                        "Cette requête idempotente désigne déjà un plan différent."
                    )
                plan = self._load_plan(connection, existing["id"])
                if _transaction_hook is not None:
                    _transaction_hook(connection, plan, False)
                return plan

            connection.execute(
                """INSERT INTO planning_plans (
                    id, project_id, title, request_id, payload_digest, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (plan_id, project_id, title, request_id, payload_digest, now, now),
            )
            for task in normalized_tasks:
                connection.execute(
                    """INSERT INTO planning_tasks (
                        plan_id, id, parent_id, position, title, description, phase, priority,
                        requirement_ids_json, dependencies_json, status, blocker, result, evidence,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', NULL, NULL, NULL, ?, ?)""",
                    (
                        plan_id,
                        task["id"],
                        task["parent_id"],
                        task["position"],
                        task["title"],
                        task["description"],
                        task["phase"],
                        task["priority"],
                        json.dumps(task["requirement_ids"], ensure_ascii=False),
                        json.dumps(task["dependencies"], ensure_ascii=False),
                        now,
                        now,
                    ),
                )
            plan = self._load_plan(connection, plan_id)
            if _transaction_hook is not None:
                _transaction_hook(connection, plan, True)
            return plan

    def get_plan(self, plan_id: str) -> dict | None:
        plan_id = _identifier(plan_id, "plan")
        with self._session() as connection:
            return self._load_plan(connection, plan_id)

    def list_plans(self, project_id: str) -> list[dict]:
        project_id = _identifier(project_id, "projet")
        with self._session() as connection:
            rows = connection.execute(
                """SELECT p.id, p.project_id, p.title, p.request_id, p.created_at, p.updated_at,
                          (SELECT COUNT(*) FROM planning_tasks t WHERE t.plan_id = p.id) AS task_count
                   FROM planning_plans p WHERE p.project_id = ?
                   ORDER BY p.created_at DESC, p.id""",
                (project_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_tasks(
        self,
        plan_id: str,
        *,
        phase: str | None = None,
        requirement_id: str | None = None,
        status: str | None = None,
    ) -> list[dict]:
        plan_id = _identifier(plan_id, "plan")
        if phase is not None:
            phase = _text(phase, "phase", maximum=100)
        if requirement_id is not None:
            requirement_id = _identifier(requirement_id, "exigence")
        if status is not None and (
            not isinstance(status, str) or status not in TASK_STATUSES
        ):
            raise ValueError("État de tâche invalide.")
        with self._session() as connection:
            rows = connection.execute(
                "SELECT * FROM planning_tasks WHERE plan_id = ? ORDER BY position", (plan_id,)
            ).fetchall()
        tasks = [_decode_task(row) for row in rows]
        if phase is not None:
            tasks = [task for task in tasks if task["phase"] == phase]
        if requirement_id is not None:
            tasks = [task for task in tasks if requirement_id in task["requirement_ids"]]
        if status is not None:
            tasks = [task for task in tasks if task["status"] == status]
        return tasks

    def get_parallel_stages(self, plan_id: str) -> list[list[str]] | None:
        """Retourne les vagues prêtes; ne lance ni ne réserve aucune tâche."""
        plan_id = _identifier(plan_id, "plan")
        with self._session() as connection:
            exists = connection.execute(
                "SELECT 1 FROM planning_plans WHERE id = ?", (plan_id,)
            ).fetchone()
            if exists is None:
                return None
            rows = connection.execute(
                "SELECT * FROM planning_tasks WHERE plan_id = ? ORDER BY position", (plan_id,)
            ).fetchall()
        tasks = [_decode_task(row) for row in rows]
        by_id = {task["id"]: task for task in tasks}
        pending = {task["id"] for task in tasks if task["status"] == "pending"}
        satisfied = {task["id"] for task in tasks if task["status"] == "completed"}
        stages: list[list[str]] = []

        while pending:
            ready = [
                task_id
                for task_id in pending
                if all(dependency in satisfied for dependency in by_id[task_id]["dependencies"])
            ]
            if not ready:
                break
            ready.sort(key=lambda task_id: (-by_id[task_id]["priority"], by_id[task_id]["position"]))
            stages.append(ready)
            pending.difference_update(ready)
            satisfied.update(ready)
        return stages

    def update_task_priority(self, plan_id: str, task_id: str, priority: int) -> dict | None:
        plan_id = _identifier(plan_id, "plan")
        task_id = _identifier(task_id, "tâche")
        if type(priority) is not int or not 0 <= priority <= 100:
            raise ValueError("La priorité doit être un entier entre 0 et 100.")
        now = _timestamp()
        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM planning_tasks WHERE plan_id = ? AND id = ?",
                (plan_id, task_id),
            ).fetchone()
            if row is None:
                return None
            connection.execute(
                """UPDATE planning_tasks SET priority = ?, updated_at = ?
                   WHERE plan_id = ? AND id = ?""",
                (priority, now, plan_id, task_id),
            )
            connection.execute(
                "UPDATE planning_plans SET updated_at = ? WHERE id = ?", (now, plan_id)
            )
            updated = connection.execute(
                "SELECT * FROM planning_tasks WHERE plan_id = ? AND id = ?",
                (plan_id, task_id),
            ).fetchone()
            return _decode_task(updated)

    def set_task_state(
        self,
        plan_id: str,
        task_id: str,
        status: str,
        *,
        blocker: str | None = None,
        result: str | None = None,
        evidence: str | None = None,
        event_id: str | None = None,
    ) -> dict | None:
        plan_id = _identifier(plan_id, "plan")
        task_id = _identifier(task_id, "tâche")
        if not isinstance(status, str) or status not in TASK_STATUSES:
            raise ValueError("État de tâche invalide.")
        if status == "blocked":
            blocker = _text(blocker, "motif de blocage", maximum=2000)
            if not blocker:
                raise ValueError("Un motif de blocage est obligatoire pour l’état bloqué.")
        elif blocker is not None:
            blocker = _text(blocker, "motif de blocage", maximum=2000) or None
            if blocker:
                raise ValueError("Un motif de blocage ne peut être conservé que sur une tâche bloquée.")
        result = None if result is None else _text(result, "résultat", maximum=8000)
        evidence = None if evidence is None else _text(evidence, "preuve", maximum=4000)
        event_id = uuid.uuid4().hex if event_id is None else _identifier(event_id, "événement")
        request_payload = json.dumps(
            {"status": status, "blocker": blocker, "result": result, "evidence": evidence},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM planning_tasks WHERE plan_id = ? AND id = ?",
                (plan_id, task_id),
            ).fetchone()
            if row is None:
                return None

            replay = connection.execute(
                """SELECT payload_json FROM planning_task_events
                   WHERE plan_id = ? AND task_id = ? AND event_id = ?""",
                (plan_id, task_id, event_id),
            ).fetchone()
            if replay is not None:
                if replay["payload_json"] != request_payload:
                    raise PlanningConflict(
                        "Cet événement idempotent a déjà été enregistré avec un autre contenu."
                    )
                return _decode_task(row)

            if status not in _TRANSITIONS[row["status"]]:
                raise ValueError(
                    f"Transition d’état interdite : {row['status']} → {status}."
                )
            if status == "completed":
                dependencies = json.loads(row["dependencies_json"])
                if dependencies:
                    placeholders = ",".join("?" for _ in dependencies)
                    dependency_rows = connection.execute(
                        f"""SELECT id, status FROM planning_tasks
                            WHERE plan_id = ? AND id IN ({placeholders})""",
                        (plan_id, *dependencies),
                    ).fetchall()
                    completed_ids = {
                        dependency_row["id"]
                        for dependency_row in dependency_rows
                        if dependency_row["status"] == "completed"
                    }
                    if completed_ids != set(dependencies):
                        raise ValueError("Impossible de terminer une tâche avant ses dépendances.")

            effective_result = row["result"] if result is None else result
            effective_evidence = row["evidence"] if evidence is None else evidence
            now = _timestamp()
            connection.execute(
                """UPDATE planning_tasks
                   SET status = ?, blocker = ?, result = ?, evidence = ?, updated_at = ?
                   WHERE plan_id = ? AND id = ?""",
                (status, blocker, effective_result, effective_evidence, now, plan_id, task_id),
            )
            connection.execute(
                "UPDATE planning_plans SET updated_at = ? WHERE id = ?", (now, plan_id)
            )
            connection.execute(
                """INSERT INTO planning_task_events (
                    plan_id, task_id, event_id, payload_json, status, blocker, result, evidence, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    plan_id,
                    task_id,
                    event_id,
                    request_payload,
                    status,
                    blocker,
                    effective_result,
                    effective_evidence,
                    now,
                ),
            )
            updated = connection.execute(
                "SELECT * FROM planning_tasks WHERE plan_id = ? AND id = ?",
                (plan_id, task_id),
            ).fetchone()
            return _decode_task(updated)

    def list_task_events(self, plan_id: str, task_id: str) -> list[dict]:
        plan_id = _identifier(plan_id, "plan")
        task_id = _identifier(task_id, "tâche")
        with self._session() as connection:
            rows = connection.execute(
                """SELECT event_id, status, blocker, result, evidence, created_at
                   FROM planning_task_events WHERE plan_id = ? AND task_id = ?
                   ORDER BY sequence""",
                (plan_id, task_id),
            ).fetchall()
        return [dict(row) for row in rows]
