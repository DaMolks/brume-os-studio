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
