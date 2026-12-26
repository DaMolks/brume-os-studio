import json
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.server import create_server


PROJECT = {
    "name": "Atelier de test",
    "mission": "Valider le parcours local de cadrage.",
    "base_distribution": "arch",
    "cpu_targets": ["intel_amd"],
    "boot_modes": ["uefi"],
    "requirements": [
        {
            "title": "Créer un projet",
            "priority": "mandatory",
            "acceptance": "Le projet apparaît après actualisation.",
        }
    ],
}


class ProjectHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.server = create_server(port=0, database_path=Path(cls.temp_dir.name) / "state.sqlite3")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=3)
        cls.server.server_close()
        cls.temp_dir.cleanup()

    def test_serves_the_local_project_workbench(self):
        with urlopen(self.base_url + "/") as response:
            html = response.read().decode("utf-8")

        self.assertEqual(response.status, 200)
        self.assertIn('id="project-form"', html)
        self.assertTrue('id="framing-form"' in html)
        with urlopen(self.base_url + "/assets/atelier.svg") as response:
            self.assertEqual(response.headers.get_content_type(), "image/svg+xml")
            scene = ET.parse(response)
        for room in ("coordination", "bureaux", "serveurs", "pause"):
            self.assertIsNotNone(scene.find(f".//*[@id='{room}']"))
        self.assertIsNone(scene.find(".//{*}text"))

    def api(self, path, payload=None, method="GET", status=200):
        request = Request(self.base_url + "/api/projects" + path, method=method,
                          data=json.dumps(payload).encode() if payload is not None else None,
                          headers={"Content-Type": "application/json"})
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            self.assertEqual(response.status, status)
            return json.load(response)

    def test_framing_http_create_save_resume_and_validate(self):
        project = self.api("", {"name": "Aube", "mission": "Retouche", "draft": True}, "POST", 201)
        path = f"/{project['id']}/framing"
        draft = self.api(path)
        self.assertEqual(draft["requirements"], [])
        draft["answers"][0] = {"kind": "question", "text": "Hors ligne ?"}
        saved = self.api(path, {**draft, "step": 2}, "PUT")
        self.assertEqual(self.api(path), saved)
        self.assertEqual(saved["answers"][0], draft["answers"][0])
        self.assertEqual(saved["step"], 2)
        self.assertIn("error", self.api(path, draft, "PUT", 409))
        self.assertIn("error", self.api(path, {**saved, "step": 10}, "PUT", 400))
        self.assertEqual(self.api(path), saved)
        final = self.api(path, {**saved, "step": 8, "validate": True,
                                "answers": [draft["answers"][0]] * 8,
                                "boot_modes": ["uefi"], "requirements": PROJECT["requirements"]}, "PUT")
        self.assertTrue(final["validated_at"])
        self.assertEqual(self.api(path), final)
        self.api(path, {**final, "validated_at": None, "step": 1}, "PUT", 409)
        self.assertEqual(self.api(path.removesuffix("/framing"))["requirements"], PROJECT["requirements"])

    def test_framing_route_errors(self):
        project = self.api("", PROJECT, "POST", 201)
        path = f"/{project['id']}/framing"
        self.api("/absent/framing", status=404)
        self.api("/absent/framing", self.api(path), "PUT", 404)
        self.api(path + "/extra", {}, "PUT", 404)
        self.api(path, {}, "PUT", 400)
        self.api("", {**PROJECT, "draft": True, "requirements": []}, "POST", 400)

    def test_health_endpoint_reports_ready(self):
        with urlopen(self.base_url + "/api/health") as response:
            body = json.load(response)

        self.assertEqual(response.status, 200)
        self.assertEqual(body["status"], "ok")

    def test_create_and_list_project_through_http(self):
        request = Request(
            self.base_url + "/api/projects",
            data=json.dumps(PROJECT).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            created = json.load(response)

        with urlopen(self.base_url + "/api/projects") as response:
            listed = json.load(response)["projects"]

        self.assertEqual(created["name"], PROJECT["name"])
        self.assertEqual(listed[0]["id"], created["id"])

    def test_rejects_mandatory_requirement_without_acceptance_over_http(self):
        invalid = {
            **PROJECT,
            "requirements": [{"title": "Créer un projet", "priority": "mandatory"}],
        }
        request = Request(
            self.base_url + "/api/projects",
            data=json.dumps(invalid).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as error:
            urlopen(request)

        self.assertEqual(error.exception.code, 400)
        try:
            body = json.load(error.exception)
        finally:
            error.exception.close()
        self.assertIn("critère d’acceptation", body["error"])


if __name__ == "__main__":
    unittest.main()
