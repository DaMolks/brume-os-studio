using System.Windows;
using System.Windows.Controls;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop;

public partial class MainWindow
{
    private const string HermesSettingsRegistryPath = @"Software\BrumeOSStudio";
    private static List<AgentProfile> LoadProfiles()
    {
        using var key = Microsoft.Win32.Registry.CurrentUser.OpenSubKey(HermesSettingsRegistryPath);
        if (key?.GetValue("AgentProfiles") is string json) return AgentProfiles.Parse(json);
        var profiles = AgentProfiles.Defaults();
        profiles[0].Model = key?.GetValue("HermesModel") as string ?? "";
        return profiles;
    }

    private static string ReadHermesModel() => LoadProfiles().Single(p => p.Id == "guide").Model;

    private UIElement BuildHermesSettings()
    {
        var section = new StackPanel();
        section.Children.Add(SectionPageHeading("Modèles par agent"));
        section.Children.Add(Muted("Champ vide : modèle par défaut de Hermes. Seul le cadrage est connecté pour le moment."));
        List<AgentProfile> profiles;
        try { profiles = LoadProfiles(); }
        catch (Exception error) { return Muted(error.Message); }
        var list = new StackPanel();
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
            var model = InputBox("Modèle Hermes · " + profile.Name, 40);
            model.MaxLength = 200;
            model.Text = profile.Model;
            model.TextChanged += (_, _) => { profile.Model = model.Text.Trim(); notice.Text = ""; };
            line.Children.Add(model);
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
                var json = AgentProfiles.Serialize(profiles);
                using var key = Microsoft.Win32.Registry.CurrentUser.CreateSubKey(HermesSettingsRegistryPath);
                key.SetValue("AgentProfiles", json);
                notice.Text = "Affectations enregistrées";
            }
            catch (Exception error) { notice.Text = error.Message; }
        };
        section.Children.Add(Row(add, save));
        section.Children.Add(notice);
        return section;
    }
}
