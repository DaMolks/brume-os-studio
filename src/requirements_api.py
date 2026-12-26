"""HTTP-facing operations for project-scoped requirements."""

from __future__ import annotations

import re
from urllib.parse import unquote

from src.requirements_store import RequirementsStore


COLLECTION_ROUTE = re.compile(r"/api/projects/([^/]+)/requirements")
ITEM_ROUTE = re.compile(r"/api/projects/([^/]+)/requirements/([^/]+)")
HISTORY_ROUTE = re.compile(r"/api/projects/([^/]+)/requirements/([^/]+)/history")
REQUIREMENT_FIELDS = frozenset(
    {"title", "category", "description", "priority", "acceptance_criteria"}
)


def collection_project_id(path: str) -> str | None:
    match = COLLECTION_ROUTE.fullmatch(path)
    return unquote(match[1]) if match else None


def item_ids(path: str) -> tuple[str, str] | None:
    match = ITEM_ROUTE.fullmatch(path)
    return (unquote(match[1]), unquote(match[2])) if match else None


def history_ids(path: str) -> tuple[str, str] | None:
    match = HISTORY_ROUTE.fullmatch(path)
    return (unquote(match[1]), unquote(match[2])) if match else None


def _requirement_object(payload: object, *, extra_fields: frozenset[str] = frozenset()) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("L’exigence doit être un objet JSON valide.")
    unexpected = set(payload) - REQUIREMENT_FIELDS - extra_fields
    if unexpected:
        fields = ", ".join(sorted(str(field) for field in unexpected))
        raise ValueError(f"Champ(s) JSON non pris en charge : {fields}.")
    return payload


class RequirementsAPI:
    """Adapt HTTP request data to the existing revisioned requirements store."""

    def __init__(self, store: RequirementsStore):
        self.store = store

    def list(
        self,
        project_id: str,
        *,
        text: str | None = None,
        priority: str | None = None,
    ) -> dict:
        return {
            "requirements": self.store.search_requirements(
                project_id, text=text, priority=priority
            )
        }

    def get(self, project_id: str, requirement_id: str) -> dict:
        requirement = self.store.get_requirement(project_id, requirement_id)
        if requirement is None:
            raise LookupError("Exigence introuvable dans ce projet.")
        return requirement

    def history(self, project_id: str, requirement_id: str) -> dict:
        return {
            "history": self.store.list_history(project_id, requirement_id)
        }

    def create(self, project_id: str, payload: object) -> dict:
        content = _requirement_object(payload)
        return self.store.create_requirement(project_id, content)

    def update(self, project_id: str, requirement_id: str, payload: object) -> dict:
        content = _requirement_object(
            payload, extra_fields=frozenset({"expected_revision", "change_note"})
        )
        return self.store.update_requirement(
            project_id,
            requirement_id,
            {field: value for field, value in content.items() if field in REQUIREMENT_FIELDS},
            expected_revision=content.get("expected_revision"),
            change_note=content.get("change_note"),
        )
