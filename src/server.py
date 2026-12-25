"""Local-only HTTP app and persistent project intake storage."""

from __future__ import annotations

import json
import mimetypes
import os
import sqlite3
from contextlib import contextmanager
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


PRIORITIES = {"mandatory", "wanted", "optional"}
CPU_TARGETS = {"intel_amd"}
BOOT_MODES = {"uefi", "bios_legacy"}
WEB_ROOT = Path(__file__).resolve().parent.parent / "web"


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


def validate_project(payload: object) -> dict:
    """Validate and normalize the first guided OS-project intake."""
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

    cpu_targets = _choice_list(payload.get("cpu_targets"), CPU_TARGETS, "la cible processeur")
    boot_modes = _choice_list(payload.get("boot_modes"), BOOT_MODES, "le mode de démarrage")

    raw_requirements = payload.get("requirements")
    if not isinstance(raw_requirements, list) or not raw_requirements:
        raise ValueError("Ajoute au moins une exigence obligatoire avec son critère d’acceptation.")

    requirements: list[dict[str, str]] = []
    for index, raw in enumerate(raw_requirements, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"L’exigence {index} est invalide.")
        title = _text(raw.get("title"))
        if not title:
            raise ValueError(f"Le titre de l’exigence {index} est obligatoire.")
        if len(title) > 200:
            raise ValueError(f"Le titre de l’exigence {index} dépasse 200 caractères.")

        priority = _text(raw.get("priority"))
        if priority not in PRIORITIES:
            raise ValueError(f"Choisis une priorité valide pour l’exigence {index}.")

        acceptance = _text(raw.get("acceptance"))
        if priority == "mandatory" and not acceptance:
            raise ValueError(
                f"Chaque exigence obligatoire doit avoir un critère d’acceptation vérifiable (exigence {index})."
            )
        if len(acceptance) > 2000:
            raise ValueError(f"Le critère de l’exigence {index} dépasse 2000 caractères.")

        requirements.append({"title": title, "priority": priority, "acceptance": acceptance})

    if not any(item["priority"] == "mandatory" for item in requirements):
        raise ValueError("Ajoute au moins une exigence obligatoire pour définir le gate V0.")

    return {
        "name": name,
        "mission": mission,
        "base_distribution": "arch",
        "cpu_targets": cpu_targets,
        "boot_modes": boot_modes,
        "requirements": requirements,
    }


class ProjectStore:
    """Small SQLite store; callers choose the path to keep state out of Git."""

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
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
        project = validate_project(payload)
        project_id = uuid.uuid4().hex[:12]
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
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
            rows = connection.execute("SELECT * FROM projects ORDER BY rowid DESC").fetchall()
        return [self._decode(row) for row in rows]

    def get_project(self, project_id: str) -> dict | None:
        with self._session() as connection:
            row = connection.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return self._decode(row) if row else None


class BrumeRequestHandler(BaseHTTPRequestHandler):
    server_version = "BrumeOSStudio/0.1"

    @property
    def store(self) -> ProjectStore:
        return self.server.store  # type: ignore[attr-defined]

    def _send_json(self, status: int, payload: object) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/api/health":
            self._send_json(200, {"status": "ok"})
            return
        if path == "/api/projects":
            self._send_json(200, {"projects": self.store.list_projects()})
            return
        if path.startswith("/api/projects/"):
            project_id = unquote(path.removeprefix("/api/projects/"))
            project = self.store.get_project(project_id)
            if project is None:
                self._send_json(404, {"error": "Projet introuvable."})
            else:
                self._send_json(200, project)
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/api/projects":
            self._send_json(404, {"error": "Route introuvable."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 128_000:
                raise ValueError("La requête est vide ou trop volumineuse.")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            project = self.store.create_project(payload)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Le JSON envoyé est invalide."})
            return
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
            return
        self._send_json(201, project)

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
    server.store = ProjectStore(database_path)  # type: ignore[attr-defined]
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
