"""SQLite contract for project-scoped, revisioned requirements.

Public operations are exposed by :class:`RequirementsStore`: create/list/get,
update with an expected revision, validate/reopen, soft-delete, append a relation,
preview and record impact, and inspect immutable history. The caller supplies
the same database path as ``ProjectStore``; this module owns only its
requirements tables and does not change the HTTP server.
"""

from __future__ import annotations

import json
import sqlite3
import unicodedata
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


PRIORITIES = {"mandatory", "wanted", "optional"}
RELATION_TYPES = {"depends_on", "incompatible_with"}


class RequirementConflict(Exception):
    """The requirement changed after the caller last read its revision."""


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _normalized_key(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


def _required_text(value: object, field: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Le champ {field} doit être un texte.")
    result = value.strip()
    if not result:
        raise ValueError(f"Le champ {field} est obligatoire.")
    if len(result) > max_length:
        raise ValueError(f"Le champ {field} dépasse {max_length} caractères.")
    return result


def _optional_text(value: object, field: str, max_length: int) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"Le champ {field} doit être un texte.")
    result = value.strip()
    if len(result) > max_length:
        raise ValueError(f"Le champ {field} dépasse {max_length} caractères.")
    return result


def _validate_payload(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("L’exigence doit être un objet valide.")

    title = _required_text(payload.get("title"), "titre", 200)
    category = _required_text(payload.get("category"), "catégorie", 100)
    description = _optional_text(payload.get("description", ""), "description", 4000)
    priority = payload.get("priority")
    if not isinstance(priority, str) or priority not in PRIORITIES:
        raise ValueError("Choisis une priorité valide : mandatory, wanted ou optional.")

    raw_criteria = payload.get("acceptance_criteria", [])
    if not isinstance(raw_criteria, list):
        raise ValueError("Les critères d’acceptation doivent être une liste de textes.")
    if len(raw_criteria) > 100:
        raise ValueError("Une exigence ne peut pas contenir plus de 100 critères.")
    criteria: list[str] = []
    criterion_keys: set[str] = set()
    for index, raw_criterion in enumerate(raw_criteria, start=1):
        criterion = _required_text(raw_criterion, f"critère {index}", 2000)
        criterion_key = _normalized_key(criterion)
        if criterion_key in criterion_keys:
            raise ValueError("Un critère d’acceptation en doublon a été fourni.")
        criterion_keys.add(criterion_key)
        criteria.append(criterion)
    if priority == "mandatory" and not criteria:
        raise ValueError("Une exigence obligatoire doit avoir au moins un critère d’acceptation.")

    return {
        "title": title,
        "title_key": _normalized_key(title),
        "category": category,
        "description": description,
        "priority": priority,
        "acceptance_criteria": criteria,
    }


def _validate_expected_revision(revision: object) -> int:
    if type(revision) is not int or revision < 1:
        raise ValueError("La révision attendue doit être un entier positif.")
    return revision


def _validate_change_note(change_note: object) -> str | None:
    if change_note is None:
        return None
    if not isinstance(change_note, str):
        raise ValueError("La note de modification doit être un texte.")
    result = change_note.strip()
    if len(result) > 1000:
        raise ValueError("La note de modification dépasse 1000 caractères.")
    return result or None


class RequirementsStore:
    """Project-scoped SQLite repository for requirements and their history.

    ``database_path`` must point to a database initialized by ``ProjectStore``.
    Method results are plain dictionaries for the local API adapter. The
    requirement's integer ``revision`` is optimistic-concurrency state; callers
    pass it back as ``expected_revision`` on updates and soft deletion.
    """

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._session() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS requirements (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    title_key TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL,
                    priority TEXT NOT NULL CHECK (priority IN ('mandatory', 'wanted', 'optional')),
                    acceptance_criteria_json TEXT NOT NULL,
                    revision INTEGER NOT NULL CHECK (revision > 0),
                    validation_status TEXT NOT NULL DEFAULT 'draft'
                        CHECK (validation_status IN ('draft', 'validated')),
                    validated_revision INTEGER,
                    validated_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    deleted_at TEXT,
                    UNIQUE (project_id, id)
                )"""
            )
            connection.execute(
                """CREATE UNIQUE INDEX IF NOT EXISTS requirements_active_title
                   ON requirements(project_id, title_key) WHERE deleted_at IS NULL"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS requirement_revisions (
                    project_id TEXT NOT NULL,
                    requirement_id TEXT NOT NULL,
                    revision INTEGER NOT NULL CHECK (revision > 0),
                    action TEXT NOT NULL CHECK (
                        action IN (
                            'created', 'updated', 'deleted', 'relation_added',
                            'validated', 'reopened'
                        )
                    ),
                    change_note TEXT,
                    impact_json TEXT NOT NULL DEFAULT '{}',
                    snapshot_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (project_id, requirement_id, revision),
                    FOREIGN KEY (project_id, requirement_id)
                        REFERENCES requirements(project_id, id) ON DELETE CASCADE
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS requirement_relations (
                    project_id TEXT NOT NULL,
                    source_requirement_id TEXT NOT NULL,
                    target_requirement_id TEXT NOT NULL,
                    relation_type TEXT NOT NULL CHECK (
                        relation_type IN ('depends_on', 'incompatible_with')
                    ),
                    created_at TEXT NOT NULL,
                    CHECK (source_requirement_id <> target_requirement_id),
                    CHECK (
                        relation_type <> 'incompatible_with'
                        OR source_requirement_id < target_requirement_id
                    ),
                    UNIQUE (project_id, source_requirement_id, target_requirement_id, relation_type),
                    FOREIGN KEY (project_id, source_requirement_id)
                        REFERENCES requirements(project_id, id) ON DELETE CASCADE,
                    FOREIGN KEY (project_id, target_requirement_id)
                        REFERENCES requirements(project_id, id) ON DELETE CASCADE
                )"""
            )
            connection.execute(
                """CREATE INDEX IF NOT EXISTS requirement_relations_target
                   ON requirement_relations(project_id, target_requirement_id)"""
            )

    @staticmethod
    def _ensure_project(connection: sqlite3.Connection, project_id: str) -> None:
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("L’identifiant du projet est obligatoire.")
        row = connection.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            raise LookupError("Projet introuvable.")

    @staticmethod
    def _requirement_row(
        connection: sqlite3.Connection,
        project_id: str,
        requirement_id: str,
        *,
        include_deleted: bool = False,
    ) -> sqlite3.Row | None:
        if not isinstance(requirement_id, str) or not requirement_id.strip():
            raise ValueError("L’identifiant de l’exigence est obligatoire.")
        query = "SELECT * FROM requirements WHERE project_id = ? AND id = ?"
        if not include_deleted:
            query += " AND deleted_at IS NULL"
        return connection.execute(query, (project_id, requirement_id)).fetchone()

    @staticmethod
    def _relations_for(connection: sqlite3.Connection, requirement_id: str) -> list[dict]:
        rows = connection.execute(
            """SELECT project_id, source_requirement_id, target_requirement_id,
                      relation_type, created_at
               FROM requirement_relations
               WHERE source_requirement_id = ? OR target_requirement_id = ?
               ORDER BY relation_type, source_requirement_id, target_requirement_id""",
            (requirement_id, requirement_id),
        ).fetchall()
        return [dict(row) for row in rows]

    @classmethod
    def _snapshot(cls, connection: sqlite3.Connection, row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "title": row["title"],
            "category": row["category"],
            "description": row["description"],
            "priority": row["priority"],
            "acceptance_criteria": json.loads(row["acceptance_criteria_json"]),
            "revision": row["revision"],
            "validation_status": row["validation_status"],
            "validated_revision": row["validated_revision"],
            "validated_at": row["validated_at"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "deleted_at": row["deleted_at"],
            "relations": cls._relations_for(connection, row["id"]),
        }

    @classmethod
    def _record_revision(
        cls,
        connection: sqlite3.Connection,
        project_id: str,
        requirement_id: str,
        action: str,
        change_note: str | None,
        impact: dict | None = None,
    ) -> dict:
        row = cls._requirement_row(
            connection, project_id, requirement_id, include_deleted=True
        )
        if row is None:
            raise LookupError("Exigence introuvable.")
        snapshot = cls._snapshot(connection, row)
        created_at = _timestamp()
        connection.execute(
            """INSERT INTO requirement_revisions (
                   project_id, requirement_id, revision, action,
                   change_note, impact_json, snapshot_json, created_at
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                project_id,
                requirement_id,
                row["revision"],
                action,
                change_note,
                json.dumps(impact or {}, ensure_ascii=False),
                json.dumps(snapshot, ensure_ascii=False),
                created_at,
            ),
        )
        return snapshot

    @classmethod
    def _advance_revision(
        cls,
        connection: sqlite3.Connection,
        project_id: str,
        requirement_id: str,
        action: str,
        change_note: str | None,
        *,
        deleted_at: str | None = None,
    ) -> dict:
        now = _timestamp()
        if deleted_at is None:
            connection.execute(
                """UPDATE requirements SET revision = revision + 1, updated_at = ?
                   WHERE project_id = ? AND id = ? AND deleted_at IS NULL""",
                (now, project_id, requirement_id),
            )
        else:
            connection.execute(
                """UPDATE requirements
                   SET revision = revision + 1, updated_at = ?, deleted_at = ?
                   WHERE project_id = ? AND id = ? AND deleted_at IS NULL""",
                (now, deleted_at, project_id, requirement_id),
            )
        return cls._record_revision(
            connection, project_id, requirement_id, action, change_note
        )

    @staticmethod
    def _build_impact(
        connection: sqlite3.Connection,
        project_id: str,
        current: sqlite3.Row,
        content: dict,
    ) -> dict:
        current_values = {
            "title": current["title"],
            "category": current["category"],
            "description": current["description"],
            "priority": current["priority"],
            "acceptance_criteria": json.loads(current["acceptance_criteria_json"]),
        }
        changed_fields = [
            field
            for field in (
                "title",
                "category",
                "description",
                "priority",
                "acceptance_criteria",
            )
            if current_values[field] != content[field]
        ]

        direct_rows = connection.execute(
            """SELECT dependent.id, dependent.title, dependent.revision,
                      dependent.validation_status, dependent.validated_revision
               FROM requirement_relations AS relation
               JOIN requirements AS dependent
                 ON dependent.project_id = relation.project_id
                AND dependent.id = relation.source_requirement_id
               WHERE relation.project_id = ? AND relation.relation_type = 'depends_on'
                 AND relation.target_requirement_id = ? AND dependent.deleted_at IS NULL
               ORDER BY dependent.id""",
            (project_id, current["id"]),
        ).fetchall()
        all_dependent_rows = connection.execute(
            """WITH RECURSIVE impacted(requirement_id) AS (
                   SELECT relation.source_requirement_id
                   FROM requirement_relations AS relation
                   JOIN requirements AS dependent
                     ON dependent.project_id = relation.project_id
                    AND dependent.id = relation.source_requirement_id
                   WHERE relation.project_id = ? AND relation.relation_type = 'depends_on'
                     AND relation.target_requirement_id = ? AND dependent.deleted_at IS NULL
                   UNION
                   SELECT relation.source_requirement_id
                   FROM requirement_relations AS relation
                   JOIN impacted ON relation.target_requirement_id = impacted.requirement_id
                   JOIN requirements AS dependent
                     ON dependent.project_id = relation.project_id
                    AND dependent.id = relation.source_requirement_id
                   WHERE relation.project_id = ? AND relation.relation_type = 'depends_on'
                     AND dependent.deleted_at IS NULL
               )
               SELECT requirement.id, requirement.title, requirement.revision,
                      requirement.validation_status, requirement.validated_revision
               FROM impacted
               JOIN requirements AS requirement ON requirement.id = impacted.requirement_id
               WHERE requirement.project_id = ? AND requirement.deleted_at IS NULL
               ORDER BY requirement.id""",
            (project_id, current["id"], project_id, project_id),
        ).fetchall()
        direct_ids = {row["id"] for row in direct_rows}

        incompatible_rows = connection.execute(
            """SELECT affected.id, affected.title, affected.revision,
                      affected.validation_status, affected.validated_revision
               FROM requirement_relations AS relation
               JOIN requirements AS affected
                 ON affected.project_id = relation.project_id
                AND affected.id = CASE
                    WHEN relation.source_requirement_id = ?
                    THEN relation.target_requirement_id
                    ELSE relation.source_requirement_id
                END
               WHERE relation.project_id = ? AND relation.relation_type = 'incompatible_with'
                 AND (relation.source_requirement_id = ? OR relation.target_requirement_id = ?)
                 AND affected.deleted_at IS NULL
               ORDER BY affected.id""",
            (current["id"], project_id, current["id"], current["id"]),
        ).fetchall()

        return {
            "requirement_id": current["id"],
            "revision_before": current["revision"],
            "changed_fields": changed_fields,
            "direct_dependents": [dict(row) for row in direct_rows],
            "transitive_dependents": [
                dict(row) for row in all_dependent_rows if row["id"] not in direct_ids
            ],
            "incompatible_requirements": [dict(row) for row in incompatible_rows],
        }

    def analyze_impact(
        self,
        project_id: str,
        requirement_id: str,
        payload: object,
        *,
        expected_revision: int,
    ) -> dict:
        """Preview changed fields and related requirements without writing state."""
        content = _validate_payload(payload)
        expected_revision = _validate_expected_revision(expected_revision)
        with self._session() as connection:
            connection.execute("BEGIN")
            self._ensure_project(connection, project_id)
            current = self._requirement_row(connection, project_id, requirement_id)
            if current is None:
                raise LookupError("Exigence introuvable.")
            if current["revision"] != expected_revision:
                raise RequirementConflict(
                    "L’exigence a changé depuis sa lecture; recharge-la avant d’analyser son impact."
                )
            return self._build_impact(connection, project_id, current, content)

    def create_requirement(self, project_id: str, payload: object) -> dict:
        """Create revision 1 under an existing project and return its snapshot."""
        content = _validate_payload(payload)
        requirement_id = f"REQ-{uuid.uuid4().hex.upper()}"
        now = _timestamp()
        try:
            with self._session() as connection:
                connection.execute("BEGIN IMMEDIATE")
                self._ensure_project(connection, project_id)
                duplicate = connection.execute(
                    """SELECT 1 FROM requirements
                       WHERE project_id = ? AND title_key = ? AND deleted_at IS NULL""",
                    (project_id, content["title_key"]),
                ).fetchone()
                if duplicate:
                    raise ValueError("Une exigence de même titre existe déjà (doublon).")
                connection.execute(
                    """INSERT INTO requirements (
                           id, project_id, title, title_key, category, description,
                           priority, acceptance_criteria_json, revision,
                           created_at, updated_at, deleted_at
                       ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, NULL)""",
                    (
                        requirement_id,
                        project_id,
                        content["title"],
                        content["title_key"],
                        content["category"],
                        content["description"],
                        content["priority"],
                        json.dumps(content["acceptance_criteria"], ensure_ascii=False),
                        now,
                        now,
                    ),
                )
                return self._record_revision(
                    connection, project_id, requirement_id, "created", None
                )
        except sqlite3.IntegrityError as error:
            if "requirements.project_id, requirements.title_key" in str(error):
                raise ValueError("Une exigence de même titre existe déjà (doublon).") from error
            raise

    def get_requirement(
        self, project_id: str, requirement_id: str, *, include_deleted: bool = False
    ) -> dict | None:
        with self._session() as connection:
            self._ensure_project(connection, project_id)
            row = self._requirement_row(
                connection, project_id, requirement_id, include_deleted=include_deleted
            )
            return self._snapshot(connection, row) if row is not None else None

    def list_requirements(self, project_id: str, *, include_deleted: bool = False) -> list[dict]:
        with self._session() as connection:
            self._ensure_project(connection, project_id)
            query = "SELECT * FROM requirements WHERE project_id = ?"
            if not include_deleted:
                query += " AND deleted_at IS NULL"
            query += " ORDER BY created_at, id"
            rows = connection.execute(query, (project_id,)).fetchall()
            return [self._snapshot(connection, row) for row in rows]

    def search_requirements(
        self,
        project_id: str,
        *,
        text: str | None = None,
        priority: str | None = None,
    ) -> list[dict]:
        """Search active requirements by normalized text and optional priority."""
        if text is not None and not isinstance(text, str):
            raise ValueError("Le texte recherché doit être un texte.")
        if priority is not None:
            if not isinstance(priority, str):
                raise ValueError("La priorité recherchée doit être un texte.")
            priority = priority.strip()
            if not priority:
                priority = None
            elif priority not in PRIORITIES:
                raise ValueError("Choisis une priorité valide : mandatory, wanted ou optional.")

        normalized_text = _normalized_key(text) if text is not None else ""
        results = []
        for requirement in self.list_requirements(project_id):
            if priority is not None and requirement["priority"] != priority:
                continue
            if normalized_text:
                searchable_text = (
                    requirement["title"],
                    requirement["category"],
                    requirement["description"],
                    *requirement["acceptance_criteria"],
                )
                if not any(
                    normalized_text in _normalized_key(value)
                    for value in searchable_text
                ):
                    continue
            results.append(requirement)
        return results

    def update_requirement(
        self,
        project_id: str,
        requirement_id: str,
        payload: object,
        *,
        expected_revision: int,
        change_note: str | None = None,
    ) -> dict:
        """Replace editable fields and append a new immutable content revision."""
        content = _validate_payload(payload)
        expected_revision = _validate_expected_revision(expected_revision)
        note = _validate_change_note(change_note)
        try:
            with self._session() as connection:
                connection.execute("BEGIN IMMEDIATE")
                self._ensure_project(connection, project_id)
                current = self._requirement_row(connection, project_id, requirement_id)
                if current is None:
                    raise LookupError("Exigence introuvable.")
                if current["revision"] != expected_revision:
                    raise RequirementConflict(
                        "L’exigence a changé depuis sa lecture; recharge-la avant de modifier."
                    )
                if current["validation_status"] == "validated":
                    raise ValueError(
                        "Une exigence validée est verrouillée; rouvre-la avant de la modifier."
                    )
                duplicate = connection.execute(
                    """SELECT 1 FROM requirements
                       WHERE project_id = ? AND title_key = ? AND id <> ?
                         AND deleted_at IS NULL""",
                    (project_id, content["title_key"], requirement_id),
                ).fetchone()
                if duplicate:
                    raise ValueError("Une exigence de même titre existe déjà (doublon).")
                impact = self._build_impact(connection, project_id, current, content)
                connection.execute(
                    """UPDATE requirements SET
                           title = ?, title_key = ?, category = ?, description = ?,
                           priority = ?, acceptance_criteria_json = ?,
                           revision = revision + 1, updated_at = ?
                       WHERE project_id = ? AND id = ? AND revision = ?
                         AND deleted_at IS NULL""",
                    (
                        content["title"],
                        content["title_key"],
                        content["category"],
                        content["description"],
                        content["priority"],
                        json.dumps(content["acceptance_criteria"], ensure_ascii=False),
                        _timestamp(),
                        project_id,
                        requirement_id,
                        expected_revision,
                    ),
                )
                if connection.execute("SELECT changes()").fetchone()[0] != 1:
                    raise RequirementConflict("La révision de l’exigence a changé.")
                return self._record_revision(
                    connection,
                    project_id,
                    requirement_id,
                    "updated",
                    note,
                    impact=impact,
                )
        except sqlite3.IntegrityError as error:
            if "requirements.project_id, requirements.title_key" in str(error):
                raise ValueError("Une exigence de même titre existe déjà (doublon).") from error
            raise

    def delete_requirement(
        self,
        project_id: str,
        requirement_id: str,
        *,
        expected_revision: int,
        change_note: str | None = None,
    ) -> dict:
        """Soft-delete a requirement while retaining its revisions and relations."""
        expected_revision = _validate_expected_revision(expected_revision)
        note = _validate_change_note(change_note)
        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._ensure_project(connection, project_id)
            current = self._requirement_row(connection, project_id, requirement_id)
            if current is None:
                raise LookupError("Exigence introuvable.")
            if current["revision"] != expected_revision:
                raise RequirementConflict(
                    "L’exigence a changé depuis sa lecture; recharge-la avant de la retirer."
                )
            if current["validation_status"] == "validated":
                raise ValueError(
                    "Une exigence validée est verrouillée; rouvre-la avant de la retirer."
                )
            deleted_at = _timestamp()
            connection.execute(
                """UPDATE requirements
                   SET revision = revision + 1, updated_at = ?, deleted_at = ?
                   WHERE project_id = ? AND id = ? AND revision = ?
                     AND deleted_at IS NULL""",
                (deleted_at, deleted_at, project_id, requirement_id, expected_revision),
            )
            if connection.execute("SELECT changes()").fetchone()[0] != 1:
                raise RequirementConflict("La révision de l’exigence a changé.")
            return self._record_revision(
                connection, project_id, requirement_id, "deleted", note
            )

    def validate_requirement(
        self,
        project_id: str,
        requirement_id: str,
        *,
        expected_revision: int,
        change_note: str | None = None,
    ) -> dict:
        """Lock the current content as validated and append an immutable snapshot."""
        expected_revision = _validate_expected_revision(expected_revision)
        note = _validate_change_note(change_note)
        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._ensure_project(connection, project_id)
            current = self._requirement_row(connection, project_id, requirement_id)
            if current is None:
                raise LookupError("Exigence introuvable.")
            if current["revision"] != expected_revision:
                raise RequirementConflict(
                    "L’exigence a changé depuis sa lecture; recharge-la avant de la valider."
                )
            if current["validation_status"] == "validated":
                raise ValueError("Cette exigence est déjà validée et verrouillée.")

            now = _timestamp()
            validated_revision = current["revision"] + 1
            connection.execute(
                """UPDATE requirements
                   SET revision = ?, validation_status = 'validated',
                       validated_revision = ?, validated_at = ?, updated_at = ?
                   WHERE project_id = ? AND id = ? AND revision = ?
                     AND validation_status = 'draft' AND deleted_at IS NULL""",
                (
                    validated_revision,
                    validated_revision,
                    now,
                    now,
                    project_id,
                    requirement_id,
                    expected_revision,
                ),
            )
            if connection.execute("SELECT changes()").fetchone()[0] != 1:
                raise RequirementConflict("La révision de l’exigence a changé.")
            return self._record_revision(
                connection, project_id, requirement_id, "validated", note
            )

    def reopen_requirement(
        self,
        project_id: str,
        requirement_id: str,
        *,
        expected_revision: int,
        change_note: str | None = None,
    ) -> dict:
        """Explicitly unlock a validated requirement without removing its history."""
        expected_revision = _validate_expected_revision(expected_revision)
        note = _validate_change_note(change_note)
        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._ensure_project(connection, project_id)
            current = self._requirement_row(connection, project_id, requirement_id)
            if current is None:
                raise LookupError("Exigence introuvable.")
            if current["revision"] != expected_revision:
                raise RequirementConflict(
                    "L’exigence a changé depuis sa lecture; recharge-la avant de la rouvrir."
                )
            if current["validation_status"] != "validated":
                raise ValueError("Seule une exigence validée peut être rouverte.")

            connection.execute(
                """UPDATE requirements
                   SET revision = revision + 1, validation_status = 'draft', updated_at = ?
                   WHERE project_id = ? AND id = ? AND revision = ?
                     AND validation_status = 'validated' AND deleted_at IS NULL""",
                (_timestamp(), project_id, requirement_id, expected_revision),
            )
            if connection.execute("SELECT changes()").fetchone()[0] != 1:
                raise RequirementConflict("La révision de l’exigence a changé.")
            return self._record_revision(
                connection, project_id, requirement_id, "reopened", note
            )

    def add_relation(
        self,
        project_id: str,
        source_requirement_id: str,
        target_requirement_id: str,
        relation_type: str,
    ) -> dict:
        """Add a dependency or symmetric incompatibility, rejecting cycles/duplicates."""
        if not isinstance(relation_type, str) or relation_type not in RELATION_TYPES:
            raise ValueError("Type de relation invalide.")
        if not isinstance(source_requirement_id, str) or not source_requirement_id.strip():
            raise ValueError("L’identifiant de l’exigence source est obligatoire.")
        if not isinstance(target_requirement_id, str) or not target_requirement_id.strip():
            raise ValueError("L’identifiant de l’exigence cible est obligatoire.")
        if source_requirement_id == target_requirement_id:
            raise ValueError("Une exigence ne peut pas dépendre d’elle-même.")

        original_source_id = source_requirement_id
        original_target_id = target_requirement_id
        if relation_type == "incompatible_with":
            source_requirement_id, target_requirement_id = sorted(
                (source_requirement_id, target_requirement_id)
            )
        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._ensure_project(connection, project_id)
            source = self._requirement_row(connection, project_id, original_source_id)
            target = self._requirement_row(connection, project_id, original_target_id)
            if source is None or target is None:
                raise LookupError("Les deux exigences actives doivent appartenir au projet.")
            if (
                source["validation_status"] == "validated"
                or target["validation_status"] == "validated"
            ):
                raise ValueError(
                    "Une exigence validée est verrouillée; rouvre-la avant de modifier ses relations."
                )

            if relation_type == "depends_on":
                path = connection.execute(
                    """WITH RECURSIVE reachable(requirement_id) AS (
                           SELECT target_requirement_id FROM requirement_relations
                           WHERE project_id = ? AND relation_type = 'depends_on'
                             AND source_requirement_id = ?
                           UNION
                           SELECT relation.target_requirement_id
                           FROM requirement_relations AS relation
                           JOIN reachable ON relation.source_requirement_id = reachable.requirement_id
                           WHERE relation.project_id = ? AND relation.relation_type = 'depends_on'
                       )
                       SELECT 1 FROM reachable WHERE requirement_id = ? LIMIT 1""",
                    (project_id, target_requirement_id, project_id, source_requirement_id),
                ).fetchone()
                if path:
                    raise ValueError("Cette dépendance créerait un cycle dans le graphe.")

            duplicate = connection.execute(
                """SELECT 1 FROM requirement_relations
                   WHERE project_id = ? AND source_requirement_id = ?
                     AND target_requirement_id = ? AND relation_type = ?""",
                (project_id, source_requirement_id, target_requirement_id, relation_type),
            ).fetchone()
            if duplicate:
                raise ValueError("Cette relation existe déjà (doublon).")

            created_at = _timestamp()
            connection.execute(
                """INSERT INTO requirement_relations (
                       project_id, source_requirement_id, target_requirement_id,
                       relation_type, created_at
                   ) VALUES (?, ?, ?, ?, ?)""",
                (
                    project_id,
                    source_requirement_id,
                    target_requirement_id,
                    relation_type,
                    created_at,
                ),
            )
            affected_ids = [original_source_id, original_target_id]
            note = (
                f"Relation {relation_type} ajoutée : "
                f"{source_requirement_id} → {target_requirement_id}"
            )
            for affected_id in affected_ids:
                self._advance_revision(
                    connection, project_id, affected_id, "relation_added", note
                )

            return {
                "project_id": project_id,
                "source_requirement_id": source_requirement_id,
                "target_requirement_id": target_requirement_id,
                "relation_type": relation_type,
                "created_at": created_at,
            }

    def list_relations(
        self, project_id: str, requirement_id: str | None = None
    ) -> list[dict]:
        with self._session() as connection:
            self._ensure_project(connection, project_id)
            query = """SELECT project_id, source_requirement_id,
                              target_requirement_id, relation_type, created_at
                       FROM requirement_relations WHERE project_id = ?"""
            parameters: tuple[str, ...] = (project_id,)
            if requirement_id is not None:
                if self._requirement_row(
                    connection, project_id, requirement_id, include_deleted=True
                ) is None:
                    raise LookupError("Exigence introuvable dans ce projet.")
                query += " AND (source_requirement_id = ? OR target_requirement_id = ?)"
                parameters += (requirement_id, requirement_id)
            query += " ORDER BY relation_type, source_requirement_id, target_requirement_id"
            rows = connection.execute(query, parameters).fetchall()
            return [dict(row) for row in rows]

    def list_history(self, project_id: str, requirement_id: str) -> list[dict]:
        """Return immutable snapshots in revision order, including relation changes."""
        with self._session() as connection:
            self._ensure_project(connection, project_id)
            if self._requirement_row(
                connection, project_id, requirement_id, include_deleted=True
            ) is None:
                raise LookupError("Exigence introuvable dans ce projet.")
            rows = connection.execute(
                """SELECT revision, action, change_note, impact_json,
                          snapshot_json, created_at
                   FROM requirement_revisions
                   WHERE project_id = ? AND requirement_id = ? ORDER BY revision""",
                (project_id, requirement_id),
            ).fetchall()
            return [
                {
                    "revision": row["revision"],
                    "action": row["action"],
                    "change_note": row["change_note"],
                    "impact": json.loads(row["impact_json"]),
                    "created_at": row["created_at"],
                    "snapshot": json.loads(row["snapshot_json"]),
                }
                for row in rows
            ]
