import tempfile
import unittest
from pathlib import Path

from src.server import ProjectStore, validate_project


VALID_PROJECT = {
    "name": "Mon OS de bureau",
    "mission": "Créer un poste de travail simple pour un usage quotidien.",
    "base_distribution": "arch",
    "cpu_targets": ["intel_amd"],
    "boot_modes": ["uefi", "bios_legacy"],
    "requirements": [
        {
            "title": "Le bureau démarre",
            "priority": "mandatory",
            "acceptance": "L’utilisateur arrive sur une session graphique interactive.",
        }
    ],
}


class ProjectValidationTests(unittest.TestCase):
    def test_accepts_a_valid_project_and_normalizes_text(self):
        result = validate_project({**VALID_PROJECT, "name": "  Mon OS de bureau  "})

        self.assertEqual(result["name"], "Mon OS de bureau")
        self.assertEqual(result["requirements"][0]["priority"], "mandatory")

    def test_requires_acceptance_criteria_for_mandatory_requirements(self):
        project = {
            **VALID_PROJECT,
            "requirements": [{"title": "Le bureau démarre", "priority": "mandatory"}],
        }

        with self.assertRaisesRegex(ValueError, "critère d’acceptation"):
            validate_project(project)

    def test_allows_no_acceptance_criterion_for_optional_requirement(self):
        project = {
            **VALID_PROJECT,
            "requirements": [
                {"title": "Le bureau démarre", "priority": "mandatory", "acceptance": "La session graphique est interactive."},
                {"title": "Fond animé", "priority": "optional"},
            ],
        }

        result = validate_project(project)

        self.assertEqual(result["requirements"][1]["acceptance"], "")

    def test_rejects_unknown_requirement_priority(self):
        project = {
            **VALID_PROJECT,
            "requirements": [{"title": "Le bureau démarre", "priority": "later"}],
        }

        with self.assertRaisesRegex(ValueError, "priorité"):
            validate_project(project)

    def test_requires_at_least_one_mandatory_requirement(self):
        project = {
            **VALID_PROJECT,
            "requirements": [{"title": "Fond animé", "priority": "optional"}],
        }

        with self.assertRaisesRegex(ValueError, "exigence obligatoire"):
            validate_project(project)

    def test_rejects_an_empty_project_name(self):
        with self.assertRaisesRegex(ValueError, "nom"):
            validate_project({**VALID_PROJECT, "name": "  "})


class FramingStoreTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "state.sqlite3"
        self.store = ProjectStore(self.path)
        self.project = self.store.create_project(VALID_PROJECT)
        self.key = self.project["id"]

    def test_framing_survives_reopening_without_changing_other_projects(self):
        other = self.store.create_project(VALID_PROJECT)
        draft = self.store.get_framing(self.key)
        self.assertEqual((draft["step"], draft["revision"]), (1, 0))
        self.assertEqual(len(draft["answers"]), 8)
        self.assertEqual(draft["requirements"], VALID_PROJECT["requirements"])
        for index, kind in enumerate(("decision", "proposal", "hypothesis", "question")):
            draft["answers"][index] = {"kind": kind, "text": f"Réponse {index}\n  suite… "}
        draft["step"] = 4
        draft["requirements"][0]["acceptance"] = ""
        saved = self.store.save_framing(self.key, draft)
        reopened = ProjectStore(self.path)
        self.assertEqual(reopened.get_framing(self.key), saved)
        self.assertEqual(saved["answers"], draft["answers"])
        self.assertEqual((saved["revision"], saved["step"]), (1, 4))
        self.assertIsNone(saved["validated_at"])
        self.assertEqual(reopened.get_project(self.key), self.project)
        self.assertEqual(reopened.get_framing(other["id"])["revision"], 0)
        self.assertEqual(reopened.list_projects()[1]["framing_step"], 4)

    def test_invalid_framing_never_replaces_the_draft(self):
        draft = self.store.get_framing(self.key)
        bad_answers = [{"text": "x", "kind": "approved"}, {"text": 1, "kind": "question"},
                       {"text": "x" * 4001, "kind": "decision"}, None]
        invalid = [None, {}, {"step": 0}, {"step": 9}, {"step": True}, {"revision": False},
                   {"answers": []}, {"boot_modes": ["inconnu"]}, {"requirements": [{}]},
                   {"validated_at": "hier"}, {"validate": "true"}]
        invalid += [{"answers": [item] + draft["answers"][1:]} for item in bad_answers]
        for change in invalid:
            with self.subTest(change=str(change)[:60]), self.assertRaises(ValueError):
                self.store.save_framing(self.key, {**draft, **change} if change else change)
        self.assertEqual(self.store.get_framing(self.key), draft)

    def test_validation_is_explicit_and_requires_complete_framing(self):
        draft = self.store.get_framing(self.key)
        draft["step"] = 8
        with self.assertRaises(ValueError):
            self.store.save_framing(self.key, {**draft, "validate": True})
        for answer in draft["answers"]:
            answer["text"] = "À discuter"
        saved = self.store.save_framing(self.key, draft)
        self.assertIsNone(saved["validated_at"])
        with self.assertRaisesRegex(ValueError, "critère"):
            self.store.save_framing(self.key, {**saved, "validate": True, "requirements": [
                {"title": "Bureau", "priority": "mandatory", "acceptance": ""}]})
        final = self.store.save_framing(self.key, {**saved, "validate": True})
        self.assertTrue(final["validated_at"])
        self.assertEqual(final["answers"], draft["answers"])
        self.assertEqual(ProjectStore(self.path).get_framing(self.key), final)


class ProjectStoreTests(unittest.TestCase):
    def test_created_project_survives_reopening_the_database(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "state.sqlite3"
            created = ProjectStore(database_path).create_project(VALID_PROJECT)
            reopened = ProjectStore(database_path).list_projects()

        self.assertEqual(len(reopened), 1)
        self.assertEqual(reopened[0]["id"], created["id"])
        self.assertEqual(reopened[0]["name"], VALID_PROJECT["name"])
        self.assertEqual(reopened[0]["requirements"][0]["acceptance"], VALID_PROJECT["requirements"][0]["acceptance"])

    def test_lists_newest_projects_first(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = ProjectStore(Path(temp_dir) / "state.sqlite3")
            first = store.create_project({**VALID_PROJECT, "name": "Premier"})
            second = store.create_project({**VALID_PROJECT, "name": "Second"})

            projects = store.list_projects()

        self.assertEqual([project["id"] for project in projects], [second["id"], first["id"]])


if __name__ == "__main__":
    unittest.main()
