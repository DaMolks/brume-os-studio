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

    def test_requirement_summary_filters_status_and_survives_revision_and_restart(self):
        requirement_a = self.requirements_store.create_requirement(
            self.project["id"], requirement("Session graphique")
        )
        requirement_b = self.requirements_store.create_requirement(
            self.project["id"], requirement("Clavier opérationnel")
        )
        plan = self.service.create_plan(
            self.project["id"],
            [
                {
                    "id": "blocked",
                    "title": "Fournir la donnée manquante",
                    "requirement_ids": [requirement_a["id"]],
                },
                {
                    "id": "dependent",
                    "title": "Vérifier la session",
                    "requirement_ids": [requirement_a["id"]],
                    "dependencies": ["blocked"],
                },
                {
                    "id": "keyboard",
                    "title": "Vérifier le clavier",
                    "requirement_ids": [requirement_b["id"]],
                },
            ],
            request_id="summary-plan-v1",
        )
        self.planning_store.set_task_state(
            plan["id"],
            "blocked",
            "blocked",
            blocker="Donnée de recette à fournir",
            event_id="summary-blocked-v1",
        )
        revised = self.requirements_store.update_requirement(
            self.project["id"],
            requirement_a["id"],
            requirement("Session graphique révisée"),
            expected_revision=requirement_a["revision"],
            change_note="Le critère utilisateur a changé.",
        )

        reopened_planning = PlanningStore(self.planning_database_path)
        reopened_requirements = RequirementsStore(self.requirements_database_path)
        reopened_service = PlanRequirementsService(
            reopened_planning, reopened_requirements
        )
        summary = reopened_service.list_requirement_summaries(
            plan["id"], requirement_id=requirement_a["id"], status="pending"
        )

        self.assertEqual(len(summary), 1)
        self.assertEqual(summary[0]["requirement_title"], "Session graphique révisée")
        self.assertEqual(summary[0]["linked_revision"], requirement_a["revision"])
        self.assertEqual(summary[0]["current_revision"], revised["revision"])
        self.assertEqual(summary[0]["revision_status"], "stale")
        self.assertEqual(
            summary[0]["reasons"][0]["message"], "Le critère utilisateur a changé."
        )
        self.assertEqual(
            summary[0]["status_counts"],
            {
                "pending": 1,
                "in_progress": 0,
                "blocked": 1,
                "completed": 0,
                "failed": 0,
                "cancelled": 0,
            },
        )
        self.assertEqual([task["task_id"] for task in summary[0]["tasks"]], ["dependent"])
        self.assertEqual(
            summary[0]["tasks"][0]["remaining_dependencies"],
            [
                {
                    "task_id": "blocked",
                    "task_title": "Fournir la donnée manquante",
                    "status": "blocked",
                }
            ],
        )
        self.assertEqual(
            summary[0]["remaining_dependencies"][0]["dependency_id"], "blocked"
        )
        self.assertIn("complete_dependencies", summary[0]["tasks"][0]["user_actions"])
        self.assertIn("review_requirement_revision", summary[0]["user_actions"])

        blocked_summary = reopened_service.list_requirement_summaries(
            plan["id"], requirement_id=requirement_a["id"], status="blocked"
        )
        self.assertEqual([task["task_id"] for task in blocked_summary[0]["tasks"]], ["blocked"])
        self.assertEqual(
            blocked_summary[0]["tasks"][0]["blocker"], "Donnée de recette à fournir"
        )
        self.assertEqual(
            blocked_summary[0]["tasks"][0]["reasons"],
            [{"type": "blocker", "message": "Donnée de recette à fournir"}],
        )
        self.assertEqual(
            blocked_summary[0]["blockers"],
            [
                {
                    "task_id": "blocked",
                    "task_title": "Fournir la donnée manquante",
                    "reason": "Donnée de recette à fournir",
                }
            ],
        )
        self.assertIn("resolve_blocker", blocked_summary[0]["tasks"][0]["user_actions"])
        self.assertEqual(
            [task["status"] for task in reopened_planning.list_tasks(plan["id"])],
            ["blocked", "pending", "pending"],
        )


if __name__ == "__main__":
    unittest.main()
