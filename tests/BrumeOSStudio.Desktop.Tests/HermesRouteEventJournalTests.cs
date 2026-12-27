using System.Text.Json;
using System.Text.Json.Serialization;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class HermesRouteEventJournalTests
{
    public static async Task JournalsRoutedEventsWithoutPromptOrProjectIds()
    {
        var root = Path.Combine(
            Environment.GetEnvironmentVariable("TMPDIR") ?? Path.GetTempPath(),
            "brume-hermes-route-journal-tests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        try
        {
            var journal = new HermesRouteEventJournal(root);
            var profile = AgentProfiles.Defaults()[0];
            profile.Model = "global-model";
            profile.ProjectOverrides["project-42-private"] = new AgentProfileOverride
            {
                Model = "project-a-model",
                FallbackModels = ["project-a-backup"]
            };
            profile.ProjectOverrides["project-99-private"] = new AgentProfileOverride
            {
                Model = "project-b-model",
                FallbackModels = []
            };
            var failProjectAPrimaryOnce = true;
            var router = HermesModelRouter.WithJournal((prompt, settings, _) =>
            {
                if (settings.Model == "project-a-model" && failProjectAPrimaryOnce)
                {
                    failProjectAPrimaryOnce = false;
                    return Task.FromException<string>(new HermesProviderException(HermesFailureKind.RateLimited));
                }
                if (prompt == "synthetic terminal failure")
                    return Task.FromException<string>(new HermesProviderException(HermesFailureKind.QuotaExceeded));
                return Task.FromResult(settings.Model + "|" + prompt);
            }, journal);

            _ = await router.CompleteAsync("private prompt marker A", profile, "project-42-private");
            _ = await router.CompleteAsync("private prompt marker B", profile, "project-99-private");
            _ = await router.CompleteAsync("private prompt marker A again", profile, "project-42-private");
            try
            {
                _ = await router.CompleteAsync("synthetic terminal failure", profile, "project-99-private");
                throw new InvalidOperationException("The synthetic terminal provider failure should escape.");
            }
            catch (HermesProviderException error) when (error.FailureKind == HermesFailureKind.QuotaExceeded)
            {
            }

            var lines = File.ReadAllLines(journal.FilePath);
            if (lines.Length != 5)
                throw new InvalidOperationException("Each observed fallback, completion, or terminal failure must be journaled.");
            var entries = lines.Select(line => JsonSerializer.Deserialize<HermesRouteJournalEntry>(line, new JsonSerializerOptions
            {
                Converters = { new JsonStringEnumConverter() }
            })).ToArray();
            if (entries.Any(entry => entry is null || entry.ProfileId != profile.Id || entry.TimestampUtc.Offset != TimeSpan.Zero) ||
                entries[0]!.Kind != HermesRouteEventKind.FallbackSelected ||
                entries[0]!.AttemptedModel != "project-a-model" || entries[0]!.NextModel != "project-a-backup" ||
                entries[0]!.FailureKind != HermesFailureKind.RateLimited ||
                entries[1]!.Kind != HermesRouteEventKind.Completed || entries[1]!.AttemptedModel != "project-a-backup" ||
                entries[2]!.Kind != HermesRouteEventKind.Completed || entries[2]!.AttemptedModel != "project-b-model" ||
                entries[3]!.Kind != HermesRouteEventKind.Completed || entries[3]!.AttemptedModel != "project-a-model" ||
                entries[4]!.Kind != HermesRouteEventKind.Failed || entries[4]!.AttemptedModel != "project-b-model" ||
                entries[4]!.FailureKind != HermesFailureKind.QuotaExceeded)
                throw new InvalidOperationException("The journal must preserve the exact observed route sequence without cross-project inference.");
            if (string.Join("\n", lines).Contains("private prompt marker", StringComparison.Ordinal) ||
                string.Join("\n", lines).Contains("project-42-private", StringComparison.Ordinal) ||
                string.Join("\n", lines).Contains("project-99-private", StringComparison.Ordinal))
                throw new InvalidOperationException("The routing journal must never store prompt text or project IDs.");
        }
        finally
        {
            if (Directory.Exists(root)) Directory.Delete(root, recursive: true);
        }
    }
}
