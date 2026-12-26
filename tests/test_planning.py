import tempfile
import unittest
from pathlib import Path

from src.planning import PlanningConflict, PlanningStore


PLAN_TASKS = [
    {
        "id": "cadre",
        "title": "Analyser le cadrage",
        "requirement_ids": ["J5.001", "J5.002"],
        "subtasks": [
            {
                "id": "cadre-faisabilite",
                "title": "Évaluer la faisabilité",
                "requirement_ids": ["J5.002"],
            }
        ],
    },
    {
        "id": "architecture",
        "title": "Proposer l’architecture",
        "requirement_ids": ["J5.003"],
    },
    {
        "id": "implementation",
        "title": "Préparer les tâches d’implémentation",
        "requirement_ids": ["J5.004", "J5.005"],
        "dependencies": ["cadre-faisabilite", "architecture"],
    },
]


class PlanningStoreTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database_path = Path(directory.name) / "planning.sqlite3"
        self.store = PlanningStore(self.database_path)

    def test_persists_plan_hierarchy_and_requirement_links_after_restart(self):
        created = self.store.create_plan(
            "project-17",
            PLAN_TASKS,
            title="Plan V0",
            request_id="create-plan-17-v1",
        )

        reopened = PlanningStore(self.database_path)
        loaded = reopened.get_plan(created["id"])

        self.assertEqual(loaded["project_id"], "project-17")
        self.assertEqual(loaded["title"], "Plan V0")
        self.assertEqual(loaded["tasks"][0]["id"], "cadre")
        self.assertEqual(loaded["tasks"][0]["subtasks"][0]["id"], "cadre-faisabilite")
        self.assertEqual(loaded["tasks"][0]["requirement_ids"], ["J5.001", "J5.002"])
        self.assertEqual(loaded["tasks"][2]["dependencies"], ["cadre-faisabilite", "architecture"])

    def test_replayed_plan_request_returns_existing_plan_without_duplicates(self):
        created = self.store.create_plan(
            "project-17", PLAN_TASKS, title="Plan V0", request_id="create-plan-17-v1"
        )
        reopened = PlanningStore(self.database_path)

        replayed = reopened.create_plan(
            "project-17", PLAN_TASKS, title="Plan V0", request_id="create-plan-17-v1"
        )

        self.assertEqual(replayed["id"], created["id"])
        self.assertEqual(len(reopened.list_plans("project-17")), 1)
        self.assertEqual(len(reopened.get_plan(created["id"])["tasks"]), 3)

    def test_reusing_request_id_with_different_plan_is_a_conflict(self):
        self.store.create_plan(
            "project-17", PLAN_TASKS, title="Plan V0", request_id="create-plan-17-v1"
        )

        with self.assertRaises(PlanningConflict):
            self.store.create_plan(
                "project-17",
                [{"id": "different", "title": "Autre plan"}],
                title="Plan V0",
                request_id="create-plan-17-v1",
            )

    def test_validates_unknown_dependencies_and_cycles_before_writing(self):
        invalid_plans = [
            [{"id": "a", "title": "A", "dependencies": ["missing"]}],
            [
                {"id": "a", "title": "A", "dependencies": ["b"]},
                {"id": "b", "title": "B", "dependencies": ["a"]},
            ],
        ]
        for index, tasks in enumerate(invalid_plans):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.store.create_plan(
                    "project-17", tasks, request_id=f"invalid-{index}"
                )

        self.assertEqual(self.store.list_plans("project-17"), [])

    def test_parallel_stages_and_blockers_follow_dependency_and_status(self):
        plan = self.store.create_plan(
            "project-17",
            [
                {
                    "id": "prep",
                    "title": "Préparer",
                    "requirement_ids": ["J5.005"],
                    "priority": 4,
                },
                {"id": "independent", "title": "Tâche indépendante", "priority": 9},
                {
                    "id": "follow-up",
                    "title": "Continuer",
                    "dependencies": ["prep"],
                },
            ],
            request_id="schedule-v1",
        )

        self.assertEqual(
            self.store.get_parallel_stages(plan["id"]),
            [["independent", "prep"], ["follow-up"]],
        )

        self.store.set_task_state(
            plan["id"], "prep", "completed", event_id="prep-done-1"
        )
        self.store.set_task_state(
            plan["id"], "independent", "blocked", blocker="Attente de décision",
            event_id="independent-blocked-1",
        )

        self.assertEqual(self.store.get_parallel_stages(plan["id"]), [["follow-up"]])
        state = self.store.get_plan(plan["id"])["tasks"]
        self.assertEqual(state[1]["status"], "blocked")
        self.assertEqual(state[1]["blocker"], "Attente de décision")

    def test_priority_orders_parallel_tasks_and_can_be_changed_manually(self):
        plan = self.store.create_plan(
            "project-17",
            [
                {"id": "normal", "title": "Normale", "priority": 2},
                {"id": "urgent", "title": "Prioritaire", "priority": 8},
            ],
            request_id="priority-v1",
        )

        self.assertEqual(self.store.get_parallel_stages(plan["id"]), [["urgent", "normal"]])
        self.store.update_task_priority(plan["id"], "normal", 10)
        self.assertEqual(self.store.get_parallel_stages(plan["id"]), [["normal", "urgent"]])

    def test_tasks_can_be_filtered_by_linked_requirement(self):
        plan = self.store.create_plan(
            "project-17", PLAN_TASKS, request_id="requirements-v1"
        )

        matching = self.store.list_tasks(plan["id"], requirement_id="J5.002")

        self.assertEqual({task["id"] for task in matching}, {"cadre", "cadre-faisabilite"})
        self.assertTrue(all("J5.002" in task["requirement_ids"] for task in matching))

    def test_completion_is_rejected_until_dependencies_are_completed(self):
        plan = self.store.create_plan(
            "project-17",
            [
                {"id": "first", "title": "Étape 1"},
                {"id": "second", "title": "Étape 2", "dependencies": ["first"]},
            ],
            request_id="ordered-v1",
        )

        with self.assertRaisesRegex(ValueError, "dépendance"):
            self.store.set_task_state(plan["id"], "second", "completed")

        self.store.set_task_state(plan["id"], "first", "completed")
        self.store.set_task_state(plan["id"], "second", "completed")
        self.assertEqual(self.store.get_parallel_stages(plan["id"]), [])

    def test_replayed_status_event_is_recorded_once_across_restart(self):
        plan = self.store.create_plan(
            "project-17", [{"id": "task-1", "title": "Tâche"}], request_id="events-v1"
        )
        event = {
            "status": "blocked",
            "blocker": "Ressource indisponible",
            "result": "",
            "evidence": "",
        }
        self.store.set_task_state(
            plan["id"], "task-1", event["status"], blocker=event["blocker"],
            event_id="block-event-1",
        )
        reopened = PlanningStore(self.database_path)

        reopened.set_task_state(
            plan["id"], "task-1", event["status"], blocker=event["blocker"],
            event_id="block-event-1",
        )

        history = reopened.list_task_events(plan["id"], "task-1")
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["event_id"], "block-event-1")
        self.assertEqual(history[0]["status"], "blocked")

    def test_replayed_status_event_with_changed_payload_is_a_conflict(self):
        plan = self.store.create_plan(
            "project-17", [{"id": "task-1", "title": "Tâche"}], request_id="events-v1"
        )
        self.store.set_task_state(
            plan["id"], "task-1", "blocked", blocker="Attente", event_id="event-1"
        )

        with self.assertRaises(PlanningConflict):
            self.store.set_task_state(
                plan["id"], "task-1", "blocked", blocker="Autre cause", event_id="event-1"
            )

    def test_rejects_blocked_status_without_reason_and_invalid_requirement_ids(self):
        plan = self.store.create_plan(
            "project-17", [{"id": "task-1", "title": "Tâche"}], request_id="valid-task-v1"
        )

        with self.assertRaisesRegex(ValueError, "blocage"):
            self.store.set_task_state(plan["id"], "task-1", "blocked")

        with self.assertRaisesRegex(ValueError, "exigence"):
            self.store.create_plan(
                "project-17",
                [{"id": "task-1", "title": "Tâche", "requirement_ids": [""]}],
                request_id="invalid-requirement-v1",
            )


if __name__ == "__main__":
    unittest.main()
