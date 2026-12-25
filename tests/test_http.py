import json
import tempfile
import threading
import unittest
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

    def test_serves_the_pixel_art_project_workbench(self):
        with urlopen(self.base_url + "/") as response:
            html = response.read().decode("utf-8")

        self.assertEqual(response.status, 200)
        self.assertIn('id="project-form"', html)
        self.assertIn('id="atelier-canvas"', html)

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
