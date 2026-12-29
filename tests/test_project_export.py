import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.plan_requirements import PlanRequirementsService
from src.planning import PlanningStore
from src.project_export import ProjectExportError, export_project
from src.requirements_store import RequirementsStore
from src.server import ProjectStore


PROJECT = {
    "name": "Projet temporaire exporté",
    "mission": "Vérifier l’export isolé d’un projet.",
    "base_distribution": "arch",
    "cpu_targets": ["intel_amd"],
    "boot_modes": ["uefi"],
    "requirements": [
        {
            "title": "Démarrage local",
            "priority": "mandatory",
            "acceptance": "Le projet est réouvert depuis la copie exportée.",
        }
    ],
}


def conversation_path(directory: Path, project_id: str) -> Path:
    digest = hashlib.sha256(project_id.encode("utf-8")).hexdigest().upper()
    return directory / "AtelierConversations" / f"{digest}.json"


class ProjectExportTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.directory = Path(temporary_directory.name)
        self.database_path = self.directory / "state.sqlite3"
        self.data_directory = self.directory / "application-data"
        self.output_path = self.directory / "project-export.zip"

        self.project_store = ProjectStore(self.database_path)
        self.project = self.project_store.create_project(PROJECT)
        self.other_project = self.project_store.create_project(
            {**PROJECT, "name": "Projet temporaire séparé"}
        )
        self.project_id = self.project["id"]
        self.requirements_store = RequirementsStore(self.database_path)
        self.first_requirement = self.requirements_store.create_requirement(
            self.project_id,
            {
                "title": "Conversation conservée",
                "category": "Cadrage",
                "priority": "mandatory",
                "acceptance_criteria": ["Le dialogue reste rattaché au bon projet."],
            },
        )
        self.second_requirement = self.requirements_store.create_requirement(
            self.project_id,
            {
                "title": "Plan conservé",
                "category": "Planification",
                "priority": "wanted",
                "acceptance_criteria": [],
            },
        )
        self.requirements_store.add_relation(
            self.project_id,
            self.second_requirement["id"],
            self.first_requirement["id"],
            "depends_on",
        )
        self.requirements_store.create_requirement(
            self.other_project["id"],
            {
                "title": "Exigence d’un autre projet",
                "category": "Test",
                "priority": "wanted",
                "acceptance_criteria": [],
            },
        )

        self.planning_store = PlanningStore(self.database_path)
        self.plan_service = PlanRequirementsService(
            self.planning_store, self.requirements_store
        )
        self.plan = self.plan_service.create_plan(
            self.project_id,
            [
                {
                    "id": "preparer",
                    "title": "Préparer l’export",
                    "requirement_ids": [self.first_requirement["id"]],
                },
                {
                    "id": "verifier",
                    "title": "Vérifier la copie",
                    "requirement_ids": [self.second_requirement["id"]],
                    "dependencies": ["preparer"],
                },
            ],
            request_id="export-project-test",
        )
        self.planning_store.set_task_state(
            self.plan["id"],
            "preparer",
            "completed",
            result="État de tâche conservé",
            evidence="preuve-temporaire.txt",
            event_id="export-event-test",
        )
        draft = self.project_store.get_framing(self.project_id)
        draft["answers"][0] = {"kind": "decision", "text": "Cadrage temporaire conservé"}
        self.saved_framing = self.project_store.save_framing(self.project_id, draft)
        self.saved_requirements = self.requirements_store.list_requirements(self.project_id)
        self.saved_plan = self.planning_store.get_plan(self.plan["id"])
        self.saved_events = self.planning_store.list_task_events(
            self.plan["id"], "preparer"
        )

        target_conversation = {
            "project_id": self.project_id,
            "messages": [
                {
                    "role": "user",
                    "text": "Question temporaire du projet",
                    "created_at": "2026-01-02T03:04:05+00:00",
                    "proposal": None,
                },
                {
                    "role": "assistant",
                    "text": "Réponse temporaire du projet",
                    "created_at": "2026-01-02T03:04:06+00:00",
                    "proposal": {
                        "step": 1,
                        "text": "Proposition temporaire",
                        "kind": "proposal",
                    },
                },
            ],
            "draft": "Brouillon temporaire non envoyé",
        }
        other_conversation = {
            "project_id": self.other_project["id"],
            "messages": [{"role": "user", "text": "Contenu séparé"}],
            "draft": "Brouillon séparé",
        }
        target_path = conversation_path(self.data_directory, self.project_id)
        other_path = conversation_path(self.data_directory, self.other_project["id"])
        target_path.parent.mkdir(parents=True)
        target_path.write_text(json.dumps(target_conversation, ensure_ascii=False), encoding="utf-8")
        other_path.write_text(json.dumps(other_conversation, ensure_ascii=False), encoding="utf-8")
        self.target_conversation_path = target_path
        self.target_conversation = target_conversation
        self.source_bytes = self.database_path.read_bytes()
        self.conversation_bytes = target_path.read_bytes()

    def run_export_command(self) -> subprocess.CompletedProcess:
        repository_root = Path(__file__).resolve().parents[1]
        environment = os.environ.copy()
        environment["BRUME_OS_DATA_DIR"] = str(self.data_directory)
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "src.server",
                "export",
                "--database",
                str(self.database_path),
                "--project-id",
                self.project_id,
                "--output",
                str(self.output_path),
                "--data-directory",
                str(self.data_directory),
            ],
            cwd=repository_root,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def test_documented_command_exports_and_reopens_only_one_complete_project(self):
        result = self.run_export_command()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Exportation réussie", result.stdout)
        self.assertEqual(self.database_path.read_bytes(), self.source_bytes)
        self.assertEqual(self.target_conversation_path.read_bytes(), self.conversation_bytes)
        with zipfile.ZipFile(self.output_path) as archive:
            digest = hashlib.sha256(self.project_id.encode("utf-8")).hexdigest().upper()
            conversation_member = f"AtelierConversations/{digest}.json"
            self.assertEqual(
                set(archive.namelist()),
                {"manifest.json", "state.sqlite3", conversation_member},
            )
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["project_id"], self.project_id)
            self.assertEqual(
                json.loads(archive.read(conversation_member)), self.target_conversation
            )
            with tempfile.TemporaryDirectory() as extracted_directory:
                exported_database = Path(extracted_directory) / "state.sqlite3"
                exported_database.write_bytes(archive.read("state.sqlite3"))
                reopened_projects = ProjectStore(exported_database)
                reopened_requirements = RequirementsStore(exported_database)
                reopened_planning = PlanningStore(exported_database)

                self.assertEqual(
                    reopened_projects.get_project(self.project_id), self.project
                )
                self.assertEqual(
                    reopened_projects.get_framing(self.project_id), self.saved_framing
                )
                self.assertEqual(
                    reopened_requirements.list_requirements(self.project_id),
                    self.saved_requirements,
                )
                self.assertEqual(
                    reopened_planning.get_plan(self.plan["id"]), self.saved_plan
                )
                self.assertEqual(
                    reopened_planning.list_task_events(self.plan["id"], "preparer"),
                    self.saved_events,
                )
                from contextlib import closing
                with closing(sqlite3.connect(exported_database)) as connection:
                    self.assertEqual(
                        connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0],
                        1,
                    )
                    self.assertEqual(
                        connection.execute(
                            "SELECT COUNT(*) FROM projects WHERE id = ?",
                            (self.other_project["id"],),
                        ).fetchone()[0],
                        0,
                    )
                    self.assertEqual(
                        connection.execute(
                            "SELECT COUNT(*) FROM planning_requirement_links"
                        ).fetchone()[0],
                        2,
                    )

    def test_injected_failure_preserves_source_conversation_and_existing_export(self):
        self.output_path.write_bytes(b"ancienne-copie-temporaire")
        existing_export = self.output_path.read_bytes()

        def fail_before_install(_temporary_path: Path, _destination_path: Path) -> None:
            raise RuntimeError("Panne injectée avant installation.")

        with self.assertRaises(ProjectExportError):
            export_project(
                self.database_path,
                self.project_id,
                self.output_path,
                data_directory=self.data_directory,
                before_install=fail_before_install,
            )

        self.assertEqual(self.database_path.read_bytes(), self.source_bytes)
        self.assertEqual(self.target_conversation_path.read_bytes(), self.conversation_bytes)
        self.assertEqual(self.output_path.read_bytes(), existing_export)
        self.assertEqual(
            list(self.directory.glob(f".{self.output_path.name}.*.tmp")), []
        )


if __name__ == "__main__":
    unittest.main()
