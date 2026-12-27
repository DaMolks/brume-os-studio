using System.Globalization;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop;

public partial class MainWindow
{
    private const string HermesSettingsRegistryPath = @"Software\BrumeOSStudio";

    private sealed record ProfileEditor(
        AgentProfile Profile,
        TextBox Model,
        TextBox ContextLimit,
        TextBox Timeout,
        TextBox FallbackModels);

    private static List<AgentProfile> LoadProfiles()
    {
        if (Environment.GetEnvironmentVariable("BRUME_OS_DATA_DIR") is { Length: > 0 } isolatedDirectory)
            return new HermesProfileSettingsStore(isolatedDirectory).Load();

        using var key = Microsoft.Win32.Registry.CurrentUser.OpenSubKey(HermesSettingsRegistryPath);
        if (key?.GetValue("AgentProfiles") is string json) return AgentProfiles.Parse(json);
        var profiles = AgentProfiles.Defaults();
        profiles[0].Model = key?.GetValue("HermesModel") as string ?? "";
        return profiles;
    }

    private static void SaveProfiles(List<AgentProfile> profiles)
    {
        if (Environment.GetEnvironmentVariable("BRUME_OS_DATA_DIR") is { Length: > 0 } isolatedDirectory)
        {
            new HermesProfileSettingsStore(isolatedDirectory).Save(profiles);
            return;
        }

        var json = AgentProfiles.Serialize(profiles);
        using var key = Microsoft.Win32.Registry.CurrentUser.CreateSubKey(HermesSettingsRegistryPath);
        key.SetValue("AgentProfiles", json);
    }

    private static string ReadHermesModel() => LoadProfiles().Single(p => p.Id == "guide").Model;

    private UIElement BuildHermesSettings()
    {
        var section = new StackPanel();
        section.Children.Add(SectionPageHeading("Profils Hermes"));
        section.Children.Add(Muted(
            "Le modèle principal du cadrage reste utilisé; raisonnement, délai profil et secours attendent le routeur. " +
            "La limite de contexte attend le composeur du pilote; les surcharges projet sont disponibles dans le service, pas encore dans cet éditeur."));
        List<AgentProfile> profiles;
        try { profiles = LoadProfiles(); }
        catch (Exception error) { return Muted(error.Message); }
        var list = new StackPanel();
        var editors = new List<ProfileEditor>();
        var notice = Muted("");
        void Add(AgentProfile profile)
        {
            var line = new StackPanel { Margin = new Thickness(0,8,0,0) };
            if (profile.Id.StartsWith("sp-"))
            {
                var name = InputBox("Nom du spécialiste", 40);
                name.Text = profile.Name;
                name.TextChanged += (_, _) => { profile.Name = name.Text.Trim(); notice.Text = ""; };
                var remove = new Button { Content = "Retirer" };
                remove.Click += (_, _) => { profiles.Remove(profile); list.Children.Remove(line); notice.Text = ""; };
                line.Children.Add(FieldLabel("Spécialiste"));
                line.Children.Add(Row(name, remove));
            }
            else line.Children.Add(FieldLabel(profile.Name));
            var modelLabel = "Modèle principal · " + profile.Name;
            line.Children.Add(FieldLabel(modelLabel));
            var model = InputBox(modelLabel, 40);
            model.MaxLength = 200;
            model.Text = profile.Model;
            model.TextChanged += (_, _) => { profile.Model = model.Text.Trim(); notice.Text = ""; };
            line.Children.Add(model);

            var reasoningLabels = new Dictionary<string, string>(StringComparer.Ordinal)
            {
                [""] = "Par défaut Hermes",
                ["none"] = "Aucun",
                ["minimal"] = "Minimal",
                ["low"] = "Faible",
                ["medium"] = "Moyen",
                ["high"] = "Élevé",
                ["xhigh"] = "Très élevé",
                ["max"] = "Maximum",
                ["ultra"] = "Ultra"
            };
            var reasoning = new WrapPanel { Margin = new Thickness(-3, 0, -3, 4) };
            foreach (var effort in new[] { "" }.Concat(AgentProfiles.SupportedReasoningEfforts))
            {
                var option = new RadioButton
                {
                    Content = reasoningLabels[effort],
                    GroupName = "HermesReasoning_" + profile.Id,
                    IsChecked = string.Equals(profile.ReasoningEffort, effort, StringComparison.Ordinal),
                    ToolTip = effort.Length == 0 ? "Laisser Hermes choisir" : effort,
                    Margin = new Thickness(3, 0, 3, 6)
                };
                AutomationProperties.SetName(option, $"Effort de raisonnement {reasoningLabels[effort]} · {profile.Name}");
                option.Checked += (_, _) => { profile.ReasoningEffort = effort; notice.Text = ""; };
                reasoning.Children.Add(option);
            }
            line.Children.Add(FieldLabel("Raisonnement · " + profile.Name));
            line.Children.Add(reasoning);

            const string contextLimitLabel = "Limite de contexte (tokens; vide = non définie)";
            line.Children.Add(FieldLabel(contextLimitLabel));
            var contextLimit = InputBox(contextLimitLabel, 40);
            contextLimit.MaxLength = 7;
            contextLimit.Text = profile.ContextLimitTokens?.ToString(CultureInfo.InvariantCulture) ?? "";
            contextLimit.TextChanged += (_, _) => notice.Text = "";
            line.Children.Add(contextLimit);

            const string timeoutLabel = "Délai de réponse (secondes, 1–3600)";
            line.Children.Add(FieldLabel(timeoutLabel));
            var timeout = InputBox(timeoutLabel, 40);
            timeout.MaxLength = 4;
            timeout.Text = profile.TimeoutSeconds.ToString(CultureInfo.InvariantCulture);
            timeout.TextChanged += (_, _) => notice.Text = "";
            line.Children.Add(timeout);

            const string fallbacksLabel = "Modèles de secours · un par ligne";
            line.Children.Add(FieldLabel(fallbacksLabel));
            var fallbacks = InputBox(fallbacksLabel, 64, multiline: true);
            fallbacks.MaxLength = 2000;
            fallbacks.Text = string.Join(Environment.NewLine, profile.FallbackModels);
            fallbacks.TextChanged += (_, _) => notice.Text = "";
            line.Children.Add(fallbacks);
            editors.Add(new ProfileEditor(profile, model, contextLimit, timeout, fallbacks));
            list.Children.Add(line);
        }
        foreach (var profile in profiles) Add(profile);
        section.Children.Add(list);
        var add = new Button { Content = "Ajouter un spécialiste", HorizontalAlignment = HorizontalAlignment.Left };
        add.Click += (_, _) =>
        {
            var profile = new AgentProfile("sp-" + Guid.NewGuid().ToString("N"), "", "");
            profiles.Add(profile);
            Add(profile);
            notice.Text = "";
        };
        var save = PrimaryButton("Enregistrer");
        save.Click += (_, _) =>
        {
            try
            {
                foreach (var editor in editors)
                {
                    editor.Profile.Model = editor.Model.Text.Trim();
                    editor.Profile.ContextLimitTokens = ParseOptionalPositiveInteger(
                        editor.ContextLimit.Text, "La limite de contexte", 1_000_000);
                    editor.Profile.TimeoutSeconds = ParseRequiredPositiveInteger(
                        editor.Timeout.Text, "Le délai de réponse", 3600);
                    editor.Profile.FallbackModels = ParseFallbackModels(editor.FallbackModels.Text);
                }
                SaveProfiles(profiles);
                notice.Text = "Réglages Hermes enregistrés";
            }
            catch (Exception error) { notice.Text = error.Message; }
        };
        section.Children.Add(Row(add, save));
        section.Children.Add(notice);
        return section;
    }

    private static int? ParseOptionalPositiveInteger(string text, string label, int maximum)
    {
        if (string.IsNullOrWhiteSpace(text)) return null;
        if (!int.TryParse(text.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out var value) ||
            value < 1 || value > maximum)
            throw new ArgumentException($"{label} doit être comprise entre 1 et {maximum}, ou rester vide.");
        return value;
    }

    private static int ParseRequiredPositiveInteger(string text, string label, int maximum)
    {
        if (!int.TryParse(text.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out var value) ||
            value < 1 || value > maximum)
            throw new ArgumentException($"{label} doit être comprise entre 1 et {maximum} secondes.");
        return value;
    }

    private static List<string> ParseFallbackModels(string text) =>
        text.Split(new[] { (char)13, (char)10 },
                StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .ToList();
}
