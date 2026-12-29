"""Local-only HTTP app and persistent project intake storage."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sqlite3
import tempfile
import threading
import uuid
from collections.abc import Callable
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from src.database_migrations import DatabaseMigrator
from src.project_export import ProjectExportError, export_project
from src.requirements_api import (
    RequirementsAPI,
    collection_project_id,
    history_ids,
    item_ids,
)
from src.requirements_store import RequirementConflict, RequirementsStore


PRIORITIES = {"mandatory", "wanted", "optional"}
CPU_TARGETS = {"intel_amd"}
BOOT_MODES = {"uefi", "bios_legacy"}
ANSWER_KINDS = {"decision", "proposal", "hypothesis", "question"}
STEP_COUNT = 8
FRAMING_ROUTE = re.compile(r"/api/projects/([^/]+)/framing")
WEB_ROOT = Path(__file__).resolve().parent.parent / "web"


class SQLiteBackupError(RuntimeError):
    """Une sauvegarde préalable a échoué; l’écriture doit rester bloquée."""


class SQLiteRestoreError(RuntimeError):
    """Une restauration locale a été refusée ou interrompue sans remplacer la base."""


class SQLiteBackupManager:
    """Crée des copies SQLite locales cohérentes avant les écritures."""

    def __init__(self, database_path: str | Path, keep: int = 5):
        if type(keep) is not int or keep < 1:
            raise ValueError("La rotation doit conserver au moins une sauvegarde.")
        self.database_path = Path(database_path)
        self.backup_directory = self.database_path.parent / f"{self.database_path.name}.backups"
        self.keep = keep
        self._lock = threading.RLock()

    @contextmanager
    def write_guard(self):
        """Protège le couple sauvegarde/écriture contre les courses locales."""
        with self._lock:
            self.create_backup()
            yield

    def list_backups(self) -> list[Path]:
        if not self.backup_directory.is_dir():
            return []
        return self._all_backups()[-self.keep:]

    def _all_backups(self) -> list[Path]:
        backups = self.backup_directory.glob(f"{self.database_path.name}.*.backup")
        return sorted(backups, key=lambda path: (path.stat().st_mtime_ns, path.name))

    def create_backup(self) -> Path | None:
        """Valide une copie temporaire avant son installation et sa rotation."""
        with self._lock:
            if not self.database_path.is_file() or self.database_path.stat().st_size == 0:
                return None

            timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
            backup_path = self.backup_directory / (
                f"{self.database_path.name}.{timestamp}.{uuid.uuid4().hex}.backup"
            )
            temporary_path = self.backup_directory / f".{backup_path.name}.tmp"
            source = None
            destination = None
            try:
                self.backup_directory.mkdir(parents=True, exist_ok=True)
                source = sqlite3.connect(self.database_path, timeout=10)
                destination = sqlite3.connect(temporary_path, timeout=10)
                source.backup(destination)
                integrity = destination.execute("PRAGMA integrity_check").fetchone()
                if integrity is None or integrity[0] != "ok":
                    raise SQLiteBackupError("La copie SQLite ne passe pas le contrôle d’intégrité.")
                destination.commit()
                destination.close()
                destination = None
                source.close()
                source = None
                os.replace(temporary_path, backup_path)
                self._rotate()
                return backup_path
            except SQLiteBackupError:
                raise
            except Exception as error:
                raise SQLiteBackupError(
                    "Sauvegarde de sécurité impossible ; écriture refusée."
                ) from error
            finally:
                for connection in (destination, source):
                    if connection is not None:
                        try:
                            connection.close()
                        except Exception:
                            pass
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def _rotate(self) -> None:
        backups = self._all_backups()
        for stale_backup in backups[:-self.keep]:
            try:
                stale_backup.unlink()
            except OSError:
                continue


class _DatabaseUseLock:
    def __init__(self, database_path: str | Path):
        database_path = Path(database_path)
        self.lock_path = database_path.with_name(f".{database_path.name}.brume-use.lock")
        self._handle = None

    def acquire(self) -> None:
        if self.lock_path.is_symlink():
            raise SQLiteRestoreError("Le fichier de verrouillage de la base est un lien interdit.")
        try:
            self.lock_path.parent.mkdir(parents=True, exist_ok=True)
            self._handle = self.lock_path.open("a+b")
            self._handle.seek(0, os.SEEK_END)
            if self._handle.tell() == 0:
                self._handle.write(b"\0")
                self._handle.flush()
            self._handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self._handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (ImportError, OSError) as error:
            if self._handle is not None:
                self._handle.close()
            self._handle = None
            raise SQLiteRestoreError(
                "La base est en cours d’utilisation ou son verrouillage est inaccessible."
            ) from error

    def release(self) -> None:
        if self._handle is None:
            return
        handle, self._handle = self._handle, None
        try:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()


def _restore_paths(database_path: str | Path, backup_path: str | Path) -> tuple[Path, Path]:
    requested_database = Path(database_path)
    requested_backup = Path(backup_path)
    if ".." in requested_database.parts or ".." in requested_backup.parts:
        raise SQLiteRestoreError("Les chemins contenant '..' sont refusés.")
    if requested_database.is_symlink() or requested_backup.is_symlink():
        raise SQLiteRestoreError("Les liens symboliques sont refusés pour une restauration.")
    try:
        database = requested_database.resolve(strict=True)
        backup = requested_backup.resolve(strict=True)
    except OSError as error:
        raise SQLiteRestoreError("La base ou la sauvegarde demandée est introuvable.") from error
    if not database.is_file() or database.stat().st_size == 0:
        raise SQLiteRestoreError("La base cible doit être un fichier SQLite existant et non vide.")
    if backup == database or not backup.is_file() or backup.stat().st_size == 0:
        raise SQLiteRestoreError("La sauvegarde doit être un fichier distinct et non vide.")

    backup_directory = database.parent / f"{database.name}.backups"
    if backup_directory.is_symlink() or not backup_directory.is_dir():
        raise SQLiteRestoreError("Le dossier local des sauvegardes est absent ou non sûr.")
    try:
        if backup.parent != backup_directory.resolve(strict=True):
            raise SQLiteRestoreError("La sauvegarde doit provenir du dossier local de cette base.")
    except OSError as error:
        raise SQLiteRestoreError("Le dossier local des sauvegardes est inaccessible.") from error
    expected_name = re.compile(
        rf"{re.escape(database.name)}\.\d{{8}}T\d{{6}}\.\d{{6}}Z\.[0-9a-f]{{32}}\.backup"
    )
    if expected_name.fullmatch(backup.name) is None:
        raise SQLiteRestoreError("Le nom de sauvegarde ne correspond pas au format local reconnu.")
    return database, backup


def _validate_restore_database(path: Path, label: str) -> None:
    connection = None
    try:
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=0)
        integrity = connection.execute("PRAGMA integrity_check").fetchall()
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        if integrity != [("ok",)] or "projects" not in tables:
            raise SQLiteRestoreError(f"La {label} SQLite est corrompue ou incompatible.")
    except SQLiteRestoreError:
        raise
    except sqlite3.DatabaseError as error:
        raise SQLiteRestoreError(f"La {label} SQLite est corrompue ou illisible.") from error
    finally:
        if connection is not None:
            connection.close()


def _copy_sqlite_database(source_path: Path, destination_path: Path) -> None:
    source = None
    destination = None
    try:
        source = sqlite3.connect(source_path, timeout=0)
        destination = sqlite3.connect(destination_path, timeout=0)
        source.backup(destination, sleep=0.01)
        destination.commit()
    finally:
        for connection in (destination, source):
            if connection is not None:
                connection.close()


def _install_with_sqlite_backup(source_path: Path, destination_path: Path) -> None:
    source = None
    destination = None
    try:
        source = sqlite3.connect(source_path, timeout=0)
        destination = sqlite3.connect(destination_path, timeout=0)
        source.backup(destination, sleep=0.01)
        destination.commit()
    except sqlite3.DatabaseError as error:
        if destination is not None and destination.in_transaction:
            destination.rollback()
        raise SQLiteRestoreError("La base est en cours d’utilisation; restauration annulée.") from error
    finally:
        for connection in (destination, source):
            if connection is not None:
                connection.close()
    _validate_restore_database(destination_path, "base restaurée")


def _assert_database_available(database_path: Path) -> None:
    connection = None
    try:
        connection = sqlite3.connect(database_path, timeout=0)
        connection.execute("BEGIN EXCLUSIVE")
        connection.rollback()
    except sqlite3.OperationalError as error:
        raise SQLiteRestoreError("La base est en cours d’utilisation ou verrouillée.") from error
    except sqlite3.DatabaseError as error:
        raise SQLiteRestoreError("La base SQLite cible est illisible.") from error
    finally:
        if connection is not None:
            if connection.in_transaction:
                connection.rollback()
            connection.close()


def restore_database(
    database_path: str | Path,
    backup_path: str | Path,
    *,
    before_install: Callable[[Path, Path], None] | None = None,
) -> Path:
    """Restaure une sauvegarde locale reconnue et conserve l’état précédent."""
    database, backup = _restore_paths(database_path, backup_path)
    _validate_restore_database(backup, "sauvegarde")
    use_lock = _DatabaseUseLock(database)
    use_lock.acquire()
    recovery_temporary = None
    restore_temporary = None
    try:
        _assert_database_available(database)
        backup_directory = database.parent / f"{database.name}.backups"
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        recovery_path = backup_directory / f"{database.name}.{timestamp}.{uuid.uuid4().hex}.backup"
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{database.name}.recovery-", suffix=".tmp", dir=backup_directory
        )
        os.close(descriptor)
        recovery_temporary = Path(temporary_name)
        _copy_sqlite_database(database, recovery_temporary)
        _validate_restore_database(recovery_temporary, "copie de secours")
        os.replace(recovery_temporary, recovery_path)
        recovery_temporary = None

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{database.name}.restore-", suffix=".tmp", dir=database.parent
        )
        os.close(descriptor)
        restore_temporary = Path(temporary_name)
        _copy_sqlite_database(backup, restore_temporary)
        _validate_restore_database(restore_temporary, "copie restaurée")
        if before_install is not None:
            before_install(restore_temporary, recovery_path)
        try:
            os.replace(restore_temporary, database)
        except PermissionError:
            if os.name != "nt":
                raise
            _install_with_sqlite_backup(restore_temporary, database)
        restore_temporary = None
        return recovery_path
    except SQLiteRestoreError:
        raise
    except Exception as error:
        raise SQLiteRestoreError(
            "Restauration interrompue ; la base d’origine est conservée."
        ) from error
    finally:
        for temporary_path in (restore_temporary, recovery_temporary):
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass
        use_lock.release()


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _choice_list(value: object, allowed: set[str], field: str) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"Sélection invalide pour {field}.")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or item not in allowed:
            raise ValueError(f"Option invalide pour {field}.")
        if item not in result:
            result.append(item)
    if not result:
        raise ValueError(f"Choisis au moins une option pour {field}.")
    return result


def _identity(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Le projet doit être un objet valide.")

    name = _text(payload.get("name"))
    if not name:
        raise ValueError("Le nom du projet est obligatoire.")
    if len(name) > 100:
        raise ValueError("Le nom du projet ne peut pas dépasser 100 caractères.")

    mission = _text(payload.get("mission"))
    if not mission:
        raise ValueError("Décris brièvement la mission de l’OS.")
    if len(mission) > 4000:
        raise ValueError("La mission ne peut pas dépasser 4000 caractères.")

    base_distribution = payload.get("base_distribution", "arch")
    if base_distribution != "arch":
        raise ValueError("La première tranche prend en charge Arch Linux comme base.")

    return {"name": name, "mission": mission, "base_distribution": "arch"}


def _requirements(raw_requirements: object, *, draft: bool = False) -> list[dict]:
    if not isinstance(raw_requirements, list):
        raise ValueError("Liste d’exigences invalide.")

    requirements: list[dict[str, str]] = []
    for index, raw in enumerate(raw_requirements, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"L’exigence {index} est invalide.")
        title = raw.get("title")
        acceptance = raw.get("acceptance", "")
        if not isinstance(title, str) or not isinstance(acceptance, str):
            raise ValueError(f"L’exigence {index} est invalide.")
        if not draft:
            title, acceptance = title.strip(), acceptance.strip()
        if not draft and not title:
            raise ValueError(f"Le titre de l’exigence {index} est obligatoire.")
        if len(title) > 200:
            raise ValueError(f"Le titre de l’exigence {index} dépasse 200 caractères.")

        priority = _text(raw.get("priority"))
        if priority not in PRIORITIES:
            raise ValueError(f"Choisis une priorité valide pour l’exigence {index}.")

        if not draft and priority == "mandatory" and not acceptance:
            raise ValueError(
                f"Chaque exigence obligatoire doit avoir un critère d’acceptation vérifiable (exigence {index})."
            )
        if len(acceptance) > 2000:
            raise ValueError(f"Le critère de l’exigence {index} dépasse 2000 caractères.")

        requirements.append({"title": title, "priority": priority, "acceptance": acceptance})

    if not draft and not any(item["priority"] == "mandatory" for item in requirements):
        raise ValueError("Ajoute au moins une exigence obligatoire pour définir le gate V0.")
    return requirements


def validate_project(payload: object) -> dict:
    identity = _identity(payload)
    return {
        **identity,
        "cpu_targets": _choice_list(payload.get("cpu_targets"), CPU_TARGETS, "la cible processeur"),
        "boot_modes": _choice_list(payload.get("boot_modes"), BOOT_MODES, "le mode de démarrage"),
        "requirements": _requirements(payload.get("requirements")),
    }


class FramingConflict(Exception):
    """Un autre onglet a enregistré le cadrage ou celui-ci est déjà validé."""


def _framing_data(payload: object) -> dict:
    if not isinstance(payload, dict) or payload.get("validated_at") is not None:
        raise ValueError("Brouillon invalide.")
    step = payload.get("step")
    revision = payload.get("revision")
    validate = payload.get("validate", False)
    if type(step) is not int or not 1 <= step <= STEP_COUNT:
        raise ValueError("Étape de cadrage invalide.")
    if type(revision) is not int or revision < 0 or not isinstance(validate, bool):
        raise ValueError("Révision ou validation invalide.")
    answers = payload.get("answers")
    if not isinstance(answers, list) or len(answers) != STEP_COUNT:
        raise ValueError("Le cadrage doit contenir huit étapes.")
    for index, answer in enumerate(answers, 1):
        if not isinstance(answer, dict) or set(answer) != {"text", "kind"}:
            raise ValueError(f"Réponse invalide à l’étape {index}.")
        if not isinstance(answer["kind"], str) or answer["kind"] not in ANSWER_KINDS:
            raise ValueError(f"Nature de réponse invalide à l’étape {index}.")
        if not isinstance(answer["text"], str) or len(answer["text"]) > 4000:
            raise ValueError(f"Texte invalide à l’étape {index} (4 000 caractères maximum).")
        if validate and not answer["text"].strip():
            raise ValueError(f"Complète l’étape {index} avant de valider.")
    if validate and step != STEP_COUNT:
        raise ValueError("Valide le cadrage depuis la synthèse.")
    modes = payload.get("boot_modes")
    if validate or modes != []:
        modes = _choice_list(modes, BOOT_MODES, "le mode de démarrage (étape 5)")

    return {
        "answers": answers,
        "boot_modes": modes,
        "requirements": _requirements(payload.get("requirements"), draft=not validate),
    }


class ProjectStore:
    """Small SQLite store; callers choose the path to keep state out of Git."""

    def __init__(
        self,
        database_path: str | Path,
        *,
        backup_manager: SQLiteBackupManager | None = None,
    ):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.backup_manager = backup_manager or SQLiteBackupManager(self.database_path)
        with self.backup_manager.write_guard():
            DatabaseMigrator(self.database_path).migrate()
            self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _session(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._session() as connection:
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

    @staticmethod
    def _decode(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "name": row["name"],
            "mission": row["mission"],
            "base_distribution": row["base_distribution"],
            "cpu_targets": json.loads(row["cpu_targets_json"]),
            "boot_modes": json.loads(row["boot_modes_json"]),
            "requirements": json.loads(row["requirements_json"]),
            "created_at": row["created_at"],
        }

    def create_project(self, payload: object) -> dict:
        if isinstance(payload, dict) and payload.get("draft") is True:
            if set(payload) != {"draft", "name", "mission"}:
                raise ValueError("Un nouveau brouillon attend seulement un nom et une mission.")
            project = {**_identity(payload), "cpu_targets": ["intel_amd"], "boot_modes": [], "requirements": []}
        else:
            project = validate_project(payload)
        project_id = uuid.uuid4().hex[:12]
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.backup_manager.write_guard():
            with self._session() as connection:
                connection.execute(
                    """INSERT INTO projects (
                        id, name, mission, base_distribution, cpu_targets_json,
                        boot_modes_json, requirements_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        project_id,
                        project["name"],
                        project["mission"],
                        project["base_distribution"],
                        json.dumps(project["cpu_targets"], ensure_ascii=False),
                        json.dumps(project["boot_modes"], ensure_ascii=False),
                        json.dumps(project["requirements"], ensure_ascii=False),
                        created_at,
                    ),
                )
        return {"id": project_id, **project, "created_at": created_at}

    def list_projects(self) -> list[dict]:
        with self._session() as connection:
            rows = connection.execute(
                """SELECT p.*, f.step, f.validated_at FROM projects p
                   LEFT JOIN framing f ON f.project_id = p.id ORDER BY p.rowid DESC"""
            ).fetchall()
        return [{**self._decode(row), "framing_step": row["step"], "validated_at": row["validated_at"]}
                for row in rows]

    def get_project(self, project_id: str) -> dict | None:
        with self._session() as connection:
            row = connection.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return self._decode(row) if row else None

    def get_framing(self, project_id: str) -> dict | None:
        with self._session() as connection:
            row = connection.execute(
                """SELECT f.*, p.boot_modes_json, p.requirements_json FROM projects p
                   LEFT JOIN framing f ON f.project_id = p.id WHERE p.id = ?""", (project_id,)
            ).fetchone()
        if not row:
            return None
        if row["revision"] is None:
            # Un projet antérieur conserve ses exigences et ses cibles sans migration destructive.
            return {
                "revision": 0, "step": 1, "validated_at": None,
                "answers": [{"text": "", "kind": "proposal"} for _ in range(STEP_COUNT)],
                "boot_modes": json.loads(row["boot_modes_json"]),
                "requirements": json.loads(row["requirements_json"]),
            }
        return {**json.loads(row["data_json"]), "revision": row["revision"],
                "step": row["step"], "validated_at": row["validated_at"]}

    def save_framing(self, project_id: str, payload: object) -> dict | None:
        data = _framing_data(payload)
        revision = payload["revision"]
        step = payload["step"]
        validated_at = datetime.now(timezone.utc).isoformat() if payload.get("validate") else None
        with self.backup_manager.write_guard():
            with self._session() as connection:
                # Vérification de version et écriture atomiques, même avec deux onglets.
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    """SELECT f.revision, f.validated_at FROM projects p
                       LEFT JOIN framing f ON f.project_id = p.id WHERE p.id = ?""", (project_id,)
                ).fetchone()
                if not row:
                    return None
                if row["validated_at"] or (row["revision"] or 0) != revision:
                    raise FramingConflict("Cadrage déjà validé ou modifié ailleurs. Copie tes changements avant de recharger.")
                connection.execute(
                    """INSERT INTO framing (project_id, revision, step, data_json, validated_at)
                       VALUES (?, ?, ?, ?, ?) ON CONFLICT(project_id) DO UPDATE SET
                       revision=excluded.revision, step=excluded.step, data_json=excluded.data_json,
                       validated_at=excluded.validated_at""",
                    (project_id, revision + 1, step, json.dumps(data), validated_at),
                )
                if validated_at:
                    connection.execute(
                        "UPDATE projects SET boot_modes_json = ?, requirements_json = ? WHERE id = ?",
                        (json.dumps(data["boot_modes"]), json.dumps(data["requirements"]), project_id),
                    )
        return {**data, "revision": revision + 1, "step": step, "validated_at": validated_at}


class BackupRequirementsStore(RequirementsStore):
    """Applique la même sauvegarde préalable aux écritures d’exigences du serveur."""

    def __init__(self, database_path: str | Path, backup_manager: SQLiteBackupManager):
        self.backup_manager = backup_manager
        with self.backup_manager.write_guard():
            super().__init__(database_path)

    def create_requirement(self, project_id: str, payload: object) -> dict:
        with self.backup_manager.write_guard():
            return super().create_requirement(project_id, payload)

    def update_requirement(
        self,
        project_id: str,
        requirement_id: str,
        payload: object,
        *,
        expected_revision: int,
        change_note: str | None = None,
    ) -> dict:
        with self.backup_manager.write_guard():
            return super().update_requirement(
                project_id,
                requirement_id,
                payload,
                expected_revision=expected_revision,
                change_note=change_note,
            )

    def delete_requirement(
        self,
        project_id: str,
        requirement_id: str,
        *,
        expected_revision: int,
        change_note: str | None = None,
    ) -> dict:
        with self.backup_manager.write_guard():
            return super().delete_requirement(
                project_id,
                requirement_id,
                expected_revision=expected_revision,
                change_note=change_note,
            )

    def validate_requirement(
        self,
        project_id: str,
        requirement_id: str,
        *,
        expected_revision: int,
        change_note: str | None = None,
    ) -> dict:
        with self.backup_manager.write_guard():
            return super().validate_requirement(
                project_id,
                requirement_id,
                expected_revision=expected_revision,
                change_note=change_note,
            )

    def reopen_requirement(
        self,
        project_id: str,
        requirement_id: str,
        *,
        expected_revision: int,
        change_note: str | None = None,
    ) -> dict:
        with self.backup_manager.write_guard():
            return super().reopen_requirement(
                project_id,
                requirement_id,
                expected_revision=expected_revision,
                change_note=change_note,
            )

    def add_relation(
        self,
        project_id: str,
        source_requirement_id: str,
        target_requirement_id: str,
        relation_type: str,
    ) -> dict:
        with self.backup_manager.write_guard():
            return super().add_relation(
                project_id,
                source_requirement_id,
                target_requirement_id,
                relation_type,
            )


def _create_stores(database_path: str | Path) -> tuple[ProjectStore, RequirementsAPI]:
    store = ProjectStore(database_path)
    requirements_store = BackupRequirementsStore(database_path, store.backup_manager)
    return store, RequirementsAPI(requirements_store)


class BrumeRequestHandler(BaseHTTPRequestHandler):
    server_version = "BrumeOSStudio/0.1"

    @property
    def store(self) -> ProjectStore:
        return self.server.store  # type: ignore[attr-defined]

    @property
    def requirements_api(self) -> RequirementsAPI:
        return self.server.requirements_api  # type: ignore[attr-defined]

    def _send_json(self, status: int, payload: object) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def _query_parameter(query: dict[str, list[str]], name: str) -> str | None:
        values = query.get(name, [])
        if len(values) > 1:
            raise ValueError(f"Le paramètre {name} ne peut apparaître qu’une seule fois.")
        return values[0] if values else None

    def do_GET(self) -> None:
        request_url = urlsplit(self.path)
        path = request_url.path
        if path == "/api/health":
            self._send_json(200, {"status": "ok"})
            return
        if path == "/api/projects":
            self._send_json(200, {"projects": self.store.list_projects()})
            return
        revision_ids = history_ids(path)
        if revision_ids:
            self._send_requirements_result(
                lambda: self.requirements_api.history(*revision_ids)
            )
            return
        requirement_ids = item_ids(path)
        if requirement_ids:
            self._send_requirements_result(
                lambda: self.requirements_api.get(*requirement_ids)
            )
            return
        project_id = collection_project_id(path)
        if project_id:
            query = parse_qs(request_url.query, keep_blank_values=True)
            self._send_requirements_result(
                lambda: self.requirements_api.list(
                    project_id,
                    text=self._query_parameter(query, "text"),
                    priority=self._query_parameter(query, "priority"),
                )
            )
            return
        if path.startswith("/api/projects/"):
            match = FRAMING_ROUTE.fullmatch(path)
            if match:
                project = self.store.get_framing(unquote(match[1]))
            else:
                project = self.store.get_project(unquote(path.removeprefix("/api/projects/")))
            if project is None:
                self._send_json(404, {"error": "Projet introuvable."})
            else:
                self._send_json(200, project)
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        project_id = collection_project_id(path)
        if project_id:
            self._write_requirements_json(project_id)
            return
        if path != "/api/projects":
            self._send_json(404, {"error": "Route introuvable."})
            return
        self._write_json()

    def do_PUT(self) -> None:
        path = urlsplit(self.path).path
        requirement_ids = item_ids(path)
        if requirement_ids:
            self._write_requirements_json(*requirement_ids)
            return
        match = FRAMING_ROUTE.fullmatch(path)
        if not match:
            self._send_json(404, {"error": "Route introuvable."})
            return
        self._write_json(unquote(match[1]))

    def _send_requirements_result(self, operation, success_status: int = 200) -> None:
        try:
            result = operation()
        except SQLiteBackupError as error:
            self._send_json(503, {"error": str(error)})
        except RequirementConflict as error:
            self._send_json(409, {"error": str(error)})
        except LookupError as error:
            self._send_json(404, {"error": str(error)})
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
        else:
            self._send_json(success_status, result)

    def _requirements_write_headers_are_valid(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is not None:
            try:
                origin_url = urlsplit(origin)
                request_host = urlsplit(f"//{self.headers.get('Host', '')}")
                origin_is_local = (
                    origin_url.scheme == "http"
                    and origin_url.username is None
                    and origin_url.password is None
                    and origin_url.hostname in {"localhost", "127.0.0.1", "::1"}
                    and origin_url.port == self.server.server_port
                    and not origin_url.path
                    and not origin_url.query
                    and not origin_url.fragment
                    and request_host.username is None
                    and request_host.password is None
                    and request_host.hostname == origin_url.hostname
                    and request_host.port == self.server.server_port
                    and not request_host.path
                    and not request_host.query
                    and not request_host.fragment
                )
            except ValueError:
                origin_is_local = False
            if not origin_is_local:
                self._send_json(403, {"error": "Origine de requête interdite."})
                return False

        media_type = self.headers.get("Content-Type", "").partition(";")[0].strip().lower()
        if media_type != "application/json":
            self._send_json(415, {"error": "Le Content-Type doit être application/json."})
            return False
        return True

    def _write_requirements_json(
        self, project_id: str, requirement_id: str | None = None
    ) -> None:
        if not self._requirements_write_headers_are_valid():
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 128_000:
                raise ValueError("La requête est vide ou trop volumineuse.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Le JSON envoyé est invalide."})
            return
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
            return

        if requirement_id is None:
            self._send_requirements_result(
                lambda: self.requirements_api.create(project_id, payload), 201
            )
        else:
            self._send_requirements_result(
                lambda: self.requirements_api.update(
                    project_id, requirement_id, payload
                )
            )

    def _write_json(self, project_id: str | None = None) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > (512_000 if project_id else 128_000):
                raise ValueError("La requête est vide ou trop volumineuse.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if project_id is None:
                result = self.store.create_project(payload)
            else:
                result = self.store.save_framing(project_id, payload)
        except FramingConflict as error:
            self._send_json(409, {"error": str(error)})
            return
        except SQLiteBackupError as error:
            self._send_json(503, {"error": str(error)})
            return
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Le JSON envoyé est invalide."})
            return
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
            return
        if result is None:
            self._send_json(404, {"error": "Projet introuvable."})
        else:
            self._send_json(200 if project_id else 201, result)

    def _serve_static(self, url_path: str) -> None:
        relative = unquote(url_path).lstrip("/") or "index.html"
        candidate = (WEB_ROOT / relative).resolve()
        try:
            candidate.relative_to(WEB_ROOT.resolve())
        except ValueError:
            self.send_error(403)
            return
        if not candidate.is_file():
            self.send_error(404)
            return
        body = candidate.read_bytes()
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format: str, *args: object) -> None:
        # Avoid noisy request logs; exceptions remain visible to the server process.
        return


def create_server(host: str = "127.0.0.1", port: int = 8765, database_path: str | Path | None = None):
    if database_path is None:
        data_root = os.environ.get("BRUME_OS_DATA_DIR")
        if data_root:
            data_dir = Path(data_root)
        else:
            local_app_data = os.environ.get("LOCALAPPDATA")
            data_dir = Path(local_app_data) / "BrumeOSStudio" if local_app_data else Path.home() / ".brume-os-studio"
        database_path = data_dir / "state.sqlite3"
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    use_lock = _DatabaseUseLock(database_path)
    use_lock.acquire()
    server = None
    try:
        server = _BrumeHTTPServer((host, port), BrumeRequestHandler, use_lock)
        server.store, server.requirements_api = _create_stores(database_path)  # type: ignore[attr-defined]
        return server
    except Exception:
        if server is not None:
            server.server_close()
        else:
            use_lock.release()
        raise


class _BrumeHTTPServer(ThreadingHTTPServer):
    def __init__(self, address, handler, use_lock: _DatabaseUseLock):
        self._use_lock = use_lock
        super().__init__(address, handler)

    def server_close(self) -> None:
        try:
            super().server_close()
        finally:
            self._use_lock.release()


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Démarrer le service local, ou restaurer une sauvegarde avec "
            "python -m src.server restore --database state.sqlite3 --backup chemin.backup, "
            "ou exporter un projet avec python -m src.server export --database state.sqlite3 "
            "--project-id ID --output projet.zip."
        )
    )
    commands = parser.add_subparsers(dest="command")
    restore_parser = commands.add_parser(
        "restore",
        help="Restaurer une sauvegarde locale après fermeture de Brume OS Studio.",
        description=(
            "La sauvegarde doit se trouver dans le dossier .backups associé à la base. "
            "La base active est refusée; son état courant est conservé comme sauvegarde de secours."
        ),
    )
    restore_parser.add_argument("--database", required=True, help="Fichier SQLite cible existant.")
    restore_parser.add_argument(
        "--backup", required=True, help="Fichier .backup local à restaurer."
    )
    export_parser = commands.add_parser(
        "export",
        help="Exporter l’état complet d’un seul projet dans une archive locale.",
        description=(
            "L’archive contient l’état SQLite rattaché au projet et sa conversation locale. "
            "La base active et le fichier de conversation source restent inchangés."
        ),
    )
    export_parser.add_argument("--database", required=True, help="Fichier SQLite source.")
    export_parser.add_argument("--project-id", required=True, help="Identifiant du projet à exporter.")
    export_parser.add_argument("--output", required=True, help="Archive ZIP de destination.")
    export_parser.add_argument(
        "--data-directory",
        help="Dossier de données local ; par défaut BRUME_OS_DATA_DIR ou le dossier BrumeOSStudio.",
    )
    arguments = parser.parse_args()
    if arguments.command == "export":
        try:
            export_project(
                arguments.database,
                arguments.project_id,
                arguments.output,
                data_directory=arguments.data_directory,
            )
        except ProjectExportError as error:
            parser.exit(2, f"Export refusé : {error}\n")
        print("Exportation réussie.")
        return
    if arguments.command == "restore":
        try:
            restore_database(arguments.database, arguments.backup)
        except SQLiteRestoreError as error:
            parser.exit(2, f"Restauration refusée : {error}\n")
        print("Restauration réussie. Copie de secours conservée.")
        return

    port = int(os.environ.get("BRUME_OS_PORT", "8765"))
    server = create_server(port=port)
    print(f"Brume OS Studio disponible sur http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt de Brume OS Studio.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
