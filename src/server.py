"""Local-only HTTP app and persistent project intake storage."""

from __future__ import annotations

import json
import mimetypes
import os
import re
import sqlite3
import threading
from contextlib import contextmanager
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from src.database_migrations import DatabaseMigrator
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
    server = ThreadingHTTPServer((host, port), BrumeRequestHandler)
    server.store, server.requirements_api = _create_stores(database_path)  # type: ignore[attr-defined]
    return server


def main() -> None:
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
