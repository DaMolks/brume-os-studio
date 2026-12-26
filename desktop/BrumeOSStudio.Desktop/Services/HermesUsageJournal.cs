using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace BrumeOSStudio.Desktop.Services;

public sealed record HermesUsageSummary(
    int RecordCount,
    long? InputTokens,
    long? OutputTokens,
    long? TotalTokens,
    long? CacheReadTokens,
    long? CacheWriteTokens);

internal sealed record HermesUsageJournalEntry(
    DateTimeOffset TimestampUtc,
    string? ProjectScope,
    string ProfileId,
    string Model,
    HermesTokenUsage Usage);

public sealed class HermesUsageJournal
{
    private static readonly JsonSerializerOptions SerializerOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    private readonly string _directory;
    private readonly object _writeLock = new();

    public HermesUsageJournal(string directory)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(directory);
        _directory = Path.GetFullPath(directory);
    }

    public string FilePath => Path.Combine(_directory, "hermes-token-usage.jsonl");

    public void Record(HermesUsageEvent usageEvent)
    {
        ArgumentNullException.ThrowIfNull(usageEvent);
        if (!IsValidIdentifier(usageEvent.ProfileId, allowEmpty: false) ||
            !IsValidModel(usageEvent.Model) || usageEvent.Usage is null ||
            !IsValidUsage(usageEvent.Usage))
            throw new ArgumentException("L’événement de consommation Hermes est invalide.", nameof(usageEvent));

        var entry = new HermesUsageJournalEntry(
            DateTimeOffset.UtcNow,
            CreateProjectScope(usageEvent.ProjectId),
            usageEvent.ProfileId,
            usageEvent.Model,
            usageEvent.Usage);
        var line = JsonSerializer.Serialize(entry, SerializerOptions) + Environment.NewLine;
        lock (_writeLock)
        {
            Directory.CreateDirectory(_directory);
            File.AppendAllText(FilePath, line, new UTF8Encoding(false));
        }
    }

    public HermesUsageSummary Summarize(string? projectId, string profileId)
    {
        if (!IsValidIdentifier(profileId, allowEmpty: false))
            throw new ArgumentException("Le profil Hermes est invalide.", nameof(profileId));

        var projectScope = CreateProjectScope(projectId);
        if (!File.Exists(FilePath)) return EmptySummary();

        var entries = File.ReadLines(FilePath)
            .Select(line => JsonSerializer.Deserialize<HermesUsageJournalEntry>(line, SerializerOptions)
                ?? throw new InvalidOperationException("Le journal de consommation Hermes est invalide."))
            .Where(entry => entry.ProfileId == profileId && entry.ProjectScope == projectScope)
            .ToArray();

        return new HermesUsageSummary(
            entries.Length,
            Sum(entries, usage => usage.InputTokens),
            Sum(entries, usage => usage.OutputTokens),
            Sum(entries, usage => usage.TotalTokens),
            Sum(entries, usage => usage.CacheReadTokens),
            Sum(entries, usage => usage.CacheWriteTokens));
    }

    private static HermesUsageSummary EmptySummary() => new(0, null, null, null, null, null);

    private static long? Sum(
        IEnumerable<HermesUsageJournalEntry> entries,
        Func<HermesTokenUsage, int?> select)
    {
        var values = entries.Select(entry => select(entry.Usage))
            .Where(value => value.HasValue)
            .Select(value => (long)value!.Value)
            .ToArray();
        return values.Length == 0 ? null : values.Sum();
    }

    private static string? CreateProjectScope(string? projectId)
    {
        if (string.IsNullOrEmpty(projectId)) return null;
        if (!IsValidIdentifier(projectId, allowEmpty: false))
            throw new ArgumentException("L’identifiant du projet Hermes est invalide.", nameof(projectId));
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(projectId));
        return Convert.ToHexString(hash);
    }

    private static bool IsValidIdentifier(string? value, bool allowEmpty) =>
        value is not null && value.Length <= 200 && value == value.Trim() && !value.Any(char.IsControl) &&
        (allowEmpty || !string.IsNullOrWhiteSpace(value));

    private static bool IsValidModel(string? model) =>
        model is not null && model.Length <= 200 && model == model.Trim() &&
        !model.StartsWith('-') && !model.Any(char.IsControl);

    private static bool IsValidUsage(HermesTokenUsage usage) =>
        new[]
        {
            usage.InputTokens,
            usage.OutputTokens,
            usage.TotalTokens,
            usage.CacheReadTokens,
            usage.CacheWriteTokens
        }.All(value => value is null or >= 0) &&
        new[]
        {
            usage.InputTokens,
            usage.OutputTokens,
            usage.TotalTokens,
            usage.CacheReadTokens,
            usage.CacheWriteTokens
        }.Any(value => value.HasValue);
}
