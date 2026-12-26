import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop" / "BrumeOSStudio.Desktop"


class NativeDesktopAppTests(unittest.TestCase):
    def test_native_windows_shell_uses_local_backend_and_three_destinations(self):
        project = DESKTOP / "BrumeOSStudio.Desktop.csproj"
        self.assertTrue(project.is_file(), "Le projet Windows natif WPF doit exister.")
        csproj = project.read_text(encoding="utf-8")
        self.assertIn("<UseWPF>true</UseWPF>", csproj)
        self.assertIn("net10.0-windows", csproj)
        self.assertNotIn("WebView", csproj)

        xaml = (DESKTOP / "MainWindow.xaml").read_text(encoding="utf-8")
        for destination in ("Accueil", "Projet", "Paramètres"):
            self.assertEqual(xaml.count(f'Content="{destination}"'), 1)
        self.assertNotIn('Content="Cadrage"', xaml)

        source_files = [
            path for path in DESKTOP.rglob("*.cs")
            if "bin" not in path.parts and "obj" not in path.parts
        ]
        source = "\n".join(path.read_text(encoding="utf-8") for path in source_files)
        self.assertIn("api/projects", source)
        self.assertIn("/framing", source)
        self.assertIn("127.0.0.1", source)
        self.assertNotIn("Process.Start(\"http", source)

    def test_project_action_precedes_decorative_scene(self):
        source = (DESKTOP / "MainWindow.xaml.cs").read_text(encoding="utf-8")
        project_view = source.split("private UIElement BuildProjectView()", 1)[1].split(
            "private UIElement BuildFramingView()", 1
        )[0]
        self.assertLess(
            project_view.index("panel.Children.Add(actionPanel)"),
            project_view.index("panel.Children.Add(ScenePanel())"),
        )


if __name__ == "__main__":
    unittest.main()
