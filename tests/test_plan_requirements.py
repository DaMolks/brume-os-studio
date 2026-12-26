import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.plan_requirements import PlanRequirementsService
from src.planning import PlanningStore
from src.requirements_store import RequirementsStore
from src.server import ProjectStore


PROJECT = {
    "name": "Projet temporaire",
    "mission": "Vérifier le lien entre le plan et les exigences.",
    "base_distribution": "arch",
    "cpu_targets": ["intel_amd"],
    "boot_modes": ["uefi"],
    "requirements": [
        {
            "title": "Démarrage",
            "priority": "mandatory",
            "acceptance": "La session graphique démarre.",
        }
    ],
}


def requirement(title):
    return {
        "title": title,
        "category": "Démarrage",
        "description": "Le comportement doit rester vérifiable.",
        "priority": "mandatory",
        "acceptance_criteria": ["Le résultat attendu est observable."],
    }


class PlanRequirementsServiceTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        root = Path(temporary_directory.name)
        self.requirements_database_path = root / "requirements.sqlite3"
        self.planning_database_path = root / "planning.sqlite3"

        self.project_store = ProjectStore(self.requirements_database_path)
        self.project = self.project_store.create_project(PROJECT)
        self.other_project = self.project_store.create_project(
            {**PROJECT, "name": "Autre projet"}
        )
        self.requirements_store = RequirementsStore(self.requirements_database_path)
        self.planning_store = PlanningStore(self.planning_database_path)
        self.service = PlanRequirementsService(
            self.planning_store, self.requirements_store
        )

    def test_links_nested_tasks_to_real_requirements_and_reports_stale_revisions_after_reopen(self):
        first = self.requirements_store.create_requirement(
            self.project["id"], requirement("Session graphique")
        )
        second = self.requirements_store.create_requirement(
            self.project["id"], requirement("Clavier opérationnel")
        )
        plan = self.service.create_plan(
            self.project["id"],
            [
                {
                    "id": "desktop",
                    "title": "Vérifier la session",
                    "requirement_ids": [first["id"]],
                    "subtasks": [
                        {
                            "id": "keyboard",
                            "title": "Vérifier le clavier",
                            "requirement_ids": [second["id"]],
                        }
                    ],
                },
                {"id": "independent", "title": "Tâche sans exigence"},
            ],
            request_id="linked-plan-v1",
        )
        self.requirements_store.update_requirement(
            self.project["id"],
            first["id"],
            requirement("Session graphique révisée"),
            expected_revision=first["revision"],
        )

        reopened_planning = PlanningStore(self.planning_database_path)
        reopened_requirements = RequirementsStore(self.requirements_database_path)
        reopened_service = PlanRequirementsService(
            reopened_planning, reopened_requirements
        )

        affected = reopened_service.list_affected_tasks(plan["id"])

        self.assertEqual(
            affected,
            [
                {
                    "task_id": "desktop",
                    "task_title": "Vérifier la session",
                    "stale_requirements": [
                        {
                            "requirement_id": first["id"],
                            "linked_revision": first["revision"],
                            "current_revision": first["revision"] + 1,
                        }
                    ],
                }
            ],
        )
        self.assertEqual(
            [task["status"] for task in reopened_planning.list_tasks(plan["id"])],
            ["pending", "pending", "pending"],
        )
        self.assertTrue(
            all(
                reopened_planning.list_task_events(plan["id"], task_id) == []
                for task_id in ("desktop", "keyboard", "independent")
            )
        )

    def test_rejects_missing_and_foreign_requirements_before_persisting_a_plan(self):
        foreign = self.requirements_store.create_requirement(
            self.other_project["id"], requirement("Exigence étrangère")
        )

        for index, requirement_id in enumerate(("REQ-ABSENTE", foreign["id"])):
            with self.subTest(requirement_id=requirement_id):
                with self.assertRaisesRegex(LookupError, "(?i)exigence"):
                    self.service.create_plan(
                        self.project["id"],
                        [
                            {
                                "id": "task",
                                "title": "Tâche avec référence invalide",
                                "requirement_ids": [requirement_id],
                            }
                        ],
                        request_id=f"invalid-link-{index}",
                    )

        self.assertEqual(self.planning_store.list_plans(self.project["id"]), [])

    def test_link_write_failure_rolls_back_plan_and_tasks(self):
        linked = self.requirements_store.create_requirement(
            self.project["id"], requirement("Exigence à lier")
        )
        connection = sqlite3.connect(self.planning_database_path)
        try:
            connection.execute(
                """CREATE TRIGGER reject_requirement_link
                   BEFORE INSERT ON planning_requirement_links
                   BEGIN SELECT RAISE(ABORT, 'injected link failure'); END"""
            )
        finally:
            connection.close()

        with self.assertRaisesRegex(sqlite3.IntegrityError, "injected link failure"):
            self.service.create_plan(
                self.project["id"],
                [
                    {
                        "id": "task",
                        "title": "Tâche liée",
                        "requirement_ids": [linked["id"]],
                    }
                ],
                request_id="atomic-link-write-v1",
            )

        self.assertEqual(self.planning_store.list_plans(self.project["id"]), [])

    def test_replay_of_unlinked_existing_plan_recovers_revision_at_plan_creation(self):
        linked = self.requirements_store.create_requirement(
            self.project["id"], requirement("Exigence initiale")
        )
        task = {
            "id": "task",
            "title": "Tâche liée",
            "requirement_ids": [linked["id"]],
        }
        existing = self.planning_store.create_plan(
            self.project["id"], [task], request_id="recover-link-v1"
        )
        updated = self.requirements_store.update_requirement(
            self.project["id"],
            linked["id"],
            requirement("Exigence révisée"),
            expected_revision=linked["revision"],
        )

        replayed = self.service.create_plan(
            self.project["id"], [task], request_id="recover-link-v1"
        )

        self.assertEqual(replayed["id"], existing["id"])
        self.assertEqual(
            self.service.list_affected_tasks(existing["id"]),
            [
                {
                    "task_id": "task",
                    "task_title": "Tâche liée",
                    "stale_requirements": [
                        {
                            "requirement_id": linked["id"],
                            "linked_revision": linked["revision"],
                            "current_revision": updated["revision"],
                        }
                    ],
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
