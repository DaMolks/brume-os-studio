namespace BrumeOSStudio.Desktop.Services;

public enum HermesRouteEventKind
{
    FallbackSelected,
    Completed,
    Failed
}

public sealed record HermesRouteEvent(
    string ProfileId,
    string AttemptedModel,
    HermesRouteEventKind Kind,
    HermesFailureKind? FailureKind,
    string? NextModel,
    string? ProjectId = null);

public sealed record HermesUsageEvent(
    string ProfileId,
    string Model,
    HermesTokenUsage Usage,
    string? ProjectId);

public sealed record HermesRoutedResponse(
    string Text,
    string SelectedModel,
    bool UsedFallback,
    HermesTokenUsage? Usage = null);

public sealed class HermesModelRouter
{
    private readonly Func<string, AgentModelSettings, CancellationToken, Task<HermesProviderResult>> _complete;
    private readonly Action<HermesRouteEvent> _eventSink;
    private readonly Action<HermesUsageEvent>? _usageSink;

    public HermesModelRouter(
        Func<string, AgentModelSettings, CancellationToken, Task<string>> complete,
        Action<HermesRouteEvent> eventSink)
    {
        ArgumentNullException.ThrowIfNull(complete);
        _complete = async (prompt, settings, cancellationToken) =>
            new HermesProviderResult(await complete(prompt, settings, cancellationToken), null);
        _eventSink = eventSink ?? throw new ArgumentNullException(nameof(eventSink));
    }

    private HermesModelRouter(
        Func<string, AgentModelSettings, CancellationToken, Task<HermesProviderResult>> complete,
        Action<HermesRouteEvent> eventSink,
        Action<HermesUsageEvent> usageSink)
    {
        _complete = complete ?? throw new ArgumentNullException(nameof(complete));
        _eventSink = eventSink ?? throw new ArgumentNullException(nameof(eventSink));
        _usageSink = usageSink ?? throw new ArgumentNullException(nameof(usageSink));
    }

    public static HermesModelRouter WithJournal(
        Func<string, AgentModelSettings, CancellationToken, Task<string>> complete,
        HermesRouteEventJournal journal)
    {
        return new HermesModelRouter(complete, CreateJournalSink(journal));
    }

    public static HermesModelRouter WithUsage(
        Func<string, AgentModelSettings, CancellationToken, Task<HermesProviderResult>> complete,
        Action<HermesRouteEvent> eventSink,
        Action<HermesUsageEvent> usageSink) =>
        new(complete, eventSink, usageSink);

    public async Task<HermesRoutedResponse> CompleteAsync(
        string prompt,
        AgentProfile profile,
        string? projectId = null,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(prompt);
        var settings = AgentProfiles.Resolve(profile, projectId);
        var models = new[] { settings.Model }.Concat(settings.FallbackModels).ToArray();

        for (var index = 0; index < models.Length; index++)
        {
            var model = models[index];
            HermesProviderResult result;
            try
            {
                result = await _complete(prompt, settings with { Model = model }, cancellationToken);
            }
            catch (HermesProviderException error)
            {
                if (error.AllowsFallback && index + 1 < models.Length)
                {
                    _eventSink(new HermesRouteEvent(
                        profile.Id, model, HermesRouteEventKind.FallbackSelected, error.FailureKind, models[index + 1], projectId));
                    continue;
                }

                _eventSink(new HermesRouteEvent(
                    profile.Id, model, HermesRouteEventKind.Failed, error.FailureKind, null, projectId));
                throw;
            }
            catch (Exception)
            {
                _eventSink(new HermesRouteEvent(
                    profile.Id, model, HermesRouteEventKind.Failed, HermesFailureKind.Unknown, null, projectId));
                throw;
            }

            _eventSink(new HermesRouteEvent(
                profile.Id, model, HermesRouteEventKind.Completed, null, null, projectId));
            if (result.Usage is { } usage)
                _usageSink?.Invoke(new HermesUsageEvent(profile.Id, model, usage, projectId));
            return new HermesRoutedResponse(result.Text, model, index > 0, result.Usage);
        }

        throw new InvalidOperationException("Aucun modèle Hermes n’a été tenté.");
    }

    private static Action<HermesRouteEvent> CreateJournalSink(HermesRouteEventJournal journal)
    {
        ArgumentNullException.ThrowIfNull(journal);
        return journal.Record;
    }
}
