using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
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

    public MainWindow()
    {
        InitializeComponent();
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
        _api?.Dispose();
        _backend.Dispose();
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
        panel.Children.Add(Paragraph("L’application WPF est lancée, mais son backend local Python est indisponible. Lance-la depuis le dépôt Brume OS Studio avec Python installé."));
        return new ScrollViewer { Content = panel, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
    }

    private void ShowHome()
    {
        _currentView = "home";
        ViewHost.Content = BuildHomeView();
    }

    private void ShowProject()
    {
        _currentView = "project";
        ViewHost.Content = BuildProjectView();
    }

    private void ShowFraming()
    {
        _currentView = "framing";
        ViewHost.Content = BuildFramingView();
    }

    private void ShowSettings()
    {
        _currentView = "settings";
        var panel = PagePanel();
        panel.Children.Add(PageHeading("Paramètres", "Réglages disponibles dans cette tranche locale."));
        panel.Children.Add(Card(new StackPanel
        {
            Children =
            {
                SectionPageHeading("Intégrations"),
                Paragraph("Les fournisseurs de modèles, les agents, l’orchestration et les VMs ne sont pas encore intégrés. Aucun état de connexion ou quota n’est simulé.")
            }
        }));
        ViewHost.Content = new ScrollViewer { Content = panel, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
    }

    private UIElement BuildHomeView()
    {
        var panel = PagePanel();
        panel.Children.Add(PageHeading("Brume OS Studio", "Atelier local de création d’OS Linux — version de développement Windows."));

        var columns = new Grid { Margin = new Thickness(0, 10, 0, 0) };
        columns.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1.3, GridUnitType.Star) });
        columns.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(0.9, GridUnitType.Star) });

        var projectList = new StackPanel();
        projectList.Children.Add(SectionPageHeading("Projets locaux"));
        if (_projects.Count == 0)
        {
            projectList.Children.Add(Paragraph("Aucun projet pour l’instant. Crée un projet à droite pour commencer son cadrage."));
        }
        foreach (var project in _projects)
        {
            var row = new Grid { Margin = new Thickness(0, 0, 14, 10) };
            row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            row.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
            var cardBody = new StackPanel();
            cardBody.Children.Add(SectionPageHeading(project.Name));
            cardBody.Children.Add(Paragraph(project.Mission));
            cardBody.Children.Add(Muted(project.ValidatedAt is not null
                ? "Cadrage validé"
                : project.FramingStep is null ? "Cadrage à commencer" : $"Brouillon — étape {project.FramingStep}/8"));
            var card = Card(cardBody);
            Grid.SetColumn(card, 0);
            row.Children.Add(card);
            var open = new Button { Content = "Ouvrir", VerticalAlignment = VerticalAlignment.Center, Margin = new Thickness(10, 0, 0, 0) };
            open.Click += async (_, _) =>
            {
                if (!await SaveBeforeLeavingFramingAsync()) return;
                _selectedProject = project;
                ShowProject();
            };
            Grid.SetColumn(open, 1);
            row.Children.Add(open);
            projectList.Children.Add(row);
        }
        Grid.SetColumn(projectList, 0);
        columns.Children.Add(projectList);

        var nameBox = InputBox("Nom du projet OS", 50);
        var missionBox = InputBox("Décris la mission de l’OS…", 130, multiline: true);
        var createPanel = new StackPanel();
        createPanel.Children.Add(SectionPageHeading("Nouveau projet"));
        createPanel.Children.Add(Paragraph("La première cible reste Arch Linux sur PC Intel/AMD."));
        createPanel.Children.Add(FieldLabel("Nom"));
        createPanel.Children.Add(nameBox);
        createPanel.Children.Add(FieldLabel("Mission"));
        createPanel.Children.Add(missionBox);
        var createButton = PrimaryButton("Créer le projet");
        createButton.Margin = new Thickness(0, 16, 0, 0);
        createButton.Click += async (_, _) => await CreateProjectAsync(nameBox.Text, missionBox.Text);
        createPanel.Children.Add(createButton);
        var createCard = Card(createPanel);
        createCard.Margin = new Thickness(14, 0, 0, 0);
        Grid.SetColumn(createCard, 1);
        columns.Children.Add(createCard);

        panel.Children.Add(columns);
        return new ScrollViewer { Content = panel, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
    }

    private UIElement BuildProjectView()
    {
        var panel = PagePanel();
        if (_selectedProject is null)
        {
            panel.Children.Add(PageHeading("Projet", "Choisis ou crée un projet depuis Accueil."));
            return new ScrollViewer { Content = panel, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
        }

        panel.Children.Add(PageHeading(_selectedProject.Name, "Projet local · Arch Linux · PC Intel/AMD"));
        panel.Children.Add(Card(new StackPanel
        {
            Children =
            {
                SectionPageHeading("Mission"),
                Paragraph(_selectedProject.Mission)
            }
        }));

        var framingState = _selectedProject.ValidatedAt is not null
            ? "Cadrage validé"
            : _selectedProject.FramingStep is null ? "Cadrage à commencer" : $"Brouillon enregistré — étape {_selectedProject.FramingStep}/8";
        var actionPanel = new StackPanel { Orientation = Orientation.Horizontal, VerticalAlignment = VerticalAlignment.Center };
        actionPanel.Children.Add(PrimaryButton(_selectedProject.ValidatedAt is null ? "Commencer / reprendre le cadrage" : "Consulter le cadrage", async (_, _) => await OpenFramingAsync()));
        actionPanel.Children.Add(Muted(framingState, 16));
        panel.Children.Add(actionPanel);
        panel.Children.Add(ScenePanel());
        return new ScrollViewer { Content = panel, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
    }

    private UIElement BuildFramingView()
    {
        var panel = PagePanel();
        if (_selectedProject is null || _draft is null)
        {
            panel.Children.Add(PageHeading("Cadrage", "Ouvre un projet avant de commencer."));
            return new ScrollViewer { Content = panel, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
        }

        var step = Math.Clamp(_draft.Step, 1, 8);
        panel.Children.Add(PageHeading($"Cadrage · {_selectedProject.Name}", $"Étape {step} sur 8 · {StepTitles[step - 1]}"));
        panel.Children.Add(new ProgressBar
        {
            Minimum = 0, Maximum = 8, Value = step, Height = 6,
            Foreground = (Brush)FindResource("AccentBrush"), Background = (Brush)FindResource("SurfaceRaisedBrush"),
            Margin = new Thickness(0, 0, 0, 18)
        });

        var editor = new StackPanel();
        editor.Children.Add(SectionPageHeading(StepTitles[step - 1]));
        editor.Children.Add(Paragraph(StepPrompts[step - 1]));
        var answer = InputBox("Écris ta réponse…", 170, multiline: true);
        answer.Text = _draft.Answers.ElementAtOrDefault(step - 1)?.Text ?? "";
        answer.IsReadOnly = _draft.ValidatedAt is not null;
        answer.TextChanged += (_, _) =>
        {
            if (_draft.Answers.Count >= step)
                _draft.Answers[step - 1].Text = answer.Text;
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
                    _draft.Answers[step - 1].Kind = selectedKind;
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

        var controls = new StackPanel { Orientation = Orientation.Horizontal, Margin = new Thickness(0, 16, 0, 0) };
        var back = new Button { Content = "Retour", Margin = new Thickness(0, 0, 10, 0), IsEnabled = step > 1 && _draft.ValidatedAt is null };
        back.Click += async (_, _) => await GoToStepAsync(step - 1);
        controls.Children.Add(back);
        if (_draft.ValidatedAt is null)
        {
            var save = new Button { Content = "Enregistrer le brouillon", Margin = new Thickness(0, 0, 10, 0) };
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
        else
        {
            controls.Children.Add(Muted("Validé — lecture seule", 16));
        }
        editor.Children.Add(controls);

        panel.Children.Add(Card(editor));
        panel.Children.Add(ScenePanel());
        return new ScrollViewer { Content = panel, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
    }

    private UIElement BuildBootModeEditor()
    {
        var card = new StackPanel();
        card.Children.Add(FieldLabel("Modes de démarrage"));
        card.Children.Add(Paragraph("Choisis les cibles de démarrage prévues; cela ne constitue pas un test de compatibilité."));
        var choices = new WrapPanel();
        foreach (var (value, label) in new[] { ("uefi", "UEFI"), ("bios_legacy", "BIOS / Legacy") })
        {
            var check = new CheckBox { Content = label, IsChecked = _draft!.BootModes.Contains(value), IsEnabled = _draft.ValidatedAt is null };
            check.Checked += (_, _) => SetBootMode(value, true);
            check.Unchecked += (_, _) => SetBootMode(value, false);
            choices.Children.Add(check);
        }
        card.Children.Add(choices);
        return Card(card);
    }

    private void SetBootMode(string value, bool selected)
    {
        if (_draft is null) return;
        if (selected && !_draft.BootModes.Contains(value)) _draft.BootModes.Add(value);
        if (!selected) _draft.BootModes.Remove(value);
    }

    private UIElement BuildRequirementEditor()
    {
        if (_draft!.Requirements.Count == 0)
            _draft.Requirements.Add(new RequirementDto());
        var requirement = _draft.Requirements[0];
        var content = new StackPanel();
        content.Children.Add(FieldLabel("Exigence obligatoire"));
        content.Children.Add(Paragraph("Chaque exigence obligatoire doit avoir un critère d’acceptation vérifiable."));
        var title = InputBox("Titre de l’exigence", 48);
        title.Text = requirement.Title;
        title.IsReadOnly = _draft.ValidatedAt is not null;
        title.TextChanged += (_, _) => requirement.Title = title.Text;
        content.Children.Add(title);
        var acceptance = InputBox("Critère d’acceptation vérifiable", 82, multiline: true);
        acceptance.Text = requirement.Acceptance;
        acceptance.IsReadOnly = _draft.ValidatedAt is not null;
        acceptance.TextChanged += (_, _) => requirement.Acceptance = acceptance.Text;
        content.Children.Add(acceptance);
        return Card(content);
    }

    private UIElement BuildReviewSummary()
    {
        var summary = new StackPanel();
        summary.Children.Add(FieldLabel("Résumé actuel"));
        var completed = _draft!.Answers.Count(answer => !string.IsNullOrWhiteSpace(answer.Text));
        summary.Children.Add(Paragraph($"{completed}/8 réponses renseignées · modes : {(_draft.BootModes.Count == 0 ? "aucun" : string.Join(", ", _draft.BootModes))}"));
        summary.Children.Add(Paragraph($"Exigences saisies : {_draft.Requirements.Count(requirement => !string.IsNullOrWhiteSpace(requirement.Title))}. Vérifie le critère obligatoire à l’étape 7."));
        if (_draft.ValidatedAt is not null)
            summary.Children.Add(Paragraph("Ce cadrage a déjà été validé."));
        return Card(summary);
    }

    private UIElement ScenePanel()
    {
        var content = new StackPanel();
        content.Children.Add(SectionPageHeading("Atelier"));
        content.Children.Add(Muted("Illustration d’ambiance · aucun état d’agent réel", 12));
        content.Children.Add(new Viewbox
        {
            Stretch = Stretch.Uniform,
            MaxHeight = 340,
            Child = BuildIsometricScene()
        });
        return Card(content);
    }

    private static Canvas BuildIsometricScene()
    {
        var canvas = new Canvas { Width = 660, Height = 360, Background = new SolidColorBrush(Color.FromRgb(16, 21, 30)) };
        AddRoom(canvas, "Coordination", "40,112 150,55 260,112 150,172", "#314654", 120, 103);
        AddRoom(canvas, "Postes", "150,172 260,112 370,172 260,232", "#27443F", 226, 164);
        AddRoom(canvas, "Serveurs / VM", "260,112 370,55 480,112 370,172", "#3C3D58", 320, 104);
        AddRoom(canvas, "Pause", "150,232 260,172 370,232 260,292", "#4B4039", 225, 224);
        var note = new TextBlock
        {
            Text = "QUATRE ESPACES · SCÈNE DÉCORATIVE",
            Foreground = new SolidColorBrush(Color.FromRgb(154, 166, 181)),
            FontSize = 12
        };
        Canvas.SetLeft(note, 150);
        Canvas.SetTop(note, 320);
        canvas.Children.Add(note);
        return canvas;
    }

    private static void AddRoom(Canvas canvas, string label, string points, string fill, double left, double top)
    {
        var brush = (Brush)new BrushConverter().ConvertFromString(fill)!;
        var polygon = new Polygon
        {
            Points = PointCollection.Parse(points),
            Fill = brush,
            Stroke = new SolidColorBrush(Color.FromRgb(132, 170, 160)),
            StrokeThickness = 2
        };
        canvas.Children.Add(polygon);
        var text = new TextBlock
        {
            Text = label,
            Foreground = Brushes.White,
            FontWeight = FontWeights.SemiBold,
            FontSize = 15,
            Width = 150,
            TextAlignment = TextAlignment.Center
        };
        Canvas.SetLeft(text, left);
        Canvas.SetTop(text, top);
        canvas.Children.Add(text);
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
        try
        {
            _draft = await _api.GetFramingAsync(_selectedProject.Id);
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
        if (await SaveFramingAsync(validate: false))
            ShowFraming();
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

    private async Task<bool> SaveFramingAsync(bool validate)
    {
        if (_api is null || _draft is null || _selectedProject is null) return false;
        try
        {
            _draft = await _api.SaveFramingAsync(_selectedProject.Id, _draft, validate);
            return true;
        }
        catch (FramingConflictException error)
        {
            MessageBox.Show(this, error.Message, "Conflit de cadrage", MessageBoxButton.OK, MessageBoxImage.Warning);
        }
        catch (Exception error)
        {
            ShowError(error);
        }
        return false;
    }

    private async Task<bool> SaveBeforeLeavingFramingAsync()
    {
        if (_currentView != "framing" || _draft is null || _draft.ValidatedAt is not null)
            return true;
        return await SaveFramingAsync(validate: false);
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
        if (!await SaveBeforeLeavingFramingAsync()) return;
        await RefreshProjectsAsync();
        ShowHome();
    }

    private async void Project_Click(object sender, RoutedEventArgs e)
    {
        if (!await SaveBeforeLeavingFramingAsync()) return;
        if (_selectedProject is null && _projects.Count > 0) _selectedProject = _projects[0];
        ShowProject();
    }

    private async void Settings_Click(object sender, RoutedEventArgs e)
    {
        if (!await SaveBeforeLeavingFramingAsync()) return;
        ShowSettings();
    }

    private void ShowError(Exception error)
    {
        MessageBox.Show(this, error.Message, "Brume OS Studio", MessageBoxButton.OK, MessageBoxImage.Warning);
    }

    private StackPanel PagePanel() => new()
    {
        Margin = new Thickness(4, 4, 4, 10),
        MaxWidth = 1160,
        HorizontalAlignment = HorizontalAlignment.Left
    };

    private StackPanel PageHeading(string title, string subtitle)
    {
        var heading = new StackPanel { Margin = new Thickness(0, 0, 0, 18) };
        heading.Children.Add(new TextBlock
        {
            Text = title,
            FontSize = 32,
            FontWeight = FontWeights.SemiBold,
            Margin = new Thickness(0, 0, 0, 7)
        });
        heading.Children.Add(new TextBlock
        {
            Text = subtitle,
            FontSize = 14,
            Foreground = (Brush)FindResource("MutedBrush")
        });
        return heading;
    }

    private TextBlock SectionPageHeading(string text) => new()
    {
        Text = text,
        FontSize = 19,
        FontWeight = FontWeights.SemiBold,
        Margin = new Thickness(0, 2, 0, 8)
    };

    private TextBlock Paragraph(string text) => new()
    {
        Text = text,
        FontSize = 14,
        Foreground = (Brush)FindResource("MutedBrush"),
        Margin = new Thickness(0, 0, 0, 10),
        LineHeight = 22
    };

    private TextBlock Muted(string text, double left = 0) => new()
    {
        Text = text,
        FontSize = 12,
        Foreground = (Brush)FindResource("MutedBrush"),
        Margin = new Thickness(left, 0, 0, 8)
    };

    private static TextBlock FieldLabel(string text) => new()
    {
        Text = text,
        FontSize = 13,
        FontWeight = FontWeights.SemiBold,
        Margin = new Thickness(0, 12, 0, 6)
    };

    private static TextBox InputBox(string placeholder, double height, bool multiline = false) => new()
    {
        Text = "",
        MinHeight = height,
        AcceptsReturn = multiline,
        TextWrapping = multiline ? TextWrapping.Wrap : TextWrapping.NoWrap,
        VerticalContentAlignment = multiline ? VerticalAlignment.Top : VerticalAlignment.Center,
        VerticalScrollBarVisibility = multiline ? ScrollBarVisibility.Auto : ScrollBarVisibility.Disabled,
        Margin = new Thickness(0, 0, 0, 8),
        ToolTip = placeholder
    };

    private Border Card(UIElement content) => new()
    {
        Background = (Brush)FindResource("SurfaceBrush"),
        BorderBrush = (Brush)FindResource("BorderBrush"),
        BorderThickness = new Thickness(1),
        CornerRadius = new CornerRadius(14),
        Padding = new Thickness(18),
        Margin = new Thickness(0, 0, 0, 14),
        Child = content
    };

    private Button PrimaryButton(string content) => PrimaryButton(content, null);

    private Button PrimaryButton(string content, RoutedEventHandler? onClick)
    {
        var button = new Button
        {
            Content = content,
            Background = (Brush)FindResource("AccentBrush"),
            Foreground = new SolidColorBrush(Color.FromRgb(14, 24, 21)),
            FontWeight = FontWeights.SemiBold
        };
        if (onClick is not null) button.Click += onClick;
        return button;
    }
}
