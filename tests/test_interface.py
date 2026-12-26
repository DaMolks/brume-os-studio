import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCK = ["Accueil", "Projet", "Paramètres"]


class Structure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = [ET.Element("page")]

    def handle_starttag(self, tag, attrs):
        element = ET.SubElement(self.stack[-1], tag, dict(attrs))
        if tag not in {"meta", "link", "input", "img", "br", "hr"}:
            self.stack.append(element)

    def handle_endtag(self, tag):
        if self.stack[-1].tag == tag:
            self.stack.pop()

    def handle_data(self, data):
        element = self.stack[-1]
        element.text = (element.text or "") + data


class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parser = Structure()
        parser.feed((ROOT / "web/index.html").read_text(encoding="utf-8"))
        cls.page = parser.stack[0]

    def test_only_three_destinations_and_contextual_framing(self):
        nav, = self.page.findall(".//nav")
        self.assertEqual(nav.get("id"), "dock")
        self.assertEqual([button.text.strip() for button in nav.findall("button")], DOCK)
        self.assertIsNotNone(self.page.find(".//*[@id='project']//button[@id='open-framing']"))
        self.assertIsNone(self.page.find(".//aside"))
        self.assertIsNotNone(self.page.find(".//meta[@name='color-scheme'][@content='dark']"))

    def test_scene_only_in_project_views(self):
        for view in ("home", "project", "framing", "settings"):
            section = self.page.find(f".//section[@id='{view}']")
            self.assertIsNotNone(section, view)
            scene = section.find(".//img[@src='/assets/atelier.svg']")
            self.assertEqual(scene is not None, view in ("project", "framing"), view)
        self.assertIsNone(self.page.find(".//canvas"))

    def test_framing_has_one_editor_and_four_distinct_kinds(self):
        form = self.page.find(".//form[@id='framing-form']")
        self.assertIsNotNone(form)
        self.assertEqual(len(form.findall(".//textarea[@id='answer']")), 1)
        self.assertEqual({field.get("value") for field in form.findall(".//input[@name='kind']")},
                         {"decision", "proposal", "hypothesis", "question"})
        self.assertIsNotNone(form.find(".//button[@id='save-draft']"))
        self.assertIsNotNone(form.find(".//*[@role='status']"))

    @unittest.skipUnless((ROOT / "mockups/gpt-6-3").exists(), "Maquettes locales absentes")
    def test_approved_docks_keep_project_selected_during_framing(self):
        for index, name in enumerate(("accueil", "projet", "cadrage", "parametres"), 1):
            with self.subTest(view=name):
                svg = ET.parse(ROOT / f"mockups/gpt-6-3/0{index}-{name}.svg")
                dock = svg.find(".//*[@id='navigation']")
                labels = dock.findall(".//{*}text")
                self.assertEqual([item.text for item in labels], DOCK)
                active = [item.text for item in labels if item.get("font-weight") == "600"]
                self.assertEqual(active, [DOCK[(0, 1, 1, 2)[index - 1]]])
                if name == "projet":
                    self.assertIn("Reprendre le cadrage", svg.getroot().itertext())
