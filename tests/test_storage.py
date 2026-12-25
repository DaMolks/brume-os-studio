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
