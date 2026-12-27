using System.IO;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace BrumeOSStudio.Desktop.Services;

public sealed record HermesRouteChangeRecord(
    DateTimeOffset TimestampUtc,
    string ProfileId,
    string PreviousModel,
    string SelectedModel,
    HermesFailureKind? FailureKind);

public sealed record HermesRouteJournalEntry(
    DateTimeOffset TimestampUtc,
    string ProfileId,
    HermesRouteEventKind Kind,
    string AttemptedModel,
    HermesFailureKind? FailureKind,
    string? NextModel);

public sealed class HermesRouteEventJournal
{
    private static readonly JsonSerializerOptions SerializerOptions = new()
    {
        Converters = { new JsonStringEnumConverter() }
    };

    private readonly string _directory;
    private readonly object _writeLock = new();

    public HermesRouteEventJournal(string directory)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(directory);
        _directory = Path.GetFullPath(directory);
    }

    public string FilePath => Path.Combine(_directory, "hermes-model-route-events.jsonl");

    public void Record(HermesRouteEvent routeEvent)
    {
        ArgumentNullException.ThrowIfNull(routeEvent);
        if (!IsValidIdentifier(routeEvent.ProfileId, allowEmpty: false) ||
            !IsValidModel(routeEvent.AttemptedModel, allowEmpty: true) ||
            routeEvent.FailureKind is { } failureKind && !Enum.IsDefined(failureKind))
            throw new ArgumentException("L’événement de bascule Hermes est invalide.", nameof(routeEvent));

        if (routeEvent.Kind == HermesRouteEventKind.FallbackSelected)
        {
            if (!IsValidModel(routeEvent.NextModel, allowEmpty: false) ||
                routeEvent.FailureKind is not (HermesFailureKind.QuotaExceeded or HermesFailureKind.RateLimited or
                    HermesFailureKind.TemporarilyUnavailable or HermesFailureKind.TimedOut))
                throw new ArgumentException("L’événement de bascule Hermes est invalide.", nameof(routeEvent));
        }
        else if (routeEvent.Kind is HermesRouteEventKind.Completed or HermesRouteEventKind.Failed)
        {
            if (routeEvent.NextModel is not null ||
                routeEvent.Kind == HermesRouteEventKind.Completed && routeEvent.FailureKind is not null)
                throw new ArgumentException("L’événement de routage Hermes est invalide.", nameof(routeEvent));
        }
        else
        {
            throw new ArgumentException("Le type d’événement de routage Hermes est inconnu.", nameof(routeEvent));
        }

        lock (_writeLock)
        {
            AppendEvent(routeEvent);
        }
    }

    private void AppendEvent(HermesRouteEvent routeEvent)
    {
        var entry = new HermesRouteJournalEntry(
            DateTimeOffset.UtcNow,
            routeEvent.ProfileId,
            routeEvent.Kind,
            routeEvent.AttemptedModel,
            routeEvent.FailureKind,
            routeEvent.NextModel);
        var line = JsonSerializer.Serialize(entry, SerializerOptions) + Environment.NewLine;
        Directory.CreateDirectory(_directory);
        File.AppendAllText(FilePath, line, new UTF8Encoding(false));
    }

    private static bool IsValidIdentifier(string? value, bool allowEmpty) =>
        value is not null && value.Length <= 200 && value == value.Trim() && !value.Any(char.IsControl) &&
        (allowEmpty || !string.IsNullOrWhiteSpace(value));

    private static bool IsValidModel(string? value, bool allowEmpty) =>
        value is not null && value.Length <= 200 && value == value.Trim() && !value.Any(char.IsControl) &&
        (allowEmpty || !string.IsNullOrWhiteSpace(value));
}
