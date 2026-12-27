import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop" / "BrumeOSStudio.Desktop"


class AtelierHybridTests(unittest.TestCase):
    def test_project_view_opens_the_contextual_coordinator(self):
        source = (DESKTOP / "MainWindow.xaml.cs").read_text(encoding="utf-8")
        project_view = source.split("private UIElement BuildProjectView()", 1)[1].split(
            "private UIElement BuildFramingView()", 1
        )[0]
        self.assertIn("Démarrer le dialogue", project_view)
        self.assertIn("ShowAtelierAsync", project_view)
        self.assertNotIn('Content="Cadrage"', project_view)

    def test_model_setting_is_local_and_does_not_store_credentials(self):
        source = (DESKTOP / "MainWindow.HermesSettings.cs").read_text(encoding="utf-8")
        shell = (DESKTOP / "MainWindow.xaml.cs").read_text(encoding="utf-8")
        self.assertIn("Modèle principal ·", source)
        self.assertIn("HermesModel", source)
        self.assertIn("BuildHermesSettings()", shell)
        self.assertNotIn("ApiKey", source)
        self.assertNotIn("Credential", source)

    def test_proposal_application_requires_confirmation_and_never_validates(self):
        source = (DESKTOP / "MainWindow.Atelier.cs").read_text(encoding="utf-8")
        atelier_view = source.split("private UIElement BuildAtelierView()", 1)[1].split(
            "private UIElement BuildProposalCard", 1
        )[0]
        self.assertIn("Édition directe", atelier_view)
        self.assertIn("OpenFramingAsync", atelier_view)
        self.assertNotIn("ScenePanel()", atelier_view)
        apply_method = source.split("private async Task ApplyAtelierProposalAsync", 1)[1].split(
            "private ", 1
        )[0]
        self.assertIn("MessageBoxButton.YesNo", apply_method)
        self.assertIn("MessageBoxResult.Yes", apply_method)
        self.assertIn("validate: false", apply_method)
        self.assertNotIn("ValidateFramingAsync", apply_method)
        self.assertNotIn("Process.Start", source)


if __name__ == "__main__":
    unittest.main()