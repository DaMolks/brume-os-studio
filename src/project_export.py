"""Export local d’un projet complet, sans modifier ses sources.

Commande documentée :
    python -m src.server export --database <state.sqlite3> --project-id <id> \
        --output <projet.zip> [--data-directory <dossier-local>]

L’archive contient une base SQLite limitée au projet choisi, le fichier de
conversation locale associé et un manifeste. Les fichiers de conversation sont
lus dans ``AtelierConversations`` sous ``BRUME_OS_DATA_DIR`` ou, par défaut,
``%LOCALAPPDATA%/BrumeOSStudio``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
import zipfile
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


class ProjectExportError(RuntimeError):
    """L’export a été refusé ou interrompu sans remplacer ses sources."""


BeforeInstallHook = Callable[[Path, Path], None]
_SENSITIVE_COLUMN = re.compile(
    r"(?:password|passwd|secret|credential|token|authorization|cookie|"
    r"private[_-]?key|(?:api|access|refresh)[_-]?key)",
    re.IGNORECASE,
)
_SECRET_PATTERNS = (
    re.compile(
        r"(?i)\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|"
        r"password|passwd|secret|authorization)\b\s*[:=]\s*['\"]?[A-Za-z0-9/+_.=-]{8,}"
    ),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


@dataclass(frozen=True)
class _TableDefinition:
    name: str
    create_sql: str
    columns: tuple[str, ...]
    primary_key: tuple[str, ...]
    rowid_alias: str | None
    rowid_key: str | None


@dataclass(frozen=True)
class _ForeignKey:
    child_table: str
    parent_table: str
    child_columns: tuple[str, ...]
    parent_columns: tuple[str, ...]


def _quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _data_root(data_directory: str | Path | None) -> Path:
    if data_directory is not None:
        return Path(data_directory)
    configured = os.environ.get("BRUME_OS_DATA_DIR")
    if configured:
        return Path(configured)
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "BrumeOSStudio"
    return Path.home() / ".brume-os-studio"


def _check_text_for_secrets(value: str) -> None:
    if any(pattern.search(value) for pattern in _SECRET_PATTERNS):
        raise ProjectExportError("Un contenu ressemblant à un secret a été détecté ; export refusé.")


def _check_value_for_secrets(value: object, field: str | None = None) -> None:
    if field is not None and _SENSITIVE_COLUMN.search(field):
        raise ProjectExportError("Un champ sensible a été détecté ; export refusé.")
    if isinstance(value, str):
        _check_text_for_secrets(value)
    elif isinstance(value, dict):
        for key, nested in value.items():
            _check_value_for_secrets(nested, key if isinstance(key, str) else None)
    elif isinstance(value, (list, tuple)):
        for nested in value:
            _check_value_for_secrets(nested)


def _read_conversation(data_root: Path, project_id: str) -> tuple[str, bytes]:
    digest = hashlib.sha256(project_id.encode("utf-8")).hexdigest().upper()
    member = f"AtelierConversations/{digest}.json"
    conversation_directory = data_root / "AtelierConversations"
    conversation_path = conversation_directory / f"{digest}.json"
    if conversation_directory.is_symlink() or conversation_path.is_symlink():
        raise ProjectExportError("Le fichier local de conversation n’est pas sûr.")
    if not conversation_path.exists():
        document = {"project_id": project_id, "messages": [], "draft": ""}
        content = (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        return member, content
    try:
        content = conversation_path.read_bytes()
        document = json.loads(content.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ProjectExportError("La conversation locale est illisible ; export refusé.") from error
    if not isinstance(document, dict) or document.get("project_id") != project_id:
        raise ProjectExportError("La conversation locale ne correspond pas au projet.")
    messages = document.get("messages", [])
    draft = document.get("draft", "")
    if messages is not None and not isinstance(messages, list):
        raise ProjectExportError("Le contenu de la conversation locale est invalide.")
    if draft is not None and not isinstance(draft, str):
        raise ProjectExportError("Le brouillon local de conversation est invalide.")
    if messages is not None:
        for message in messages:
            if (
                not isinstance(message, dict)
                or message.get("role") not in {"user", "assistant"}
                or not isinstance(message.get("text"), str)
            ):
                raise ProjectExportError("Un message local est invalide ; export refusé.")
    _check_value_for_secrets(document)
    return member, content


def _table_definitions(connection: sqlite3.Connection) -> tuple[list[_TableDefinition], list[tuple[str, str]]]:
    objects = connection.execute(
        """SELECT type, name, sql FROM sqlite_master
           WHERE type IN ('table', 'index', 'trigger', 'view')
             AND name NOT LIKE 'sqlite_%' AND sql IS NOT NULL
           ORDER BY type, name"""
    ).fetchall()
    table_definitions: list[_TableDefinition] = []
    schema_objects: list[tuple[str, str]] = []
    for object_type, name, sql in objects:
        if object_type != "table":
            schema_objects.append((object_type, sql))
            continue
        if re.search(r"\bCREATE\s+VIRTUAL\s+TABLE\b", sql, re.IGNORECASE):
            raise ProjectExportError("Une table virtuelle empêche un export SQLite complet.")
        info = connection.execute(f"PRAGMA table_info({_quote(name)})").fetchall()
        columns = tuple(row[1] for row in info)
        primary_key = tuple(
            row[1] for row in sorted((row for row in info if row[5]), key=lambda row: row[5])
        )
        rowid_alias = None
        rowid_key = None
        if not primary_key:
            rowid_alias = next(
                (alias for alias in ("rowid", "_rowid_", "oid") if alias not in columns),
                None,
            )
            if rowid_alias is None:
                raise ProjectExportError("Une table projet n’a pas d’identifiant exportable.")
            rowid_key = "__brume_export_rowid__"
            while rowid_key in columns:
                rowid_key += "_"
        table_definitions.append(
            _TableDefinition(name, sql, columns, primary_key, rowid_alias, rowid_key)
        )
    return table_definitions, schema_objects


def _foreign_keys(
    connection: sqlite3.Connection,
    definitions: dict[str, _TableDefinition],
) -> list[_ForeignKey]:
    result: list[_ForeignKey] = []
    for table_name, definition in definitions.items():
        rows = connection.execute(f"PRAGMA foreign_key_list({_quote(table_name)})").fetchall()
        grouped: dict[int, list[sqlite3.Row]] = defaultdict(list)
        for row in rows:
            grouped[row[0]].append(row)
        for group in grouped.values():
            group.sort(key=lambda row: row[1])
            parent_table = group[0][2]
            parent_columns = tuple(row[4] for row in group)
            if any(column is None for column in parent_columns):
                parent_definition = definitions.get(parent_table)
                if parent_definition is None or not parent_definition.primary_key:
                    raise ProjectExportError("Une dépendance SQLite ne peut pas être résolue.")
                parent_columns = parent_definition.primary_key
            child_columns = tuple(row[3] for row in group)
            if parent_table not in definitions or len(child_columns) != len(parent_columns):
                raise ProjectExportError("Une dépendance SQLite est incomplète.")
            result.append(
                _ForeignKey(table_name, parent_table, child_columns, parent_columns)
            )
    return result


def _select_rows(
    connection: sqlite3.Connection,
    definition: _TableDefinition,
    filters: tuple[tuple[str, object], ...] = (),
) -> list[dict]:
    if filters:
        where_clause = " AND ".join(f"{_quote(column)} = ?" for column, _ in filters)
        parameters = tuple(value for _, value in filters)
    else:
        where_clause = ""
        parameters = ()
    rowid_projection = (
        f"{_quote(definition.rowid_alias)} AS {_quote(definition.rowid_key)}, "
        if definition.rowid_alias is not None
        else ""
    )
    query = (
        f"SELECT {rowid_projection}* FROM {_quote(definition.name)}"
        + (f" WHERE {where_clause}" if where_clause else "")
    )
    return [dict(row) for row in connection.execute(query, parameters).fetchall()]


def _row_identity(definition: _TableDefinition, row: dict) -> tuple:
    if definition.primary_key:
        return tuple(row[column] for column in definition.primary_key)
    if definition.rowid_key is None:
        raise ProjectExportError("Une ligne SQLite n’a pas d’identifiant exportable.")
    return (row[definition.rowid_key],)


def _copy_project_rows(
    source: sqlite3.Connection,
    destination: sqlite3.Connection,
    project_id: str,
    definitions: list[_TableDefinition],
    schema_objects: list[tuple[str, str]],
) -> None:
    by_name = {definition.name: definition for definition in definitions}
    project_definition = by_name.get("projects")
    if project_definition is None or "id" not in project_definition.columns:
        raise ProjectExportError("La base locale ne contient pas le registre des projets.")
    project_rows = _select_rows(source, project_definition, (("id", project_id),))
    if not project_rows:
        raise ProjectExportError("Projet introuvable dans la base locale.")
    if len(project_rows) != 1:
        raise ProjectExportError("L’identifiant du projet n’est pas unique dans la base locale.")

    selected: dict[str, dict[tuple, dict]] = {name: {} for name in by_name}

    def add_row(table_name: str, row: dict) -> bool:
        definition = by_name[table_name]
        if "project_id" in definition.columns and row.get("project_id") not in (None, project_id):
            raise ProjectExportError("Une dépendance renvoie vers un autre projet ; export refusé.")
        _check_value_for_secrets(row)
        identity = _row_identity(definition, row)
        if identity in selected[table_name]:
            return False
        selected[table_name][identity] = row
        return True

    add_row("projects", project_rows[0])
    for definition in definitions:
        if definition.name != "projects" and "project_id" in definition.columns:
            for row in _select_rows(source, definition, (("project_id", project_id),)):
                add_row(definition.name, row)

    foreign_keys = _foreign_keys(source, by_name)
    while True:
        count_before = sum(len(rows) for rows in selected.values())
        for foreign_key in foreign_keys:
            parent_definition = by_name[foreign_key.parent_table]
            child_definition = by_name[foreign_key.child_table]
            for parent_row in list(selected[foreign_key.parent_table].values()):
                values = tuple(parent_row[column] for column in foreign_key.parent_columns)
                if any(value is None for value in values):
                    continue
                filters = tuple(zip(foreign_key.child_columns, values))
                for child_row in _select_rows(source, child_definition, filters):
                    add_row(foreign_key.child_table, child_row)
            for child_row in list(selected[foreign_key.child_table].values()):
                values = tuple(child_row[column] for column in foreign_key.child_columns)
                if any(value is None for value in values):
                    continue
                filters = tuple(zip(foreign_key.parent_columns, values))
                for parent_row in _select_rows(source, parent_definition, filters):
                    add_row(foreign_key.parent_table, parent_row)
        if sum(len(rows) for rows in selected.values()) == count_before:
            break

    for definition in definitions:
        destination.execute(definition.create_sql)
    for definition in definitions:
        for row in selected[definition.name].values():
            insert_columns = list(definition.columns)
            values = [row[column] for column in definition.columns]
            if definition.rowid_alias is not None and definition.rowid_key is not None:
                insert_columns.insert(0, definition.rowid_alias)
                values.insert(0, row[definition.rowid_key])
            placeholders = ", ".join("?" for _ in values)
            columns_sql = ", ".join(_quote(column) for column in insert_columns)
            destination.execute(
                f"INSERT INTO {_quote(definition.name)} ({columns_sql}) VALUES ({placeholders})",
                values,
            )
    for object_type in ("index", "trigger", "view"):
        for current_type, sql in schema_objects:
            if current_type == object_type:
                destination.execute(sql)


def _write_project_database(
    database_path: Path,
    project_id: str,
    destination_path: Path,
) -> None:
    source_uri = f"{database_path.resolve().as_uri()}?mode=ro"
    source = None
    destination = None
    try:
        source = sqlite3.connect(source_uri, uri=True, timeout=10)
        source.row_factory = sqlite3.Row
        source.execute("PRAGMA query_only = ON")
        source.execute("BEGIN")
        integrity = source.execute("PRAGMA integrity_check").fetchall()
        if len(integrity) != 1 or integrity[0][0] != "ok":
            raise ProjectExportError("La base SQLite source ne passe pas le contrôle d’intégrité.")
        definitions, schema_objects = _table_definitions(source)
        destination = sqlite3.connect(destination_path, timeout=10)
        destination.execute("PRAGMA foreign_keys = OFF")
        _copy_project_rows(source, destination, project_id, definitions, schema_objects)
        user_version = source.execute("PRAGMA user_version").fetchone()[0]
        application_id = source.execute("PRAGMA application_id").fetchone()[0]
        destination.execute(f"PRAGMA user_version = {int(user_version)}")
        destination.execute(f"PRAGMA application_id = {int(application_id)}")
        destination.commit()
        violations = destination.execute("PRAGMA foreign_key_check").fetchall()
        exported_integrity = destination.execute("PRAGMA integrity_check").fetchall()
        if violations or exported_integrity != [("ok",)]:
            raise ProjectExportError("La copie SQLite exportée ne passe pas les contrôles d’intégrité.")
    except ProjectExportError:
        if destination is not None and destination.in_transaction:
            destination.rollback()
        raise
    except (OSError, sqlite3.DatabaseError, KeyError, TypeError, ValueError) as error:
        if destination is not None and destination.in_transaction:
            destination.rollback()
        raise ProjectExportError("L’état SQLite du projet n’a pas pu être exporté.") from error
    finally:
        if destination is not None:
            destination.close()
        if source is not None:
            source.close()


def export_project(
    database_path: str | Path,
    project_id: str,
    output_path: str | Path,
    *,
    data_directory: str | Path | None = None,
    before_install: BeforeInstallHook | None = None,
) -> Path:
    """Construit une archive atomique avec uniquement l’état d’un projet."""
    source_path = Path(database_path)
    destination_path = Path(output_path)
    if not isinstance(project_id, str) or not project_id.strip():
        raise ProjectExportError("L’identifiant du projet est obligatoire.")
    if source_path.is_symlink() or not source_path.is_file() or source_path.stat().st_size == 0:
        raise ProjectExportError("La base SQLite source est absente ou non sûre.")
    if destination_path.is_symlink() or destination_path.exists() and destination_path.is_dir():
        raise ProjectExportError("La destination d’export n’est pas un fichier sûr.")
    try:
        if source_path.resolve() == destination_path.resolve(strict=False):
            raise ProjectExportError("La destination ne peut pas remplacer la base source.")
    except OSError as error:
        raise ProjectExportError("Le chemin de destination est inaccessible.") from error

    data_root = _data_root(data_directory)
    conversation_member, conversation_bytes = _read_conversation(data_root, project_id)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_archive = None
    try:
        with tempfile.TemporaryDirectory(
            prefix=".brume-project-export-", dir=destination_path.parent
        ) as temporary_directory:
            temporary_database = Path(temporary_directory) / "state.sqlite3"
            _write_project_database(source_path, project_id, temporary_database)
            descriptor, temporary_name = tempfile.mkstemp(
                prefix=f".{destination_path.name}.", suffix=".tmp", dir=destination_path.parent
            )
            os.close(descriptor)
            temporary_archive = Path(temporary_name)
            manifest = {
                "format": "brume-project-export",
                "version": 1,
                "project_id": project_id,
                "database": "state.sqlite3",
                "conversation": conversation_member,
            }
            with zipfile.ZipFile(
                temporary_archive, mode="w", compression=zipfile.ZIP_DEFLATED
            ) as archive:
                archive.writestr(
                    "manifest.json",
                    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                )
                archive.write(temporary_database, "state.sqlite3")
                archive.writestr(conversation_member, conversation_bytes)
            with zipfile.ZipFile(temporary_archive, mode="r") as archive:
                if archive.testzip() is not None:
                    raise ProjectExportError("L’archive temporaire ne passe pas son contrôle.")
                if set(archive.namelist()) != {
                    "manifest.json",
                    "state.sqlite3",
                    conversation_member,
                }:
                    raise ProjectExportError("Le contenu de l’archive temporaire est incomplet.")
            if before_install is not None:
                before_install(temporary_archive, destination_path)
            os.replace(temporary_archive, destination_path)
            temporary_archive = None
        return destination_path
    except ProjectExportError:
        raise
    except Exception as error:
        raise ProjectExportError("Export interrompu ; les sources et la destination sont conservées.") from error
    finally:
        if temporary_archive is not None:
            try:
                temporary_archive.unlink(missing_ok=True)
            except OSError:
                pass
