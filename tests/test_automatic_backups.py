from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.server import (
    SQLiteBackupError,
    _create_stores,
)


REQUIREMENT = {
    "title": "Session graphique",
    "category": "Démarrage",
    "description": "La session doit être utilisable.",
    "priority": "mandatory",
    "acceptance_criteria": ["Le bureau affiche une session interactive."],
}


def draft_project(name: str) -> dict:
    return {
        "draft": True,
        "name": name,
        "mission": "Vérifier la sauvegarde automatique SQLite.",
    }


class AutomaticSQLiteBackupTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.database_path = Path(temporary_directory.name) / "state.sqlite3"

    @staticmethod
    def project_count(database_path: Path) -> int:
        with closing(sqlite3.connect(database_path)) as connection:
            return connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0]

    def test_backup_copies_the_pre_write_content_and_is_rotated(self):
        store, _requirements_api = _create_stores(self.database_path)
        manager = store.backup_manager

        first_project = store.create_project(draft_project("Premier"))
        first_backup = manager.list_backups()[-1]
        self.assertEqual(self.project_count(first_backup), 0)
        self.assertEqual(self.project_count(self.database_path), 1)

        draft = store.get_framing(first_project["id"])
        draft["step"] = 2
        saved = store.save_framing(first_project["id"], draft)
        framing_backup = manager.list_backups()[-1]
        with closing(sqlite3.connect(framing_backup)) as connection:
            prior_framing = connection.execute(
                "SELECT revision, step FROM framing WHERE project_id = ?",
                (first_project["id"],),
            ).fetchone()
        self.assertIsNone(prior_framing)
        with closing(sqlite3.connect(self.database_path)) as connection:
            current_framing = connection.execute(
                "SELECT revision, step FROM framing WHERE project_id = ?",
                (first_project["id"],),
            ).fetchone()
        self.assertEqual(current_framing, (saved["revision"], saved["step"]))

        for index in range(6):
            store.create_project(draft_project(f"Projet {index}"))
        backups = manager.list_backups()
        self.assertEqual(len(backups), manager.keep)
        with closing(sqlite3.connect(backups[-1])) as connection:
            self.assertEqual(
                connection.execute("PRAGMA integrity_check").fetchone()[0], "ok"
            )
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0], 6
            )
        self.assertEqual(self.project_count(self.database_path), 7)

    def test_server_requirements_store_uses_the_project_backup_manager(self):
        store, requirements_api = _create_stores(self.database_path)
        project = store.create_project(draft_project("Projet API"))
        manager = store.backup_manager
        self.assertIs(requirements_api.store.backup_manager, manager)

        created = requirements_api.create(project["id"], REQUIREMENT)
        prior_requirements = manager.list_backups()[-1]
        with closing(sqlite3.connect(prior_requirements)) as connection:
            count_before = connection.execute(
                "SELECT COUNT(*) FROM requirements WHERE project_id = ?",
                (project["id"],),
            ).fetchone()[0]
        current = requirements_api.list(project["id"])["requirements"]

        self.assertEqual(count_before, 0)
        self.assertEqual([item["id"] for item in current], [created["id"]])

    def test_backup_failure_preserves_database_and_last_healthy_copy(self):
        store, requirements_api = _create_stores(self.database_path)
        project = store.create_project(draft_project("Projet protégé"))
        requirements_api.create(project["id"], REQUIREMENT)
        manager = store.backup_manager
        healthy_backups = manager.list_backups()
        healthy_contents = {path: path.read_bytes() for path in healthy_backups}
        original_database = self.database_path.read_bytes()
        original_requirements = requirements_api.list(project["id"])["requirements"]

        with patch.object(
            manager,
            "create_backup",
            side_effect=SQLiteBackupError("Panne de sauvegarde injectée."),
        ):
            with self.assertRaises(SQLiteBackupError):
                requirements_api.create(
                    project["id"],
                    {**REQUIREMENT, "title": "Seconde exigence"},
                )

        self.assertEqual(self.database_path.read_bytes(), original_database)
        self.assertEqual(requirements_api.list(project["id"])["requirements"], original_requirements)
        self.assertEqual(manager.list_backups(), healthy_backups)
        self.assertEqual(
            {path: path.read_bytes() for path in manager.list_backups()},
            healthy_contents,
        )


if __name__ == "__main__":
    unittest.main()
