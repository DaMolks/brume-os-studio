import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from src.database_migrations import DatabaseMigrationError, DatabaseMigrator
from src.server import ProjectStore


class DatabaseMigrationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database_path = Path(directory.name) / "state.sqlite3"
        self._create_legacy_database()

    def _create_legacy_database(self):
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.execute(
                """CREATE TABLE projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    mission TEXT NOT NULL,
                    base_distribution TEXT NOT NULL,
                    cpu_targets_json TEXT NOT NULL,
                    boot_modes_json TEXT NOT NULL,
                    requirements_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """INSERT INTO projects VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    "legacy-1",
                    "Projet hérité",
                    "Conserver les données existantes.",
                    "arch",
                    json.dumps(["intel_amd"]),
                    json.dumps(["uefi"]),
                    json.dumps([
                        {
                            "title": "Démarrer le bureau",
                            "priority": "mandatory",
                            "acceptance": "Une session interactive s’ouvre.",
                        }
                    ], ensure_ascii=False),
                    "2026-01-02T03:04:05+00:00",
                ),
            )

    def test_project_store_migrates_legacy_database_and_preserves_content_after_reopen(self):
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            original_project_row = connection.execute(
                "SELECT * FROM projects WHERE id = ?", ("legacy-1",)
            ).fetchone()
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 0)

        store = ProjectStore(self.database_path)
        project = store.get_project("legacy-1")
        self.assertEqual(project["id"], "legacy-1")
        self.assertEqual(project["name"], "Projet hérité")
        self.assertEqual(project["mission"], "Conserver les données existantes.")
        self.assertEqual(project["requirements"][0]["acceptance"], "Une session interactive s’ouvre.")

        draft = store.get_framing("legacy-1")
        draft["step"] = 2
        draft["answers"][0] = {"kind": "decision", "text": "Donnée conservée après migration."}
        saved_draft = store.save_framing("legacy-1", draft)

        reopened = ProjectStore(self.database_path)
        self.assertEqual(reopened.get_project("legacy-1"), project)
        self.assertEqual(reopened.get_framing("legacy-1"), saved_draft)
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(
                connection.execute("SELECT * FROM projects WHERE id = ?", ("legacy-1",)).fetchone(),
                original_project_row,
            )
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_injected_migration_failure_leaves_original_database_unchanged(self):
        original_bytes = self.database_path.read_bytes()
        observed_steps = []

        def fail_after_step(version, connection):
            observed_steps.append(version)
            self.assertIsNotNone(
                connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'framing'"
                ).fetchone()
            )
            raise RuntimeError("échec injecté")

        with self.assertRaises(DatabaseMigrationError):
            DatabaseMigrator(self.database_path, step_hook=fail_after_step).migrate()

        self.assertEqual(observed_steps, [1])
        self.assertEqual(self.database_path.read_bytes(), original_bytes)
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 0)
            self.assertIsNone(
                connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'framing'"
                ).fetchone()
            )
        self.assertEqual(list(self.database_path.parent.glob(".*.migration.tmp")), [])


if __name__ == "__main__":
    unittest.main()
