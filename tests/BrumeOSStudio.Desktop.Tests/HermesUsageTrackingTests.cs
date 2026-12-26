using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class HermesUsageTrackingTests
{
    public static void ParsesReportedTokenUsageWithoutInventingMissingCounts()
    {
        const string output = "{\"type\":\"result\",\"exit_code\":0,\"text\":\"réponse\",\"tokens\":{" +
            "\"input\":13,\"output\":5,\"total\":18,\"cache_read\":3,\"cache_write\":1}}";
        var parsed = HermesStreamJson.ReadResponse(output);
        Check(parsed.Text == "réponse" &&
              parsed.Usage == new HermesTokenUsage(13, 5, 18, 3, 1),
            "The structured result must preserve the CLI-reported token counters.");
        Check(HermesStreamJson.ReadResult(output) == "réponse",
            "The existing text-only parser signature must remain compatible.");

        const string legacy = "{\"type\":\"result\",\"exit_code\":0,\"text\":\"legacy\"}";
        Check(HermesStreamJson.ReadResponse(legacy).Usage is null,
            "A Hermes result without usage must stay explicitly unknown.");
        const string emptyCounters = "{\"type\":\"result\",\"exit_code\":0,\"text\":\"unknown\",\"tokens\":{}}";
        Check(HermesStreamJson.ReadResponse(emptyCounters).Usage is null,
            "An empty counters object must not be reported as measured zero usage.");

        const string partial = "{\"type\":\"result\",\"exit_code\":0,\"text\":\"partial\",\"tokens\":{\"input\":9}}";
        var partialUsage = HermesStreamJson.ReadResponse(partial).Usage;
        Check(partialUsage is { InputTokens: 9, OutputTokens: null, TotalTokens: null },
            "Missing counters must not be fabricated as zero.");

        var malformedCounters = HermesStreamJson.ReadResponse(
            "{\"type\":\"result\",\"exit_code\":0,\"text\":\"safe response\",\"tokens\":{\"input\":-1}}");
        Check(malformedCounters.Text == "safe response" && malformedCounters.Usage is null,
            "Invalid optional telemetry must not break a valid text response or be recorded as usage.");
    }

    public static async Task RoutesUsageToProjectScopedJournalWithoutPromptsOrProjectIds()
    {
        var directory = CreateIsolatedDirectory();
        const string projectA = "synthetic-private-project-a";
        const string projectB = "synthetic-private-project-b";
        const string prompt = "synthetic private prompt for accounting";
        try
        {
            var provider = new HermesTextProvider(TestExecutable, directory, null);
            var usageJournal = new HermesUsageJournal(directory);
            var profile = AgentProfiles.Defaults()[0];
            profile.Model = "quota-primary";
            profile.FallbackModels = ["working-fallback"];
            var router = HermesModelRouter.WithUsage(
                provider.CompleteWithUsageAsync, _ => { }, usageJournal.Record);

            var response = await router.CompleteAsync(prompt, profile, projectA);
            usageJournal.Record(new HermesUsageEvent(
                profile.Id, "other-model", new HermesTokenUsage(4, 2, 6, 0, 0), projectB));
            usageJournal.Record(new HermesUsageEvent(
                profile.Id, "", new HermesTokenUsage(3, 1, 4, null, null), null));
            usageJournal.Record(new HermesUsageEvent(
                profile.Id, "", new HermesTokenUsage(2, 1, 3, null, null), ""));

            Check(response.SelectedModel == "working-fallback" && response.UsedFallback &&
                  response.Usage == new HermesTokenUsage(prompt.Length, 7, prompt.Length + 7, 0, 0),
                "The routed result must expose usage from the successful fallback model.");
            var firstProject = usageJournal.Summarize(projectA, profile.Id);
            var secondProject = usageJournal.Summarize(projectB, profile.Id);
            var unscoped = usageJournal.Summarize(null, profile.Id);
            var otherProfile = usageJournal.Summarize(projectA, "review");
            Check(firstProject.RecordCount == 1 && firstProject.InputTokens == prompt.Length &&
                  firstProject.OutputTokens == 7 && firstProject.TotalTokens == prompt.Length + 7,
                "Usage totals must be queryable for the requested project and profile.");
            Check(secondProject.RecordCount == 1 && secondProject.TotalTokens == 6 &&
                  unscoped.RecordCount == 2 && unscoped.TotalTokens == 7 && otherProfile.RecordCount == 0,
                "Usage summaries must not mix projects or agent profiles.");

            var contents = File.ReadAllText(usageJournal.FilePath);
            Check(!contents.Contains(projectA, StringComparison.Ordinal) &&
                  !contents.Contains(projectB, StringComparison.Ordinal) &&
                  !contents.Contains(prompt, StringComparison.Ordinal),
                "The durable usage journal must omit raw project IDs and prompt text.");
        }
        finally
        {
            DeleteIsolatedDirectory(directory);
        }
    }

    private static string TestExecutable =>
        Path.ChangeExtension(typeof(HermesUsageTrackingTests).Assembly.Location, ".exe");

    private static string CreateIsolatedDirectory()
    {
        var scratch = Environment.GetEnvironmentVariable("TMPDIR") ?? Path.GetTempPath();
        var directory = Path.Combine(scratch, "brume-hermes-usage-tests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        return directory;
    }

    private static void DeleteIsolatedDirectory(string directory)
    {
        if (Directory.Exists(directory)) Directory.Delete(directory, recursive: true);
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
