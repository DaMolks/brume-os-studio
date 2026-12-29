import sqlite3
import subprocess
import sys
import tempfile
import unittest
import uuid
from contextlib import closing
from pathlib import Path

from src.server import ProjectStore, SQLiteRestoreError, restore_database


def draft_project(name: str) -> dict:
    return {
        "draft": True,
        "name": name,
        "mission": "Valider la restauration locale d’une sauvegarde.",
    }


class DatabaseRestoreTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.directory = Path(temporary_directory.name)
        self.database_path = self.directory / "state.sqlite3"
        store = ProjectStore(self.database_path)
        self.first_project = store.create_project(draft_project("Projet sauvegardé"))
        self.backup_path = store.backup_manager.create_backup()
        store.create_project(draft_project("Projet courant"))
        self.assertIsNotNone(self.backup_path)
        self.backup_path = Path(self.backup_path)
        self.original_rows = self.project_rows(self.database_path)
        self.backup_rows = self.project_rows(self.backup_path)
        self.assertEqual(len(self.original_rows), 2)
        self.assertEqual(len(self.backup_rows), 1)

    @staticmethod
    def project_rows(database_path: Path) -> list[tuple]:
        with closing(sqlite3.connect(database_path)) as connection:
            return connection.execute(
                "SELECT id, name, mission FROM projects ORDER BY id"
            ).fetchall()

    def restore_command(self, backup_path: Path) -> subprocess.CompletedProcess:
        repository_root = Path(__file__).resolve().parents[1]
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "src.server",
                "restore",
                "--database",
                str(self.database_path),
                "--backup",
                str(backup_path),
            ],
            cwd=repository_root,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    def test_documented_command_restores_backup_and_keeps_recovery_copy(self):
        backup_directory = self.database_path.parent / f"{self.database_path.name}.backups"
        before = set(backup_directory.glob("*.backup"))

        result = self.restore_command(self.backup_path)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Restauration réussie", result.stdout)
        self.assertEqual(self.project_rows(self.database_path), self.backup_rows)
        recovery_copies = set(backup_directory.glob("*.backup")) - before
        self.assertEqual(len(recovery_copies), 1)
        self.assertEqual(self.project_rows(next(iter(recovery_copies))), self.original_rows)
        reopened_store = ProjectStore(self.database_path)
        self.assertEqual(
            [(item["id"], item["name"], item["mission"]) for item in reopened_store.list_projects()],
            self.backup_rows,
        )

    def test_corrupt_backup_is_refused_without_changing_original(self):
        backup_directory = self.database_path.parent / f"{self.database_path.name}.backups"
        corrupt_backup = backup_directory / (
            f"{self.database_path.name}.20300101T000000.000000Z.{uuid.uuid4().hex}.backup"
        )
        corrupt_backup.write_bytes(b"not a SQLite database")
        original_bytes = self.database_path.read_bytes()

        result = self.restore_command(corrupt_backup)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sauvegarde SQLite", result.stderr)
        self.assertEqual(self.database_path.read_bytes(), original_bytes)
        self.assertEqual(self.project_rows(self.database_path), self.original_rows)

    def test_database_locked_by_another_connection_is_refused(self):
        connection = sqlite3.connect(self.database_path, timeout=0)
        self.addCleanup(connection.close)
        connection.execute("BEGIN EXCLUSIVE")
        original_bytes = self.database_path.read_bytes()

        result = self.restore_command(self.backup_path)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("en cours d’utilisation", result.stderr)
        self.assertEqual(self.database_path.read_bytes(), original_bytes)
        connection.rollback()
        self.assertEqual(self.project_rows(self.database_path), self.original_rows)

    def test_backup_outside_expected_directory_is_refused(self):
        outside_backup = self.directory / "outside.backup"
        outside_backup.write_bytes(self.backup_path.read_bytes())
        original_bytes = self.database_path.read_bytes()

        with self.assertRaises(SQLiteRestoreError):
            restore_database(self.database_path, outside_backup)

        self.assertEqual(self.database_path.read_bytes(), original_bytes)
        self.assertEqual(self.project_rows(self.database_path), self.original_rows)

    def test_injected_failure_preserves_original_and_creates_recovery_copy(self):
        backup_directory = self.database_path.parent / f"{self.database_path.name}.backups"
        before = set(backup_directory.glob("*.backup"))
        original_bytes = self.database_path.read_bytes()

        def fail_before_install(_temporary_path: Path, _recovery_path: Path) -> None:
            raise RuntimeError("Panne injectée avant remplacement.")

        with self.assertRaises(SQLiteRestoreError):
            restore_database(
                self.database_path,
                self.backup_path,
                before_install=fail_before_install,
            )

        recovery_copies = set(backup_directory.glob("*.backup")) - before
        self.assertEqual(len(recovery_copies), 1)
        self.assertEqual(self.project_rows(next(iter(recovery_copies))), self.original_rows)
        self.assertEqual(self.database_path.read_bytes(), original_bytes)
        self.assertEqual(self.project_rows(self.database_path), self.original_rows)


if __name__ == "__main__":
    unittest.main()
