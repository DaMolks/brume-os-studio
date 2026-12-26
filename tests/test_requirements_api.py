"""HTTP contract tests for project-scoped requirements."""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from src.server import create_server


REQUIREMENT = {
    "title": "Session graphique",
    "category": "Démarrage",
    "description": "La session doit être utilisable.",
    "priority": "mandatory",
    "acceptance_criteria": ["Le bureau affiche une session interactive."],
}


class RequirementsHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary_directory = tempfile.TemporaryDirectory()
        database_path = Path(cls.temporary_directory.name) / "state.sqlite3"
        cls.server = create_server(port=0, database_path=database_path)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=3)
        cls.server.server_close()
        cls.temporary_directory.cleanup()

    def request(self, path, method="GET", payload=None, raw_body=None, headers=None):
        data = raw_body
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
        request_headers = {"Content-Type": "application/json"}
        if headers:
            request_headers.update(headers)
        request = Request(
            self.base_url + path,
            data=data,
            headers=request_headers,
            method=method,
        )
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.load(response)

    def create_project(self, name="Projet API exigences"):
        status, project = self.request(
            "/api/projects",
            "POST",
            {"draft": True, "name": name, "mission": "Tester les exigences par HTTP."},
        )
        self.assertEqual(status, 201)
        return project

    def test_create_list_read_update_and_reject_stale_revision(self):
        project = self.create_project()
        collection_path = f"/api/projects/{project['id']}/requirements"

        status, created = self.request(collection_path, "POST", REQUIREMENT)
        self.assertEqual(status, 201)
        self.assertEqual(created["project_id"], project["id"])
        self.assertEqual(created["revision"], 1)

        status, listed = self.request(collection_path)
        self.assertEqual(status, 200)
        self.assertEqual(listed["requirements"], [created])

        item_path = f"{collection_path}/{created['id']}"
        self.assertEqual(self.request(item_path), (200, created))

        updated_payload = {
            **REQUIREMENT,
            "description": "La session répond au clavier et à la souris.",
            "expected_revision": 1,
        }
        status, updated = self.request(item_path, "PUT", updated_payload)
        self.assertEqual(status, 200)
        self.assertEqual(updated["revision"], 2)
        self.assertEqual(updated["description"], updated_payload["description"])

        status, conflict = self.request(item_path, "PUT", updated_payload)
        self.assertEqual(status, 409)
        self.assertIn("error", conflict)
        self.assertEqual(self.request(item_path), (200, updated))

    def test_requirements_are_isolated_by_project(self):
        first_project = self.create_project("Premier projet")
        second_project = self.create_project("Second projet")
        first_path = f"/api/projects/{first_project['id']}/requirements"
        second_path = f"/api/projects/{second_project['id']}/requirements"

        first_status, first = self.request(first_path, "POST", REQUIREMENT)
        second_status, second = self.request(second_path, "POST", REQUIREMENT)
        self.assertEqual((first_status, second_status), (201, 201))
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(self.request(first_path)[1]["requirements"], [first])
        self.assertEqual(self.request(second_path)[1]["requirements"], [second])

        cross_project_path = f"{second_path}/{first['id']}"
        status, body = self.request(cross_project_path)
        self.assertEqual(status, 404)
        self.assertIn("error", body)
        status, body = self.request(
            cross_project_path,
            "PUT",
            {**REQUIREMENT, "expected_revision": first["revision"]},
        )
        self.assertEqual(status, 404)
        self.assertIn("error", body)

    def test_rejects_malformed_and_invalid_json_payloads(self):
        project = self.create_project()
        collection_path = f"/api/projects/{project['id']}/requirements"

        status, body = self.request(collection_path, "POST", raw_body=b"{")
        self.assertEqual(status, 400)
        self.assertIn("error", body)

        invalid = {**REQUIREMENT, "acceptance_criteria": []}
        status, body = self.request(collection_path, "POST", invalid)
        self.assertEqual(status, 400)
        self.assertIn("error", body)

        status, body = self.request(collection_path, "POST", [REQUIREMENT])
        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_rejects_cross_origin_and_non_json_requirement_writes(self):
        project = self.create_project()
        collection_path = f"/api/projects/{project['id']}/requirements"
        hostile_headers = {
            "Content-Type": "text/plain",
            "Origin": "http://attacker.example",
        }

        status, body = self.request(
            collection_path,
            "POST",
            raw_body=json.dumps(REQUIREMENT).encode("utf-8"),
            headers=hostile_headers,
        )
        self.assertEqual(status, 403)
        self.assertIn("error", body)
        self.assertEqual(self.request(collection_path)[1]["requirements"], [])

        status, created = self.request(
            collection_path,
            "POST",
            REQUIREMENT,
            headers={"Origin": self.base_url},
        )
        self.assertEqual(status, 201)
        item_path = f"{collection_path}/{created['id']}"
        update = {
            **REQUIREMENT,
            "description": "Ne doit pas être modifiée.",
            "expected_revision": 1,
        }
        status, body = self.request(
            item_path, "PUT", update, headers=hostile_headers
        )
        self.assertEqual(status, 403)
        self.assertIn("error", body)
        self.assertEqual(self.request(item_path), (200, created))

        non_json_headers = {"Content-Type": "text/plain"}
        status, body = self.request(
            collection_path,
            "POST",
            raw_body=json.dumps(REQUIREMENT).encode("utf-8"),
            headers=non_json_headers,
        )
        self.assertEqual(status, 415)
        self.assertIn("error", body)
        self.assertEqual(self.request(collection_path)[1]["requirements"], [created])
        status, body = self.request(
            item_path, "PUT", update, headers=non_json_headers
        )
        self.assertEqual(status, 415)
        self.assertIn("error", body)
        self.assertEqual(self.request(item_path), (200, created))

    def test_rejects_updates_without_a_valid_expected_revision(self):
        project = self.create_project()
        collection_path = f"/api/projects/{project['id']}/requirements"
        status, created = self.request(collection_path, "POST", REQUIREMENT)
        self.assertEqual(status, 201)
        item_path = f"{collection_path}/{created['id']}"

        for revision in (None, 0, True, "1"):
            with self.subTest(revision=revision):
                payload = {**REQUIREMENT, "expected_revision": revision}
                status, body = self.request(item_path, "PUT", payload)
                self.assertEqual(status, 400)
                self.assertIn("error", body)

        self.assertEqual(self.request(item_path), (200, created))

    def test_requirements_routes_do_not_shadow_project_or_framing_routes(self):
        project = self.create_project("Projet J1 intact")
        project_path = f"/api/projects/{project['id']}"
        framing_path = f"{project_path}/framing"

        self.assertEqual(self.request(project_path), (200, project))
        status, framing = self.request(framing_path)
        self.assertEqual(status, 200)
        self.assertEqual(framing["requirements"], [])

        saved = {**framing, "step": 2}
        status, updated_framing = self.request(framing_path, "PUT", saved)
        self.assertEqual(status, 200)
        self.assertEqual(updated_framing["step"], 2)

    def test_searches_by_text_and_priority_and_returns_empty_results(self):
        project = self.create_project("Projet recherche HTTP")
        other_project = self.create_project("Autre projet recherche HTTP")
        empty_project = self.create_project("Projet sans exigence")
        collection_path = f"/api/projects/{project['id']}/requirements"
        other_collection_path = f"/api/projects/{other_project['id']}/requirements"
        empty_path = f"/api/projects/{empty_project['id']}/requirements"
        mandatory_payload = {
            **REQUIREMENT,
            "description": "Le clavier reste réactif.",
        }
        optional_payload = {
            **REQUIREMENT,
            "title": "Thème facultatif",
            "priority": "optional",
            "acceptance_criteria": ["La palette est personnalisable."],
        }
        _, mandatory = self.request(collection_path, "POST", mandatory_payload)
        _, optional = self.request(collection_path, "POST", optional_payload)
        _, external = self.request(other_collection_path, "POST", mandatory_payload)

        status, result = self.request(
            collection_path + "?" + urlencode({"text": "RÉACTIF", "priority": "mandatory"})
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["requirements"], [mandatory])
        self.assertNotIn(external["id"], [item["id"] for item in result["requirements"]])

        status, result = self.request(
            collection_path + "?" + urlencode({"text": "personnalisable", "priority": "optional"})
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["requirements"], [optional])

        status, result = self.request(collection_path + "?" + urlencode({"text": "absent"}))
        self.assertEqual(status, 200)
        self.assertEqual(result["requirements"], [])
        status, result = self.request(empty_path + "?" + urlencode({"priority": "mandatory"}))
        self.assertEqual(status, 200)
        self.assertEqual(result["requirements"], [])
        status, result = self.request(collection_path + "?text=")
        self.assertEqual(status, 200)
        self.assertEqual(result["requirements"], [mandatory, optional])

        status, body = self.request(collection_path + "?priority=later")
        self.assertEqual(status, 400)
        self.assertIn("error", body)
        status, body = self.request("/api/projects/missing-project/requirements?text=clavier")
        self.assertEqual(status, 404)
        self.assertIn("error", body)

    def test_requirement_history_is_project_scoped_and_ordered(self):
        first_project = self.create_project("Projet historique HTTP")
        second_project = self.create_project("Autre projet historique HTTP")
        first_collection = f"/api/projects/{first_project['id']}/requirements"
        second_collection = f"/api/projects/{second_project['id']}/requirements"
        status, created = self.request(first_collection, "POST", REQUIREMENT)
        self.assertEqual(status, 201)
        status, _ = self.request(
            first_collection + f"/{created['id']}",
            "PUT",
            {**REQUIREMENT, "description": "Une révision consultable.", "expected_revision": 1},
        )
        self.assertEqual(status, 200)

        status, result = self.request(first_collection + f"/{created['id']}/history")
        self.assertEqual(status, 200)
        self.assertEqual(
            [entry["revision"] for entry in result["history"]], [1, 2]
        )
        self.assertEqual(
            [entry["action"] for entry in result["history"]], ["created", "updated"]
        )
        self.assertEqual(
            result["history"][1]["snapshot"]["description"], "Une révision consultable."
        )

        for path in (
            second_collection + f"/{created['id']}/history",
            first_collection + "/missing-requirement/history",
            "/api/projects/missing-project/requirements/REQ-missing/history",
        ):
            with self.subTest(path=path):
                status, body = self.request(path)
                self.assertEqual(status, 404)
                self.assertIn("error", body)


if __name__ == "__main__":
    unittest.main()
