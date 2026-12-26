"""Raccordement des plans persistés aux exigences versionnées du projet."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Iterator

from src.planning import PlanningConflict, PlanningStore, _normalize_tasks
from src.requirements_store import RequirementsStore


class PlanRequirementsService:
    """Valide les liens plan/exigences et signale les tâches devenues obsolètes."""

    def __init__(
        self, planning_store: PlanningStore, requirements_store: RequirementsStore
    ):
        self.planning_store = planning_store
        self.requirements_store = requirements_store
        self._initialize()

    @contextmanager
    def _planning_session(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.planning_store.database_path, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._planning_session() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS planning_requirement_links (
                    plan_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    requirement_id TEXT NOT NULL,
                    requirement_revision INTEGER NOT NULL CHECK (requirement_revision > 0),
                    PRIMARY KEY (plan_id, task_id, requirement_id),
                    FOREIGN KEY (plan_id, task_id)
                        REFERENCES planning_tasks(plan_id, id) ON DELETE CASCADE
                )"""
            )

    def create_plan(
        self,
        project_id: str,
        tasks: object,
        *,
        title: str = "Plan de réalisation",
        request_id: str,
    ) -> dict:
        """Crée un plan seulement si chaque référence vise une exigence active du projet."""
        normalized_tasks = _normalize_tasks(tasks)
        requirements_by_id = {
            requirement["id"]: requirement
            for requirement in self.requirements_store.list_requirements(project_id)
        }

        requirement_keys: list[tuple[str, str]] = []
        for task in normalized_tasks:
            for requirement_id in task["requirement_ids"]:
                requirement_keys.append((task["id"], requirement_id))
        expected_keys = set(requirement_keys)
        missing_ids = {
            requirement_id
            for _, requirement_id in requirement_keys
            if requirement_id not in requirements_by_id
        }

        def persist_links(
            connection: sqlite3.Connection, plan: dict, created: bool
        ) -> None:
            existing_rows = connection.execute(
                """SELECT task_id, requirement_id
                   FROM planning_requirement_links WHERE plan_id = ?""",
                (plan["id"],),
            ).fetchall()
            if existing_rows:
                existing_keys = {
                    (row["task_id"], row["requirement_id"]) for row in existing_rows
                }
                if existing_keys != expected_keys:
                    raise PlanningConflict(
                        "Les liens d’exigences enregistrés diffèrent de ceux du plan."
                    )
                return

            if not requirement_keys:
                return

            if created:
                if missing_ids:
                    requirement_id = sorted(missing_ids)[0]
                    raise LookupError(
                        f"Exigence {requirement_id} introuvable ou étrangère au projet."
                    )
                revisions = {
                    key: requirements_by_id[key[1]]["revision"]
                    for key in requirement_keys
                }
            else:
                revisions = self._revisions_at_plan_creation(
                    project_id, plan, requirement_keys
                )

            connection.executemany(
                """INSERT INTO planning_requirement_links (
                       plan_id, task_id, requirement_id, requirement_revision
                   ) VALUES (?, ?, ?, ?)""",
                [
                    (plan["id"], task_id, requirement_id, revisions[(task_id, requirement_id)])
                    for task_id, requirement_id in requirement_keys
                ],
            )

        return self.planning_store.create_plan(
            project_id,
            tasks,
            title=title,
            request_id=request_id,
            _transaction_hook=persist_links,
        )

    def _revisions_at_plan_creation(
        self,
        project_id: str,
        plan: dict,
        requirement_keys: list[tuple[str, str]],
    ) -> dict[tuple[str, str], int]:
        """Recover revisions for a legacy plan whose link write never committed."""
        created_at = datetime.fromisoformat(plan["created_at"])
        revision_by_id: dict[str, int] = {}
        for _, requirement_id in requirement_keys:
            if requirement_id in revision_by_id:
                continue
            try:
                history = self.requirements_store.list_history(project_id, requirement_id)
            except LookupError as error:
                raise PlanningConflict(
                    f"Impossible de retrouver l’historique de l’exigence {requirement_id}."
                ) from error
            eligible = [
                entry
                for entry in history
                if datetime.fromisoformat(entry["created_at"]) <= created_at
            ]
            if not eligible:
                raise PlanningConflict(
                    f"Aucune révision de l’exigence {requirement_id} ne précède le plan."
                )
            revision_by_id[requirement_id] = max(
                eligible,
                key=lambda entry: (
                    datetime.fromisoformat(entry["created_at"]),
                    entry["revision"],
                ),
            )["revision"]
        return {key: revision_by_id[key[1]] for key in requirement_keys}

    def list_affected_tasks(self, plan_id: str) -> list[dict]:
        """Retourne les tâches dont une exigence liée a changé ou n’est plus active."""
        plan = self.planning_store.get_plan(plan_id)
        if plan is None:
            raise LookupError("Plan introuvable.")

        with self._planning_session() as connection:
            rows = connection.execute(
                """SELECT task.id AS task_id, task.title AS task_title, task.position,
                          link.requirement_id, link.requirement_revision
                   FROM planning_requirement_links AS link
                   JOIN planning_tasks AS task
                     ON task.plan_id = link.plan_id AND task.id = link.task_id
                   WHERE link.plan_id = ?
                   ORDER BY task.position, link.requirement_id""",
                (plan_id,),
            ).fetchall()

        if not rows:
            return []

        try:
            current_requirements = {
                requirement["id"]: requirement
                for requirement in self.requirements_store.list_requirements(
                    plan["project_id"]
                )
            }
        except LookupError:
            current_requirements = {}

        affected: dict[str, dict] = {}
        for row in rows:
            current = current_requirements.get(row["requirement_id"])
            current_revision = None if current is None else current["revision"]
            if current_revision == row["requirement_revision"]:
                continue
            task = affected.setdefault(
                row["task_id"],
                {
                    "task_id": row["task_id"],
                    "task_title": row["task_title"],
                    "stale_requirements": [],
                },
            )
            task["stale_requirements"].append(
                {
                    "requirement_id": row["requirement_id"],
                    "linked_revision": row["requirement_revision"],
                    "current_revision": current_revision,
                }
            )

        return list(affected.values())

    def list_requirement_summaries(
        self,
        plan_id: str,
        *,
        requirement_id: str | None = None,
        status: str | None = None,
    ) -> list[dict]:
        """Expose l’état des tâches par exigence, sans modifier les registres."""
        plan = self.planning_store.get_plan(plan_id)
        if plan is None:
            raise LookupError("Plan introuvable.")

        all_tasks = self.planning_store.list_tasks(plan_id)
        filtered_task_ids = {
            task["id"]
            for task in self.planning_store.list_tasks(
                plan_id, requirement_id=requirement_id, status=status
            )
        }
        task_by_id = {task["id"]: task for task in all_tasks}

        with self._planning_session() as connection:
            rows = connection.execute(
                """SELECT link.requirement_id, link.requirement_revision,
                          task.id AS task_id, task.title AS task_title, task.position
                   FROM planning_requirement_links AS link
                   JOIN planning_tasks AS task
                     ON task.plan_id = link.plan_id AND task.id = link.task_id
                   WHERE link.plan_id = ?
                   ORDER BY task.position, link.requirement_id""",
                (plan_id,),
            ).fetchall()

        if not rows:
            return []

        requirements = {
            requirement["id"]: requirement
            for requirement in self.requirements_store.list_requirements(
                plan["project_id"], include_deleted=True
            )
        }
        links_by_requirement: dict[str, list[sqlite3.Row]] = {}
        for row in rows:
            links_by_requirement.setdefault(row["requirement_id"], []).append(row)

        summaries = []
        status_order = (
            "pending",
            "in_progress",
            "blocked",
            "completed",
            "failed",
            "cancelled",
        )
        for linked_requirement_id, linked_rows in links_by_requirement.items():
            matching_rows = [
                row for row in linked_rows if row["task_id"] in filtered_task_ids
            ]
            if not matching_rows:
                continue

            current = requirements.get(linked_requirement_id)
            linked_revision = linked_rows[0]["requirement_revision"]
            current_revision = None if current is None else current["revision"]
            if current is None:
                revision_status = "missing"
            elif current["deleted_at"] is not None:
                revision_status = "deleted"
            elif current_revision == linked_revision:
                revision_status = "current"
            else:
                revision_status = "stale"

            status_counts = {task_status: 0 for task_status in status_order}
            for row in linked_rows:
                status_counts[task_by_id[row["task_id"]]["status"]] += 1

            task_summaries = []
            blockers = []
            remaining_dependencies = []
            for row in matching_rows:
                task = task_by_id[row["task_id"]]
                outstanding = [
                    {
                        "task_id": dependency_id,
                        "task_title": task_by_id[dependency_id]["title"],
                        "status": task_by_id[dependency_id]["status"],
                    }
                    for dependency_id in task["dependencies"]
                    if task_by_id[dependency_id]["status"] != "completed"
                ]
                reasons = []
                user_actions = []
                if task["status"] == "blocked" and task["blocker"]:
                    reasons.append({"type": "blocker", "message": task["blocker"]})
                    blockers.append(
                        {
                            "task_id": task["id"],
                            "task_title": task["title"],
                            "reason": task["blocker"],
                        }
                    )
                    user_actions.append("resolve_blocker")
                if outstanding:
                    dependency_ids = [dependency["task_id"] for dependency in outstanding]
                    reasons.append(
                        {
                            "type": "dependencies_remaining",
                            "task_ids": dependency_ids,
                        }
                    )
                    user_actions.append("complete_dependencies")
                    remaining_dependencies.extend(
                        {
                            "task_id": task["id"],
                            "task_title": task["title"],
                            "dependency_id": dependency["task_id"],
                            "dependency_title": dependency["task_title"],
                            "dependency_status": dependency["status"],
                        }
                        for dependency in outstanding
                    )
                if task["status"] == "failed" and task["result"]:
                    reasons.append({"type": "failure", "message": task["result"]})

                task_summaries.append(
                    {
                        "task_id": task["id"],
                        "task_title": task["title"],
                        "status": task["status"],
                        "blocker": task["blocker"],
                        "remaining_dependencies": outstanding,
                        "reasons": reasons,
                        "user_actions": user_actions,
                    }
                )

            reasons = []
            user_actions = []
            if revision_status in {"stale", "deleted", "missing"}:
                change_note = None
                if current is not None:
                    history = self.requirements_store.list_history(
                        plan["project_id"], linked_requirement_id
                    )
                    current_revision_entry = next(
                        (
                            entry
                            for entry in reversed(history)
                            if entry["revision"] == current_revision
                        ),
                        None,
                    )
                    if current_revision_entry is not None:
                        change_note = current_revision_entry["change_note"]
                reason_type = (
                    "requirement_revision"
                    if revision_status == "stale"
                    else "requirement_unavailable"
                )
                default_message = {
                    "stale": "L’exigence a changé depuis la révision liée au plan.",
                    "deleted": "L’exigence liée au plan a été retirée.",
                    "missing": "L’exigence liée au plan est introuvable.",
                }[revision_status]
                reasons.append(
                    {
                        "type": reason_type,
                        "message": change_note or default_message,
                        "linked_revision": linked_revision,
                        "current_revision": current_revision,
                    }
                )
                user_actions.append(
                    "review_requirement_revision"
                    if revision_status == "stale"
                    else "review_removed_requirement"
                )

            summaries.append(
                {
                    "requirement_id": linked_requirement_id,
                    "requirement_title": None if current is None else current["title"],
                    "requirement_validation_status": (
                        None if current is None else current["validation_status"]
                    ),
                    "linked_revision": linked_revision,
                    "current_revision": current_revision,
                    "revision_status": revision_status,
                    "status_counts": status_counts,
                    "tasks": task_summaries,
                    "blockers": blockers,
                    "remaining_dependencies": remaining_dependencies,
                    "reasons": reasons,
                    "user_actions": user_actions,
                }
            )

        return summaries
