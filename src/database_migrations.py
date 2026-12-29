"""Versioned, copy-on-write migrations for the local SQLite database."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path


class DatabaseMigrationError(RuntimeError):
    """Une migration a échoué; la base d’origine est conservée."""


MigrationStepHook = Callable[[int, sqlite3.Connection], None]
_MIGRATION_LOCK = threading.RLock()


def _migrate_to_version_1(connection: sqlite3.Connection) -> None:
    """Ajoute le stockage durable du cadrage aux bases antérieures."""
    connection.execute(
        """CREATE TABLE IF NOT EXISTS projects (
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
        """CREATE TABLE IF NOT EXISTS framing (
            project_id TEXT PRIMARY KEY REFERENCES projects(id),
            revision INTEGER NOT NULL,
            step INTEGER NOT NULL,
            data_json TEXT NOT NULL,
            validated_at TEXT
        )"""
    )


_MIGRATIONS = {1: _migrate_to_version_1}
_CURRENT_SCHEMA_VERSION = max(_MIGRATIONS)


class DatabaseMigrator:
    """Migre une copie SQLite puis la substitue atomiquement si elle est valide."""

    def __init__(
        self,
        database_path: str | Path,
        *,
        step_hook: MigrationStepHook | None = None,
    ):
        self.database_path = Path(database_path)
        self.step_hook = step_hook

    def migrate(self) -> bool:
        """Applique les étapes manquantes; retourne si une migration a eu lieu."""
        with _MIGRATION_LOCK:
            try:
                self.database_path.parent.mkdir(parents=True, exist_ok=True)
                version = self._read_version()
                if version > _CURRENT_SCHEMA_VERSION:
                    raise DatabaseMigrationError(
                        "La base provient d’une version plus récente du logiciel."
                    )
                if version == _CURRENT_SCHEMA_VERSION:
                    return False
                self._migrate_temporary_copy()
                return True
            except DatabaseMigrationError:
                raise
            except Exception as error:
                raise DatabaseMigrationError(
                    "Migration SQLite impossible ; la base d’origine est conservée."
                ) from error

    def _read_version(self) -> int:
        if not self.database_path.exists():
            return 0
        connection = sqlite3.connect(self.database_path, timeout=10)
        try:
            return int(connection.execute("PRAGMA user_version").fetchone()[0])
        finally:
            connection.close()

    def _migrate_temporary_copy(self) -> None:
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{self.database_path.name}.",
            suffix=".migration.tmp",
            dir=self.database_path.parent,
        )
        os.close(descriptor)
        temporary_path = Path(temporary_name)
        try:
            if self.database_path.exists():
                source = sqlite3.connect(self.database_path, timeout=10)
                destination = sqlite3.connect(temporary_path, timeout=10)
                try:
                    source.backup(destination)
                finally:
                    destination.close()
                    source.close()

            connection = sqlite3.connect(temporary_path, timeout=10)
            try:
                connection.execute("PRAGMA foreign_keys = ON")
                connection.execute("BEGIN IMMEDIATE")
                try:
                    version = int(connection.execute("PRAGMA user_version").fetchone()[0])
                    if version > _CURRENT_SCHEMA_VERSION:
                        raise DatabaseMigrationError(
                            "La copie provient d’une version plus récente du logiciel."
                        )
                    while version < _CURRENT_SCHEMA_VERSION:
                        next_version = version + 1
                        migration = _MIGRATIONS.get(next_version)
                        if migration is None:
                            raise DatabaseMigrationError(
                                f"Étape de migration absente pour la version {next_version}."
                            )
                        migration(connection)
                        if self.step_hook is not None:
                            self.step_hook(next_version, connection)
                        connection.execute(f"PRAGMA user_version = {next_version}")
                        version = next_version
                    connection.commit()
                except Exception:
                    if connection.in_transaction:
                        connection.rollback()
                    raise

                integrity = connection.execute("PRAGMA integrity_check").fetchone()
                if integrity is None or integrity[0] != "ok":
                    raise DatabaseMigrationError(
                        "La copie migrée ne passe pas le contrôle d’intégrité SQLite."
                    )
            finally:
                connection.close()

            try:
                os.replace(temporary_path, self.database_path)
            except PermissionError:
                if os.name != "nt":
                    raise
                self._install_with_sqlite_backup(temporary_path)
        except DatabaseMigrationError:
            raise
        except Exception as error:
            raise DatabaseMigrationError(
                "Migration SQLite impossible ; la base d’origine est conservée."
            ) from error
        finally:
            for path in (
                temporary_path,
                Path(f"{temporary_path}-journal"),
                Path(f"{temporary_path}-wal"),
                Path(f"{temporary_path}-shm"),
            ):
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass

    def _install_with_sqlite_backup(self, temporary_path: Path) -> None:
        """Promote la copie avec SQLite si Windows interdit le remplacement."""
        source = sqlite3.connect(temporary_path, timeout=10)
        destination = sqlite3.connect(self.database_path, timeout=10)
        try:
            source.backup(destination)
            integrity = destination.execute("PRAGMA integrity_check").fetchone()
            version = int(destination.execute("PRAGMA user_version").fetchone()[0])
            if integrity is None or integrity[0] != "ok" or version != _CURRENT_SCHEMA_VERSION:
                raise DatabaseMigrationError(
                    "La base installée ne passe pas les contrôles de migration."
                )
        finally:
            destination.close()
            source.close()
