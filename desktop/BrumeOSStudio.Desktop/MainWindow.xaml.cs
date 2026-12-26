using System.ComponentModel;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Automation;
using System.Windows.Media.Imaging;
using BrumeOSStudio.Desktop.Models;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop;

public partial class MainWindow : Window
{
    private static readonly string[] StepTitles =
    [
        "Vision et intention",
        "Utilisateurs et usages",
        "Parcours et expérience",
        "Fonctions et contenu",
        "Cible technique et compatibilité",
        "Contraintes, sécurité et non-objectifs",
        "Critères d’acceptation et tests",
        "Synthèse et validation"
    ];

    private static readonly string[] StepPrompts =
    [
        "Quel OS de bureau veux-tu créer, et quel problème doit-il résoudre ?",
        "Qui utilisera cet OS, sur quel matériel et dans quelles situations ?",
        "Comment veux-tu que l’utilisateur découvre, installe et utilise le système ?",
        "Quelles fonctions et quels logiciels sont indispensables au premier usage ?",
        "Précise les cibles matérielles et les modes de démarrage à prendre en charge.",
        "Quelles contraintes, limites de sécurité ou exclusions faut-il respecter ?",
        "Ajoute au moins une exigence obligatoire et son critère d’acceptation vérifiable.",
        "Relis les réponses. La validation fige ce cadrage; l’enregistrement du brouillon ne le valide pas."
    ];

    private readonly LocalBackendHost _backend = new();
    private LocalApiClient? _api;
    private List<ProjectDto> _projects = [];
    private ProjectDto? _selectedProject;
    private FramingDraftDto? _draft;
    private bool _loaded;
    private string _currentView = "home";
    private readonly SemaphoreSlim _framingSaveLock = new(1, 1);
    private System.Windows.Threading.DispatcherTimer? _framingAutosaveTimer;
    private TextBlock? _framingSaveStatus;
    private string _framingSaveStatusText = "Brouillon à jour";
    private bool _framingDirty;
    private int _framingEditVersion;
    private bool _allowClose;
    private bool _closeSaveInProgress;

    public MainWindow()
    {
        InitializeComponent();
#if BRUME_RECETTE
        StartPrivateCapture();
#endif
        if (Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Software\BrumeOSStudio", "TextSize", 14) is 16)
            FontSize = 16;
        SizeChanged += (_, _) =>
        {
            foreach (Button b in DockBar.Children)
                b.Padding = new Thickness(ActualWidth < 470 ? 5 : 20, 9, ActualWidth < 470 ? 5 : 20, 9);
        };
        ViewHost.Content = BuildLoadingView();
    }

    private async void Window_Loaded(object sender, RoutedEventArgs e)
    {
        if (_loaded) return;
        _loaded = true;
        try
        {
            var endpoint = await _backend.StartOrReuseAsync();
            _api = new LocalApiClient(endpoint);
            await RefreshProjectsAsync();
            ShowHome();
        }
        catch (Exception error)
        {
            ViewHost.Content = BuildStartupError(error.Message);
        }
    }

    private void Window_Closed(object? sender, EventArgs e)
    {
        CancelAtelierRequest();
        _api?.Dispose();
        _backend.Dispose();
    }

    private async void Window_Closing(object? sender, CancelEventArgs e)
    {
        if (_allowClose) return;
        e.Cancel = true;
        if (_closeSaveInProgress) return;

        _closeSaveInProgress = true;
        var wasViewEnabled = ViewHost.IsEnabled;
        var wasDockEnabled = DockBar.IsEnabled;
        ViewHost.IsEnabled = false;
        DockBar.IsEnabled = false;
        try
        {
            _framingAutosaveTimer?.Stop();
            if (_currentView == "framing" && _draft?.ValidatedAt is null)
            {
                while (_framingDirty)
                    if (!await SaveFramingAsync(validate: false)) return;
            }
            if (!SavePendingAtelierDraft()) return;

            _allowClose = true;
            Close();
        }
        finally
        {
            _closeSaveInProgress = false;
            if (!_allowClose)
            {
                ViewHost.IsEnabled = wasViewEnabled;
                DockBar.IsEnabled = wasDockEnabled;
            }
        }
    }

    private async void Window_PreviewKeyDown(object sender, KeyEventArgs e)
    {
        if (_currentView != "framing" || _draft?.ValidatedAt is not null ||
            !FramingSaveShortcut.Matches(e.Key, Keyboard.Modifiers))
            return;
        e.Handled = true;
        await SaveDraftAsync();
    }

    private UIElement BuildLoadingView()
    {
        var panel = PagePanel();
        panel.Children.Add(PageHeading("Brume OS Studio", "Démarrage du service local…"));
        return panel;
    }

    private UIElement BuildStartupError(string error)
    {
        var panel = PagePanel();
        panel.Children.Add(PageHeading("Le service local n’a pas démarré", error));
        panel.Children.Add(Paragraph("Vérifie que Python est installé, puis relance Brume OS Studio."));
        return new ScrollViewer { Content = panel, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
    }

    private void Navigate(string view, UIElement page)
    {
        _currentView = view;
        DockBar.IsEnabled = true;
        ProjectNav.IsEnabled = _projects.Count > 0;
        var active = view switch { "settings" => SettingsNav, "home" => HomeNav, _ => ProjectNav };
        foreach (Button button in DockBar.Children)
        {
            button.Background = button == active ? Ink("AccentDark") : Brushes.Transparent;
            button.Foreground = Ink(button == active ? "Accent" : "Muted");
            button.FontWeight = button == active ? FontWeights.SemiBold : FontWeights.Normal;
            AutomationProperties.SetItemStatus(button, button == active ? "Page active" : "");
        }
        ViewHost.Content = page;
    }

    private void ShowHome() => Navigate("home", BuildHomeView());
    private void ShowProject() => Navigate("project", BuildProjectView());
    private void ShowFraming() => Navigate("framing", BuildFramingView());

    private void ShowSettings()
    {
        var panel = PagePanel();
        panel.Children.Add(Brand("Paramètres"));
        panel.Children.Add(SectionPageHeading("Interface"));
        var choices = new WrapPanel();
        foreach (var (size, label) in new[] { (14, "Standard"), (16, "Grand texte") })
        {
            var radio = new RadioButton { Content = label, IsChecked = FontSize == size };
            radio.Checked += (_, _) =>
            {
                try
                {
                    using var key = Microsoft.Win32.Registry.CurrentUser.CreateSubKey(@"Software\BrumeOSStudio");
                    key.SetValue("TextSize", size);
                    FontSize = size;
                }
                catch (Exception error) { ShowError(error); ShowSettings(); }
            };
            choices.Children.Add(radio);
        }
        panel.Children.Add(Row("Taille du texte", choices));
        panel.Children.Add(BuildHermesSettings());
        foreach (var label in new[] { "Agents et orchestration", "Machines virtuelles" })
            panel.Children.Add(Row(label, Muted("Indisponible")));
        Navigate("settings", Page(panel, 820));
    }

    private UIElement BuildHomeView()
    {
        var panel = PagePanel();
        var hero = new Grid();
        var lake = Picture("Lake");
        lake.HorizontalAlignment = HorizontalAlignment.Right;
        hero.Children.Add(lake);
        var intro = new StackPanel { VerticalAlignment = VerticalAlignment.Center };
        intro.Children.Add(Brand("Brume OS Studio"));
        var create = PrimaryButton("Créer un projet", (_, _) => ShowCreation());
        create.Tag = "\uE710";
        intro.Children.Add(create);
        hero.Children.Add(intro);
        hero.SizeChanged += (_, _) =>
        {
            lake.Width = hero.ActualWidth * .66;
            lake.Opacity = hero.ActualWidth < 610 ? .25 : 1;
            hero.Height = Math.Clamp(hero.ActualWidth * .18, 128, 210);
        };
        panel.Children.Add(hero);
        panel.Children.Add(SectionPageHeading("Projets locaux"));

        var search = InputBox("Rechercher par nom ou mission", 42);
        panel.Children.Add(FieldLabel("Rechercher par nom ou mission"));
        panel.Children.Add(search);

        var filter = ProjectCatalogFilter.All;
        var sort = ProjectCatalogSort.MostRecent;
        var projectList = new StackPanel();
        var catalogControls = new WrapPanel { Margin = new Thickness(0, 0, 0, 6) };
        var filterChoices = new WrapPanel { Margin = new Thickness(0, 0, 0, 6) };
        var filterGroup = new StackPanel { Margin = new Thickness(0, 0, 26, 0) };
        filterGroup.Children.Add(FieldLabel("État du cadrage"));
        foreach (var (label, value) in new[]
        {
            ("Tous", ProjectCatalogFilter.All),
            ("À commencer", ProjectCatalogFilter.NotStarted),
            ("En cours", ProjectCatalogFilter.InProgress),
            ("Validés", ProjectCatalogFilter.Validated)
        })
        {
            var choice = new RadioButton { Content = label, GroupName = "ProjectStateFilter", IsChecked = value == filter };
            AutomationProperties.SetName(choice, $"Filtrer les projets : {label}");
            choice.Checked += (_, _) =>
            {
                filter = value;
                RefreshList();
            };
            filterChoices.Children.Add(choice);
        }
        filterGroup.Children.Add(filterChoices);
        catalogControls.Children.Add(filterGroup);

        var sortChoices = new WrapPanel();
        var sortGroup = new StackPanel();
        sortGroup.Children.Add(FieldLabel("Trier"));
        foreach (var (label, value) in new[]
        {
            ("Plus récents", ProjectCatalogSort.MostRecent),
            ("Nom A–Z", ProjectCatalogSort.NameAscending)
        })
        {
            var choice = new RadioButton { Content = label, GroupName = "ProjectCatalogSort", IsChecked = value == sort };
            AutomationProperties.SetName(choice, $"Trier les projets : {label}");
            choice.Checked += (_, _) =>
            {
                sort = value;
                RefreshList();
            };
            sortChoices.Children.Add(choice);
        }
        sortGroup.Children.Add(sortChoices);
        catalogControls.Children.Add(sortGroup);
        panel.Children.Add(catalogControls);

        panel.Children.Add(projectList);
        search.TextChanged += (_, _) => RefreshList();
        RefreshList();
        return Page(panel, 1100);

        void RefreshList()
        {
            projectList.Children.Clear();
            var matchingProjects = ProjectCatalogQuery.Apply(_projects, search.Text, filter, sort);
            if (matchingProjects.Count == 0)
            {
                projectList.Children.Add(Paragraph(_projects.Count == 0
                    ? "Aucun projet enregistré."
                    : "Aucun projet ne correspond à la recherche et aux filtres."));
                return;
            }

            foreach (var project in matchingProjects)
            {
                var details = new StackPanel { Margin = new Thickness(0,0,14,0) };
                details.Children.Add(HeadingText(project.Name, 16));
                var mission = Muted(project.Mission.ReplaceLineEndings(" "));
                mission.TextWrapping = TextWrapping.NoWrap;
                mission.TextTrimming = TextTrimming.CharacterEllipsis;
                mission.ToolTip = project.Mission;
                details.Children.Add(mission);
                var status = Muted(State(project));
                status.VerticalAlignment = VerticalAlignment.Center;
                var open = new Button { Content = "Ouvrir", Tag = "\uE72A", Background = Brushes.Transparent };
                AutomationProperties.SetName(open, $"Ouvrir {project.Name}");
                open.Click += (_, _) => { _selectedProject = project; ShowProject(); };
                var info = new Grid();
                info.ColumnDefinitions.Add(new());
                info.ColumnDefinitions.Add(new() { Width = new GridLength(.72, GridUnitType.Star) });
                info.RowDefinitions.Add(new());
                info.RowDefinitions.Add(new() { Height = GridLength.Auto });
                info.Children.Add(details);
                info.Children.Add(status);
                info.SizeChanged += (_, _) =>
                {
                    bool small = info.ActualWidth < 440;
                    Grid.SetColumnSpan(details, small ? 2 : 1);
                    Grid.SetColumn(status, small ? 0 : 1);
                    Grid.SetColumnSpan(status, small ? 2 : 1);
                    Grid.SetRow(status, small ? 1 : 0);
                };
                projectList.Children.Add(Row(info, open));
            }
        }
    }

    private void ShowCreation()
    {
        var panel = PagePanel();
        panel.Children.Add(Brand("Nouveau projet"));
        var name = InputBox("Nom du projet", 40);
        var mission = InputBox("Mission", 115, true);
        panel.SizeChanged += (_, _) => mission.Height = panel.ActualWidth < 350 ? 74 : 115;
        panel.Children.Add(FieldLabel("Nom du projet"));
        panel.Children.Add(name);
        panel.Children.Add(FieldLabel("Mission"));
        panel.Children.Add(mission);
        var submit = PrimaryButton("Créer le projet");
        submit.IsEnabled = false;
        name.TextChanged += Update;
        mission.TextChanged += Update;
        void Update(object sender, TextChangedEventArgs e) => submit.IsEnabled =
            !string.IsNullOrWhiteSpace(name.Text) && !string.IsNullOrWhiteSpace(mission.Text);
        submit.Click += async (_, _) =>
        {
            submit.IsEnabled = false;
            try { await CreateProjectAsync(name.Text, mission.Text); }
            finally { submit.IsEnabled = true; }
        };
        var cancel = new Button { HorizontalAlignment = HorizontalAlignment.Left, Content = "Annuler", Background = Brushes.Transparent };
        cancel.Click += (_, _) => ShowHome();
        panel.Children.Add(Row(cancel, submit));
        Navigate("home", Page(panel, 600));
        name.Loaded += (_, _) => name.Focus();
    }

    private static string State(ProjectDto project) => project.ValidatedAt != null ? "Cadrage validé" :
        project.FramingStep is >= 1 and <= 8 ? StepTitles[project.FramingStep.Value - 1] : "Cadrage à commencer";

    private UIElement BuildProjectView()
    {
        if (_selectedProject is not { } project) return BuildHomeView();
        var panel = Split();
        var actionPanel = PagePanel();
        actionPanel.Children.Add(Brand(project.Name));
        var mission = Paragraph(project.Mission);
        mission.MaxHeight = 92;
        mission.TextTrimming = TextTrimming.WordEllipsis;
        actionPanel.Children.Add(mission);
        var expand = new Button { Content = "Afficher la mission", Foreground = Ink("Accent"),
            Background = Brushes.Transparent, HorizontalAlignment = HorizontalAlignment.Left,
            Padding = new Thickness(0,5,4,5), Margin = new Thickness(0,-10,0,14) };
        actionPanel.Children.Add(expand);
        mission.SizeChanged += (_, _) =>
        {
            var measure = Paragraph(project.Mission);
            measure.TextWrapping = TextWrapping.Wrap;
            measure.FontSize = mission.FontSize;
            measure.FontFamily = mission.FontFamily;
            measure.Measure(new Size(mission.ActualWidth, double.PositiveInfinity));
            expand.Visibility = measure.DesiredSize.Height - measure.Margin.Bottom > 92 ? Visibility.Visible : Visibility.Collapsed;
        };
        expand.Click += (_, _) =>
        {
            bool collapsed = mission.MaxHeight == 92;
            mission.MaxHeight = collapsed ? double.PositiveInfinity : 92;
            expand.Content = collapsed ? "Réduire" : "Afficher la mission";
        };
        actionPanel.Children.Add(Muted(State(project)));
        var start = PrimaryButton(!HasConversation(project.Id) ? "Démarrer le dialogue" : "Reprendre le dialogue",
            async (_, _) => await ShowAtelierAsync());
        start.Margin = new Thickness(0,16,0,0);
        actionPanel.Children.Add(start);
        var direct = new Button { Content = project.ValidatedAt != null ? "Consulter le cadrage" : "Édition directe",
            Background = Brushes.Transparent, HorizontalAlignment = HorizontalAlignment.Left, Margin = new Thickness(0,6,0,0) };
        direct.Click += async (_, _) => await OpenFramingAsync();
        actionPanel.Children.Add(direct);
        panel.Children.Add(actionPanel);
        panel.Children.Add(ScenePanel());
        return Page(panel, 1480);
    }

    private UIElement BuildFramingView()
    {
        if (_selectedProject is null || _draft is null) return BuildProjectView();
        var step = Math.Clamp(_draft.Step, 1, 8);
        var panel = Split(true);
        var editor = PagePanel();
        editor.Children.Add(Row(_selectedProject.Name + "   ›   Cadrage", HeadingText($"Étape {step} sur 8", 13, "Accent")));
        var progress = new System.Windows.Controls.Primitives.UniformGrid { Rows = 1 };
        for (int i = 1; i <= 8; i++)
            progress.Children.Add(new Border { Background = Ink(i <= step ? "Accent" : "Border"),
                Height = 3, CornerRadius = new CornerRadius(1.5), Margin = new Thickness(0,0,5,0) });
        editor.Children.Add(progress);
        if (_draft.ValidatedAt is not null)
        {
            var validationStatus = Muted("Cadrage validé · lecture seule");
            AutomationProperties.SetName(validationStatus, "Cadrage validé · lecture seule");
            editor.Children.Add(validationStatus);
        }
        editor.Children.Add(SectionPageHeading(StepTitles[step - 1]));
        if (_draft.ValidatedAt == null) editor.Children.Add(Paragraph(StepPrompts[step - 1]));
        var answer = InputBox("Écris ta réponse…", 106, multiline: true);
        answer.Text = _draft.Answers.ElementAtOrDefault(step - 1)?.Text ?? "";
        answer.IsReadOnly = _draft.ValidatedAt is not null;
        answer.TextChanged += (_, _) =>
        {
            if (_draft.Answers.Count >= step)
            {
                _draft.Answers[step - 1].Text = answer.Text;
                MarkFramingDirty();
            }
        };
        editor.Children.Add(answer);

        editor.Children.Add(FieldLabel("Nature de cette réponse"));
        var kinds = new WrapPanel { Margin = new Thickness(0, 0, 0, 12) };
        var kindValues = new[]
        {
            ("decision", "Décision"), ("proposal", "Proposition"),
            ("hypothesis", "Hypothèse"), ("question", "Question ouverte")
        };
        foreach (var (value, label) in kindValues)
        {
            var radio = new RadioButton
            {
                Content = label,
                GroupName = "AnswerKind",
                IsChecked = (_draft.Answers.ElementAtOrDefault(step - 1)?.Kind ?? "proposal") == value,
                IsEnabled = _draft.ValidatedAt is null,
                Tag = value
            };
            radio.Checked += (_, _) =>
            {
                if (_draft.Answers.Count >= step && radio.Tag is string selectedKind)
                {
                    _draft.Answers[step - 1].Kind = selectedKind;
                    MarkFramingDirty();
                }
            };
            kinds.Children.Add(radio);
        }
        editor.Children.Add(kinds);

        if (step == 5)
            editor.Children.Add(BuildBootModeEditor());
        if (step == 7)
            editor.Children.Add(BuildRequirementEditor());
        if (step == 8)
            editor.Children.Add(BuildReviewSummary());

        var controls = new WrapPanel { Margin = new Thickness(0, 16, 0, 0) };
        var back = new Button { Content = "Retour", Background = Brushes.Transparent, Margin = new Thickness(0, 0, 10, 0), IsEnabled = step > 1 && _draft.ValidatedAt is null };
        back.Click += async (_, _) => await GoToStepAsync(step - 1);
        if (back.IsEnabled) controls.Children.Add(back);
        if (_draft.ValidatedAt is null)
        {
            var save = new Button { Content = "Enregistrer", Tag = "\uE74E", Background = Brushes.Transparent, Margin = new Thickness(0, 0, 10, 0) };
            save.Click += async (_, _) => await SaveDraftAsync();
            controls.Children.Add(save);
            if (step < 8)
            {
                controls.Children.Add(PrimaryButton("Continuer", async (_, _) => await GoToStepAsync(step + 1)));
            }
            else
            {
                controls.Children.Add(PrimaryButton("Valider le cadrage", async (_, _) => await ValidateFramingAsync()));
            }
        }
        editor.Children.Add(controls);
        _framingSaveStatus = Muted(_framingSaveStatusText);
        AutomationProperties.SetName(_framingSaveStatus, _framingSaveStatusText);
        editor.Children.Add(_framingSaveStatus);

        panel.Children.Add(editor);
        panel.Children.Add(ScenePanel());
        return Page(panel, 1480);
    }

    private UIElement BuildBootModeEditor()
    {
        var card = new StackPanel();
        card.Children.Add(FieldLabel("Modes de démarrage"));
        var choices = new WrapPanel();
        foreach (var (value, label) in new[] { ("uefi", "UEFI"), ("bios_legacy", "BIOS / Legacy") })
        {
            var check = new CheckBox { Content = label, IsChecked = _draft!.BootModes.Contains(value), IsEnabled = _draft.ValidatedAt is null };
            check.Checked += (_, _) => SetBootMode(value, true);
            check.Unchecked += (_, _) => SetBootMode(value, false);
            choices.Children.Add(check);
        }
        card.Children.Add(choices);
        return card;
    }

    private void SetBootMode(string value, bool selected)
    {
        if (_draft is null) return;
        if (selected && !_draft.BootModes.Contains(value))
        {
            _draft.BootModes.Add(value);
            MarkFramingDirty();
        }
        if (!selected && _draft.BootModes.Remove(value)) MarkFramingDirty();
    }

    private UIElement BuildRequirementEditor()
    {
        if (_draft!.Requirements.Count == 0)
            _draft.Requirements.Add(new RequirementDto());
        var requirement = _draft.Requirements[0];
        var content = new StackPanel();
        content.Children.Add(FieldLabel("Exigence obligatoire"));
        var title = InputBox("Titre de l’exigence", 48);
        title.Text = requirement.Title;
        title.IsReadOnly = _draft.ValidatedAt is not null;
        title.TextChanged += (_, _) => { requirement.Title = title.Text; MarkFramingDirty(); };
        content.Children.Add(title);
        content.Children.Add(FieldLabel("Critère d’acceptation"));
        var acceptance = InputBox("Critère d’acceptation vérifiable", 82, multiline: true);
        acceptance.Text = requirement.Acceptance;
        acceptance.IsReadOnly = _draft.ValidatedAt is not null;
        acceptance.TextChanged += (_, _) => { requirement.Acceptance = acceptance.Text; MarkFramingDirty(); };
        content.Children.Add(acceptance);
        return content;
    }

    private UIElement BuildReviewSummary()
    {
        var summary = new StackPanel();
        for (var i = 0; i < _draft!.Answers.Count - 1; i++)
        {
            var answer = _draft.Answers[i];
            string kind = answer.Kind switch { "proposal" => "Proposition", "decision" => "Décision",
                "hypothesis" => "Hypothèse", _ => "Question ouverte" };
            summary.Children.Add(FieldLabel($"{StepTitles[i]} · {kind}"));
            summary.Children.Add(Paragraph(string.IsNullOrWhiteSpace(answer.Text) ? "Sans réponse" : answer.Text));
        }
        summary.Children.Add(FieldLabel("Démarrage"));
        summary.Children.Add(Paragraph(_draft.BootModes.Count == 0 ? "Non défini" :
            string.Join(" et ", _draft.BootModes.Select(m => m == "uefi" ? "UEFI" : "BIOS / Legacy"))));
        foreach (var item in _draft.Requirements)
        {
            summary.Children.Add(FieldLabel(item.Title));
            summary.Children.Add(Paragraph(item.Acceptance));
        }
        return summary;
    }

    private async Task CreateProjectAsync(string name, string mission)
    {
        if (_api is null) return;
        if (string.IsNullOrWhiteSpace(name) || string.IsNullOrWhiteSpace(mission))
        {
            MessageBox.Show(this, "Renseigne le nom et la mission du projet.", "Projet incomplet", MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }
        try
        {
            _selectedProject = await _api.CreateProjectDraftAsync(name.Trim(), mission.Trim());
            await RefreshProjectsAsync();
            ShowProject();
        }
        catch (Exception error)
        {
            ShowError(error);
        }
    }

    private async Task OpenFramingAsync()
    {
        if (_api is null || _selectedProject is null) return;
        if (!SavePendingAtelierDraft()) return;
        try
        {
            _draft = await _api.GetFramingAsync(_selectedProject.Id);
            _framingDirty = false;
            _framingSaveStatusText = _draft.ValidatedAt is null ? "Brouillon à jour" : "Cadrage validé";
            ShowFraming();
        }
        catch (Exception error)
        {
            ShowError(error);
        }
    }

    private async Task GoToStepAsync(int nextStep)
    {
        if (_draft is null || nextStep is < 1 or > 8) return;
        var previousStep = _draft.Step;
        _draft.Step = nextStep;
        MarkFramingDirty();
        if (!await SaveFramingAsync(validate: false))
        {
            if (_draft is not null) _draft.Step = previousStep;
            ShowFraming();
            return;
        }
        ShowFraming();
    }

    private async Task SaveDraftAsync()
    {
        if (_draft?.ValidatedAt is null)
            await SaveFramingAsync(validate: false, force: true);
    }

    private async Task ValidateFramingAsync()
    {
        if (_draft is null || _draft.Step != 8) return;
        if (await SaveFramingAsync(validate: true))
        {
            await RefreshProjectsAsync();
            _selectedProject = _projects.FirstOrDefault(project => project.Id == _selectedProject?.Id) ?? _selectedProject;
            ShowFraming();
        }
    }

    private async Task<bool> SaveFramingAsync(bool validate, bool force = false)
    {
        if (_api is null || _draft is null || _selectedProject is null) return false;
        if (!validate && !force && !_framingDirty) return true;
        _framingAutosaveTimer?.Stop();
        await _framingSaveLock.WaitAsync();
        try
        {
            if (!validate && !force && !_framingDirty) return true;
            var projectId = _selectedProject.Id;
            var editVersion = _framingEditVersion;
            var snapshot = CloneFraming(_draft);
            SetFramingSaveStatus("Enregistrement…");
            var wasEnabled = ViewHost.IsEnabled;
            if (validate) ViewHost.IsEnabled = false;
            FramingDraftDto saved;
            try
            {
                saved = await _api.SaveFramingAsync(projectId, snapshot, validate);
            }
            finally
            {
                if (validate) ViewHost.IsEnabled = wasEnabled;
            }

            if (_draft is null) return false;
            if (editVersion == _framingEditVersion)
            {
                FramingDraftSaveMerger.ApplyMetadataInPlace(_draft, saved);
                _framingDirty = false;
                SetFramingSaveStatus(validate ? "Cadrage validé" : "Brouillon enregistré");
            }
            else
            {
                _draft.Revision = saved.Revision;
                _framingDirty = true;
                SetFramingSaveStatus("Modifications en attente");
                if (_currentView == "framing") ScheduleFramingAutosave();
            }
            return true;
        }
        catch (FramingConflictException error)
        {
            SetFramingSaveStatus("Échec de l’enregistrement — recharge nécessaire");
            MessageBox.Show(this, error.Message, "Conflit de cadrage", MessageBoxButton.OK, MessageBoxImage.Warning);
        }
        catch (Exception error)
        {
            SetFramingSaveStatus("Échec de l’enregistrement — réessaie");
            ShowError(error);
        }
        finally
        {
            _framingSaveLock.Release();
        }
        return false;
    }

    private static FramingDraftDto CloneFraming(FramingDraftDto draft) => new()
    {
        Revision = draft.Revision,
        Step = draft.Step,
        ValidatedAt = draft.ValidatedAt,
        Answers = draft.Answers.Select(answer => new AnswerDto { Text = answer.Text, Kind = answer.Kind }).ToList(),
        BootModes = draft.BootModes.ToList(),
        Requirements = draft.Requirements.Select(requirement => new RequirementDto
        {
            Title = requirement.Title,
            Priority = requirement.Priority,
            Acceptance = requirement.Acceptance
        }).ToList()
    };

    private void MarkFramingDirty()
    {
        if (_draft?.ValidatedAt is not null) return;
        _framingEditVersion++;
        _framingDirty = true;
        SetFramingSaveStatus("Modifications en attente");
        if (_currentView == "framing") ScheduleFramingAutosave();
    }

    private void ScheduleFramingAutosave()
    {
        if (_framingAutosaveTimer is null)
        {
            _framingAutosaveTimer = new System.Windows.Threading.DispatcherTimer
            {
                Interval = TimeSpan.FromSeconds(1)
            };
            _framingAutosaveTimer.Tick += async (_, _) =>
            {
                _framingAutosaveTimer.Stop();
                if (_currentView == "framing" && _framingDirty)
                    await SaveFramingAsync(validate: false);
            };
        }
        _framingAutosaveTimer.Stop();
        _framingAutosaveTimer.Start();
    }

    private void SetFramingSaveStatus(string text)
    {
        _framingSaveStatusText = text;
        if (_framingSaveStatus is null) return;
        _framingSaveStatus.Text = text;
        AutomationProperties.SetName(_framingSaveStatus, text);
    }

    private async Task<bool> SaveBeforeLeavingFramingAsync()
    {
        if (_currentView != "framing" || _draft is null || _draft.ValidatedAt is not null)
            return true;
        while (_framingDirty)
            if (!await SaveFramingAsync(validate: false)) return false;
        return true;
    }

    private async Task RefreshProjectsAsync()
    {
        if (_api is null) return;
        _projects = await _api.GetProjectsAsync();
        if (_selectedProject is not null)
            _selectedProject = _projects.FirstOrDefault(project => project.Id == _selectedProject.Id) ?? _selectedProject;
    }

    private async void Home_Click(object sender, RoutedEventArgs e)
    {
        if (!SavePendingAtelierDraft()) return;
        if (!await SaveBeforeLeavingFramingAsync()) return;
        await RefreshProjectsAsync();
        ShowHome();
    }

    private async void Project_Click(object sender, RoutedEventArgs e)
    {
        if (!SavePendingAtelierDraft()) return;
        if (!await SaveBeforeLeavingFramingAsync()) return;
        await RefreshProjectsAsync();
        if (_selectedProject is null && _projects.Count > 0) _selectedProject = _projects[0];
        ShowProject();
    }

    private async void Settings_Click(object sender, RoutedEventArgs e)
    {
        if (!SavePendingAtelierDraft()) return;
        if (!await SaveBeforeLeavingFramingAsync()) return;
        ShowSettings();
    }

    private void ShowError(Exception error)
    {
        MessageBox.Show(this, error.Message, "Brume OS Studio", MessageBoxButton.OK, MessageBoxImage.Warning);
    }

    private Brush Ink(string name) => (Brush)FindResource(name + "Brush");
    private static StackPanel PagePanel() => new() { VerticalAlignment = VerticalAlignment.Center };

    private static ScrollViewer Page(FrameworkElement content, double maxWidth)
    {
        var wrapper = new Border { Child = content, MaxWidth = maxWidth, VerticalAlignment = VerticalAlignment.Center };
        var scroll = new ScrollViewer { Content = wrapper, VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
            HorizontalContentAlignment = HorizontalAlignment.Stretch, VerticalContentAlignment = VerticalAlignment.Stretch };
        scroll.SizeChanged += (_, _) =>
        {
            var pad = Math.Clamp(scroll.ActualWidth * .055, 15, 80);
            wrapper.Padding = new Thickness(pad, 16, pad, 16);
        };
        return scroll;
    }

    private static Grid Split(bool editing = false)
    {
        var grid = new Grid { VerticalAlignment = VerticalAlignment.Center };
        grid.ColumnDefinitions.Add(new());
        grid.ColumnDefinitions.Add(new());
        grid.RowDefinitions.Add(new() { Height = GridLength.Auto });
        grid.RowDefinitions.Add(new() { Height = GridLength.Auto });
        grid.SizeChanged += (_, _) =>
        {
            var width = grid.ActualWidth;
            var stacked = width < (editing ? 770 : 630);
            var left = editing ? Math.Max(445, width * .51) : Math.Max(290, width * .35);
            grid.ColumnDefinitions[0].Width = new GridLength(stacked ? 1 : left, GridUnitType.Star);
            grid.ColumnDefinitions[1].Width = new GridLength(stacked ? 0 : width - left, GridUnitType.Star);
            var image = (Image)grid.Children[1];
            Grid.SetColumn(image, stacked ? 0 : 1);
            Grid.SetRow(image, stacked ? 1 : 0);
            image.Margin = stacked ? new Thickness(0,20,0,0) : new Thickness(22,0,0,0);
            image.MaxHeight = stacked ? 230 : 575;
            image.VerticalAlignment = editing && grid.ActualHeight > 590 ? VerticalAlignment.Top : VerticalAlignment.Center;
        };
        return grid;
    }

    private static Image Picture(string name) => new()
    {
        Source = new BitmapImage(new Uri($"pack://application:,,,/Assets/{name}.png")),
        Stretch = Stretch.Uniform, IsHitTestVisible = false
    };

    private static Image ScenePanel() => Picture("Studio");

    private DockPanel Brand(string title)
    {
        var panel = new DockPanel { Margin = new Thickness(0,0,0,20) };
        var mark = Picture("Mark");
        mark.Width = 39;
        mark.Height = 37;
        mark.Margin = new Thickness(0,0,12,0);
        panel.Children.Add(mark);
        panel.Children.Add(HeadingText(title, 30));
        return panel;
    }

    private Border Row(string label, FrameworkElement right) => Row(HeadingText(label, 15), right);
    private Border Row(FrameworkElement left, FrameworkElement right)
    {
        var row = new DockPanel();
        DockPanel.SetDock(right, Dock.Right);
        right.VerticalAlignment = left.VerticalAlignment = VerticalAlignment.Center;
        row.Children.Add(right);
        row.Children.Add(left);
        return new Border { BorderBrush = Ink("Border"), BorderThickness = new Thickness(0,1,0,0),
            Padding = new Thickness(0,14,0,14), Child = row };
    }

    private TextBlock HeadingText(string text, double size, string color = "Text") => new()
    {
        Text = text, FontSize = size, FontWeight = FontWeights.SemiBold, Foreground = Ink(color),
        VerticalAlignment = VerticalAlignment.Center
    };

    private StackPanel PageHeading(string title, string subtitle) => new() { Children = { Brand(title), Paragraph(subtitle) } };
    private TextBlock SectionPageHeading(string text) => new()
    {
        Text = text, FontSize = 22, FontWeight = FontWeights.SemiBold, Margin = new Thickness(0,20,0,13)
    };
    private TextBlock Paragraph(string text) => new()
    {
        Text = text, Foreground = Ink("Text"), Margin = new Thickness(0,0,0,14), LineHeight = 23
    };
    private TextBlock Muted(string text, double left = 0) => new()
    {
        Text = text, Foreground = Ink("Muted"), Margin = new Thickness(left,3,0,0)
    };
    private static TextBlock FieldLabel(string text) => new()
    {
        Text = text, FontWeight = FontWeights.SemiBold, Margin = new Thickness(0,8,0,6)
    };
    private static TextBox InputBox(string label, double height, bool multiline = false)
    {
        var input = new TextBox
        {
            Height = height, AcceptsReturn = multiline,
            TextWrapping = multiline ? TextWrapping.Wrap : TextWrapping.NoWrap,
            VerticalContentAlignment = multiline ? VerticalAlignment.Top : VerticalAlignment.Center,
            VerticalScrollBarVisibility = multiline ? ScrollBarVisibility.Auto : ScrollBarVisibility.Disabled,
            Margin = new Thickness(0,0,0,8)
        };
        AutomationProperties.SetName(input, label);
        return input;
    }

    private Button PrimaryButton(string content) => PrimaryButton(content, null);

    private Button PrimaryButton(string content, RoutedEventHandler? onClick)
    {
        var button = new Button
        {
            Content = content,
            HorizontalAlignment = HorizontalAlignment.Left,
            Background = (Brush)FindResource("AccentBrush"),
            Foreground = new SolidColorBrush(Color.FromRgb(14, 24, 21)),
            FontWeight = FontWeights.SemiBold
        };
        if (onClick is not null) button.Click += onClick;
        return button;
    }
}