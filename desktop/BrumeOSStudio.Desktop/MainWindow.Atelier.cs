using System.IO;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Media;
using BrumeOSStudio.Desktop.Models;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop;

public partial class MainWindow
{
    private readonly AtelierConversationStore _atelierStore = new();
    private readonly CancellationTokenSource _atelierLifetime = new();
    private List<AtelierMessage> _atelierMessages = [];
    private FramingDraftDto? _atelierDraft;
    private TextBox? _atelierMessageInput;
    private TextBlock? _atelierDraftStatusText;
    private string _atelierComposerDraft = "";
    private string _atelierStatus = "";
    private bool _atelierSending;

    private async Task ShowAtelierAsync()
    {
        if (_api is null || _selectedProject is null) return;
        try
        {
            _atelierMessages = _atelierStore.Load(_selectedProject.Id).ToList();
            _atelierComposerDraft = _atelierStore.LoadDraft(_selectedProject.Id);
            _atelierDraft = await _api.GetFramingAsync(_selectedProject.Id, _atelierLifetime.Token);
            _atelierStatus = "";
            ShowAtelier();
        }
        catch (OperationCanceledException) when (_atelierLifetime.IsCancellationRequested)
        {
        }
        catch (Exception error)
        {
            ShowError(error);
        }
    }

    private void ShowAtelier()
    {
        Navigate("atelier", BuildAtelierView());
        DockBar.IsEnabled = !_atelierSending;
    }

    private bool HasConversation(string id)
    {
        try { return _atelierStore.Load(id).Count > 0; }
        catch (Exception) { return true; } // L’ouverture détaillera l’erreur sans écraser le fichier.
    }

    private UIElement BuildAtelierView()
    {
        if (_selectedProject is null) return BuildHomeView();
        var panel = new DockPanel { MaxWidth = 850, Margin = new Thickness(24,8,24,0) };
        var edit = new Button { Content = "Édition directe", Background = Brushes.Transparent, Foreground = Ink("Accent") };
        edit.Click += async (_, _) => await OpenFramingAsync();
        edit.IsEnabled = !_atelierSending;
        var header = Row(_selectedProject.Name + "   ›   Cadrage", edit);
        DockPanel.SetDock(header, Dock.Top);
        panel.Children.Add(header);
        var compose = new StackPanel();
        DockPanel.SetDock(compose, Dock.Bottom);
        panel.Children.Add(compose);
        var available = HermesCliLocator.Find() != null;
        if (!available) compose.Children.Add(Muted("Hermes introuvable. L’édition directe reste disponible."));
        if (_atelierStatus.Length > 0) compose.Children.Add(Muted(_atelierStatus));
        var first = _atelierMessages.Count == 0;
        _atelierMessageInput = InputBox("Réponse libre", 74, true);
        _atelierMessageInput.Text = _atelierComposerDraft;
        var send = PrimaryButton(first ? "Lancer le dialogue" : "Envoyer", async (_, _) => await SendAtelierMessageAsync());
        send.IsEnabled = available && !_atelierSending;
        if (!first && !_atelierSending)
        {
            compose.Children.Add(_atelierMessageInput);
            var input = _atelierMessageInput;
            var projectId = _selectedProject.Id;
            _atelierDraftStatusText = Muted(_atelierComposerDraft.Length == 0
                ? "Aucune réponse non envoyée"
                : "Réponse enregistrée localement");
            compose.Children.Add(_atelierDraftStatusText);
            input.TextChanged += (_, _) => SaveAtelierComposerDraft(projectId, input);
            _atelierMessageInput.KeyDown += async (_, e) =>
            {
                if (e.Key == System.Windows.Input.Key.Enter && System.Windows.Input.Keyboard.Modifiers == System.Windows.Input.ModifierKeys.Control)
                {
                    e.Handled = true;
                    if (send.IsEnabled) await SendAtelierMessageAsync();
                }
            };
        }
        if (!_atelierSending && !first) compose.Children.Add(send);
        var messages = new StackPanel();
        if (first)
        {
            messages.Children.Add(SectionPageHeading("Point de départ"));
            messages.Children.Add(Paragraph(_selectedProject.Mission));
            messages.Children.Add(Muted("La mission, le cadrage et la conversation seront transmis au fournisseur configuré dans Hermes."));
        }
        if (first)
        {
            send.Margin = new Thickness(0,20,0,0);
            messages.Children.Add(send);
            messages.VerticalAlignment = VerticalAlignment.Center;
        }
        foreach (var message in _atelierMessages)
        {
            bool assistant = message.Role == "assistant";
            messages.Children.Add(HeadingText(assistant ? "Coordinateur" : "Vous", 13, assistant ? "Accent" : "Muted"));
            foreach (var raw in message.Text.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
            {
                var parts = raw.Split(':', 2, StringSplitOptions.TrimEntries);
                if (assistant && parts.Length == 2 && parts[0] is "Synthèse" or "Conseil" or "Question")
                {
                    if (parts[0] == "Question") messages.Children.Add(SectionPageHeading(parts[1]));
                    else { messages.Children.Add(FieldLabel(parts[0])); messages.Children.Add(Paragraph(parts[1])); }
                }
                else messages.Children.Add(Paragraph(raw));
            }
            if (message.Proposal is { } proposal) messages.Children.Add(BuildProposalCard(proposal));
        }
        var history = new ScrollViewer { Content = messages, VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Margin = new Thickness(0,0,0,12) };
        history.Loaded += (_, _) => history.ScrollToEnd();
        panel.Children.Add(history);
        return panel;
    }

    private UIElement BuildProposalCard(FramingProposal proposal)
    {
        var content = new StackPanel();
        content.Children.Add(FieldLabel($"Proposition · {StepTitles[proposal.Step - 1]}"));
        content.Children.Add(Paragraph(proposal.Text));
        if (_atelierDraft?.ValidatedAt is not null)
        {
            content.Children.Add(Muted("Cadrage validé : cette proposition ne peut pas être appliquée."));
        }
        else
        {
            var apply = new Button
            {
                Content = "Appliquer au brouillon",
                HorizontalAlignment = HorizontalAlignment.Left,
                Background = Ink("SurfaceRaised"),
                IsEnabled = !_atelierSending && _atelierDraft is not null
            };
            AutomationProperties.SetName(apply, $"Appliquer la proposition à l’étape {proposal.Step} du brouillon");
            apply.Click += async (_, _) => await ApplyAtelierProposalAsync(proposal);
            content.Children.Add(apply);
        }
        return new Border
        {
            BorderBrush = Ink("Accent"),
            BorderThickness = new Thickness(1, 1, 1, 1),
            CornerRadius = new CornerRadius(8),
            Padding = new Thickness(12),
            Margin = new Thickness(0, 0, 0, 2),
            Child = content
        };
    }

    private async Task SendAtelierMessageAsync()
    {
        if (_atelierSending || _atelierMessageInput is null ||
            _selectedProject is null || _atelierDraft is null)
            return;

        var text = _atelierMessageInput.Text.Trim();
        if (text.Length == 0 && _atelierMessages.Count == 0) text = "Guide-moi à partir de la mission du projet.";
        if (text.Length == 0) return;
        var project = _selectedProject;
        var previousMessages = _atelierMessages.ToList();
        _atelierMessages.Add(new AtelierMessage("user", text, DateTimeOffset.UtcNow));
        try
        {
            _atelierStore.Save(project.Id, _atelierMessages, composerDraft: "");
        }
        catch (Exception error)
        {
            _atelierMessages = previousMessages;
            ShowError(error);
            return;
        }

        _atelierComposerDraft = "";
        _atelierMessageInput.Text = "";
        _atelierSending = true;
        DockBar.IsEnabled = false;
        _atelierStatus = "Réflexion en cours…";
        ShowAtelier();
        var responseReceived = false;
        try
        {
            var executable = HermesCliLocator.Find()
                ?? throw new InvalidOperationException("Le CLI Hermes est introuvable.");
            var dataDirectory = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "BrumeOSStudio");
            Directory.CreateDirectory(dataDirectory);
            var provider = new HermesTextProvider(executable, dataDirectory, ReadHermesModel());
            using var timeout = new CancellationTokenSource(TimeSpan.FromMinutes(3));
            using var request = CancellationTokenSource.CreateLinkedTokenSource(timeout.Token, _atelierLifetime.Token);
            var prompt = AtelierCoordinator.BuildPrompt(project, _atelierDraft, previousMessages, text);
            var response = await provider.CompleteAsync(prompt, request.Token);
            responseReceived = true;
            var turn = AtelierCoordinator.ParseResponse(response);
            var assistantMessage = new AtelierMessage("assistant", turn.Reply, DateTimeOffset.UtcNow, turn.Proposal);
            _atelierMessages.Add(assistantMessage);
            try
            {
                _atelierStore.Save(project.Id, _atelierMessages);
            }
            catch
            {
                _atelierMessages.Remove(assistantMessage);
                throw;
            }
            _atelierStatus = "";
        }
        catch (OperationCanceledException) when (_atelierLifetime.IsCancellationRequested)
        {
            return;
        }
        catch (Exception)
        {
            _atelierStatus = responseReceived
                ? "Réponse reçue mais non enregistrée localement. Le brouillon reste inchangé."
                : "Hermes n’a pas répondu. Le message est conservé localement; vérifie le fournisseur et le modèle.";
        }
        finally
        {
            _atelierSending = false;
            if (!_atelierLifetime.IsCancellationRequested && _currentView == "atelier")
                ShowAtelier();
        }
    }

    private async Task ApplyAtelierProposalAsync(FramingProposal proposal)
    {
        if (_api is null || _selectedProject is null) return;
        var project = _selectedProject;
        FramingDraftDto current;
        try
        {
            current = await _api.GetFramingAsync(project.Id, _atelierLifetime.Token);
        }
        catch (OperationCanceledException) when (_atelierLifetime.IsCancellationRequested)
        {
            return;
        }
        catch (Exception error)
        {
            ShowError(error);
            return;
        }
        if (current.ValidatedAt is not null)
        {
            _atelierDraft = current;
            _atelierStatus = "Cadrage validé : cette proposition ne peut pas être appliquée.";
            ShowAtelier();
            return;
        }
        var existingText = current.Answers.ElementAtOrDefault(proposal.Step - 1)?.Text;
        var replacementNotice = string.IsNullOrWhiteSpace(existingText)
            ? "Une réponse existante à cette étape sera remplacée si elle en contient une."
            : "La réponse actuellement enregistrée à cette étape sera remplacée.";
        var consent = MessageBox.Show(
            this,
            $"Copier cette proposition dans le brouillon de l’étape {proposal.Step} ?\n{replacementNotice}\n\nLe cadrage ne sera pas validé et aucune exécution ne sera lancée.",
            "Appliquer une proposition",
            MessageBoxButton.YesNo,
            MessageBoxImage.Question,
            MessageBoxResult.No);
        if (consent != MessageBoxResult.Yes) return;

        try
        {
            var updated = FramingProposalApplier.Apply(current, proposal);
            var saved = await _api.SaveFramingAsync(project.Id, updated, validate: false, _atelierLifetime.Token);
            if (_selectedProject?.Id == project.Id) _atelierDraft = saved;
            await RefreshProjectsAsync();
            _atelierStatus = $"Proposition copiée dans le brouillon de l’étape {proposal.Step}; cadrage non validé.";
        }
        catch (OperationCanceledException) when (_atelierLifetime.IsCancellationRequested)
        {
        }
        catch (Exception error)
        {
            ShowError(error);
        }
        if (!_atelierLifetime.IsCancellationRequested && _currentView == "atelier")
            ShowAtelier();
    }

    private void CancelAtelierRequest()
    {
        _currentView = "closed";
        _atelierLifetime.Cancel();
    }

    private void SaveAtelierComposerDraft(string projectId, TextBox input)
    {
        _atelierComposerDraft = input.Text;
        try
        {
            _atelierStore.SaveDraft(projectId, _atelierComposerDraft);
            if (_atelierDraftStatusText is not null)
                _atelierDraftStatusText.Text = _atelierComposerDraft.Length == 0
                    ? "Aucune réponse non envoyée"
                    : "Réponse enregistrée localement";
        }
        catch (Exception)
        {
            if (_atelierDraftStatusText is not null)
                _atelierDraftStatusText.Text = "Réponse non enregistrée";
        }
    }

    private bool SavePendingAtelierDraft()
    {
        if (_currentView != "atelier" || _selectedProject is null || _atelierMessageInput is null)
            return true;
        try
        {
            _atelierComposerDraft = _atelierMessageInput.Text;
            _atelierStore.SaveDraft(_selectedProject.Id, _atelierComposerDraft);
            if (_atelierDraftStatusText is not null)
                _atelierDraftStatusText.Text = _atelierComposerDraft.Length == 0
                    ? "Aucune réponse non envoyée"
                    : "Réponse enregistrée localement";
            return true;
        }
        catch (Exception error)
        {
            if (_atelierDraftStatusText is not null)
                _atelierDraftStatusText.Text = "Réponse non enregistrée";
            ShowError(error);
            return false;
        }
    }
}