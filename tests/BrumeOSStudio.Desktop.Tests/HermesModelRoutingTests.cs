using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class HermesModelRoutingTests
{
    public static void ProfileSettingsRoundTripAndResolveProjectOverrides()
    {
        var profiles = AgentProfiles.Defaults();
        var profile = profiles[0];
        profile.Model = "main-model";
        profile.ReasoningEffort = "high";
        profile.ContextLimitTokens = 64000;
        profile.TimeoutSeconds = 90;
        profile.FallbackModels = ["backup-a", "backup-b"];
        profile.ProjectOverrides["project-42"] = new AgentProfileOverride
        {
            Model = "project-model",
            ReasoningEffort = "low",
            ContextLimitTokens = 16000,
            TimeoutSeconds = 25,
            FallbackModels = ["project-backup"]
        };

        var loaded = AgentProfiles.Parse(AgentProfiles.Serialize(profiles))[0];
        var global = AgentProfiles.Resolve(loaded, null);
        var project = AgentProfiles.Resolve(loaded, "project-42");
        const string legacy = "[{\"Id\":\"guide\",\"Name\":\"Cadrage\",\"Model\":\"legacy\"}," +
            "{\"Id\":\"lead\",\"Name\":\"Pilotage\",\"Model\":\"\"}," +
            "{\"Id\":\"review\",\"Name\":\"Relecture indépendante\",\"Model\":\"\"}]";
        var migrated = AgentProfiles.Parse(legacy)[0];

        Check(global.Model == "main-model" && global.ReasoningEffort == "high" &&
              global.ContextLimitTokens == 64000 && global.TimeoutSeconds == 90 &&
              global.FallbackModels.SequenceEqual(["backup-a", "backup-b"]),
            "Global model settings must survive serialization.");
        Check(project.Model == "project-model" && project.ReasoningEffort == "low" &&
              project.ContextLimitTokens == 16000 && project.TimeoutSeconds == 25 &&
              project.FallbackModels.SequenceEqual(["project-backup"]),
            "Project settings must override each configured field without changing the global profile.");
        Check(loaded.Model == "main-model" && loaded.FallbackModels.SequenceEqual(["backup-a", "backup-b"]),
            "Resolving a project must not mutate the global profile.");
        Check(migrated.TimeoutSeconds == 180 && migrated.FallbackModels.Count == 0 &&
              migrated.ProjectOverrides.Count == 0,
            "Legacy profile JSON must load with safe defaults.");
    }

    public static void RejectsProjectPrimaryDuplicatedInInheritedFallbacks()
    {
        var validProfile = AgentProfiles.Defaults()[0];
        validProfile.Model = "global-primary";
        validProfile.FallbackModels = ["global-backup"];
        validProfile.ProjectOverrides["project-42"] = new AgentProfileOverride
        {
            Model = "project-primary"
        };
        var validSettings = AgentProfiles.Resolve(validProfile, "project-42");
        Check(validSettings.Model == "project-primary" &&
              validSettings.FallbackModels.SequenceEqual(["global-backup"]),
            "A distinct global fallback must remain inherited by the project override.");

        var profile = AgentProfiles.Defaults()[0];
        profile.Model = "global-primary";
        profile.FallbackModels = ["project-primary"];
        profile.ProjectOverrides["project-42"] = new AgentProfileOverride
        {
            Model = "project-primary"
        };

        var rejected = false;
        try
        {
            _ = AgentProfiles.Resolve(profile, "project-42");
        }
        catch (ArgumentException)
        {
            rejected = true;
        }

        Check(rejected,
            "An inherited fallback matching the project-specific primary must be rejected before routing.");
    }

    public static void CommandFactoryAddsReasoningWithoutBreakingLegacySignature()
    {
        var startInfo = HermesCommandFactory.CreateStartInfo(
            "hermes.exe", "C:\\BrumeTest", "model-for-test", "high");
        var args = startInfo.ArgumentList.ToArray();
        var reasoningIndex = Array.IndexOf(args, "--reasoning");

        Check(args.Contains("--model") && args[Array.IndexOf(args, "--model") + 1] == "model-for-test",
            "The configured model must remain an argument value.");
        Check(reasoningIndex >= 0 && args[reasoningIndex + 1] == "high",
            "The per-request reasoning effort must be passed to Hermes.");
        Check(!args.Contains("--yolo") && !args.Contains("--worktree") && !args.Contains("--resume"),
            "Model settings must not grant execution, create a worktree, or resume a worker session.");
        _ = HermesCommandFactory.CreateStartInfo("hermes.exe", "C:\\BrumeTest", "legacy-model");
    }

    public static async Task RoutesQuotaFailureToFallbackWithSamePrompt()
    {
        var directory = CreateIsolatedDirectory();
        try
        {
            var provider = new HermesTextProvider(TestExecutable, directory, null);
            var events = new List<HermesRouteEvent>();
            var router = new HermesModelRouter(provider.CompleteAsync, events.Add);
            var profile = AgentProfiles.Defaults()[0];
            profile.Model = "quota-primary";
            profile.ReasoningEffort = "high";
            profile.FallbackModels = ["working-fallback"];

            var response = await router.CompleteAsync("contexte conservé", profile);

            Check(response.Text == "working-fallback|contexte conservé|reasoning=high" &&
                  response.SelectedModel == "working-fallback" && response.UsedFallback,
                $"Fallback response mismatch: text=[{response.Text}], model=[{response.SelectedModel}], fallback={response.UsedFallback}.");
            Check(events.Any(item => item.Kind == HermesRouteEventKind.FallbackSelected &&
                                     item.FailureKind == HermesFailureKind.QuotaExceeded &&
                                     item.NextModel == "working-fallback"),
                "The sanitized quota-driven model switch must be observable by the pilot.");
        }
        finally
        {
            DeleteIsolatedDirectory(directory);
        }
    }

    public static async Task ReturnsToPrimaryOnTheNextRequest()
    {
        var models = new List<string>();
        var routeEvents = new List<HermesRouteEvent>();
        var failPrimaryOnce = true;
        var profile = AgentProfiles.Defaults()[0];
        profile.Model = "primary";
        profile.FallbackModels = ["backup"];
        var router = new HermesModelRouter((prompt, settings, _) =>
        {
            models.Add(settings.Model);
            if (settings.Model == "primary" && failPrimaryOnce)
            {
                failPrimaryOnce = false;
                throw new HermesProviderException(HermesFailureKind.RateLimited);
            }
            return Task.FromResult(settings.Model + "|" + prompt);
        }, routeEvents.Add);

        var first = await router.CompleteAsync("same task", profile);
        var second = await router.CompleteAsync("next task", profile);

        Check(first.SelectedModel == "backup" && second.SelectedModel == "primary",
            "A fallback must not become sticky; the next request must try the primary again.");
        Check(models.SequenceEqual(["primary", "backup", "primary"]),
            "Routing order must begin with the primary on every request.");
        Check(routeEvents.Any(item => item.Kind == HermesRouteEventKind.FallbackSelected),
            "A fallback selection must be sent to the required route-event sink.");
    }

    public static async Task RouterUsesProjectOverrideForPrimaryAndFallbacks()
    {
        var observed = new List<AgentModelSettings>();
        var profile = AgentProfiles.Defaults()[0];
        profile.Model = "global-primary";
        profile.FallbackModels = ["global-backup"];
        profile.ProjectOverrides["project-42"] = new AgentProfileOverride
        {
            Model = "project-primary",
            ReasoningEffort = "low",
            ContextLimitTokens = 12000,
            TimeoutSeconds = 12,
            FallbackModels = ["project-backup"]
        };
        var router = new HermesModelRouter((prompt, settings, _) =>
        {
            observed.Add(settings);
            return settings.Model == "project-primary"
                ? Task.FromException<string>(new HermesProviderException(HermesFailureKind.RateLimited))
                : Task.FromResult(settings.Model + "|" + prompt);
        }, _ => { });

        var response = await router.CompleteAsync("projet", profile, "project-42");

        Check(response.SelectedModel == "project-backup" && response.Text == "project-backup|projet",
            "The project-specific fallback chain must be used for that project's request.");
        Check(observed.Count == 2 && observed.All(settings => settings.ReasoningEffort == "low" &&
              settings.ContextLimitTokens == 12000 && settings.TimeoutSeconds == 12 &&
              settings.FallbackModels.SequenceEqual(["project-backup"])),
            "The request must receive the resolved project-specific reasoning, context, timeout, and fallback settings.");
    }

    public static async Task DoesNotFallbackForUnclassifiedFailures()
    {
        var calls = 0;
        var routeEvents = new List<HermesRouteEvent>();
        var profile = AgentProfiles.Defaults()[0];
        profile.Model = "primary";
        profile.FallbackModels = ["backup"];
        var router = new HermesModelRouter((_, _, _) =>
        {
            calls++;
            throw new InvalidOperationException("synthetic non-provider failure");
        }, routeEvents.Add);

        try
        {
            await router.CompleteAsync("prompt", profile);
            throw new Exception("Expected the non-provider failure to escape.");
        }
        catch (InvalidOperationException error) when (error.Message == "synthetic non-provider failure")
        {
        }

        Check(calls == 1, "Unknown failures must not trigger an automatic model switch.");
        Check(routeEvents.Count == 1 && routeEvents[0].Kind == HermesRouteEventKind.Failed &&
              routeEvents[0].AttemptedModel == "primary" &&
              routeEvents[0].FailureKind == HermesFailureKind.Unknown &&
              routeEvents[0].NextModel is null,
            "An unclassified terminal failure must be journaled as Unknown without selecting a fallback.");
    }

    public static async Task AppliesProfileTimeoutAndPreservesUserCancellation()
    {
        var directory = CreateIsolatedDirectory();
        try
        {
            var provider = new HermesTextProvider(TestExecutable, directory, null);
            var settings = new AgentModelSettings("slow-model", "", null, 1, []);
            var timedOut = false;
            try
            {
                await provider.CompleteAsync("timeout test", settings);
            }
            catch (HermesProviderException error) when (error.FailureKind == HermesFailureKind.TimedOut)
            {
                timedOut = true;
            }
            Check(timedOut, "The per-profile deadline must stop a slow Hermes request with a typed timeout.");

            using var callerCancellation = new CancellationTokenSource(TimeSpan.FromMilliseconds(250));
            var cancelled = false;
            try
            {
                await provider.CompleteAsync(
                    "cancel test", new AgentModelSettings("slow-model", "", null, 20, []), callerCancellation.Token);
            }
            catch (OperationCanceledException) when (callerCancellation.IsCancellationRequested)
            {
                cancelled = true;
            }
            Check(cancelled, "Caller cancellation must remain distinct from the profile timeout.");
        }
        finally
        {
            DeleteIsolatedDirectory(directory);
        }
    }

    public static void ClassifiesQuotaAndRateErrorsWithoutEchoingProviderText()
    {
        var quota = ReadFailure(
            "{\"type\":\"result\",\"exit_code\":1,\"error\":{\"type\":\"insufficient_quota\",\"message\":\"synthetic-private-marker\"}}", 1);
        var rate = ReadFailure(
            "{\"type\":\"result\",\"exit_code\":1,\"error\":{\"type\":\"rate_limit_error\"}}", 1);
        var unavailable = ReadFailure(
            "{\"type\":\"result\",\"exit_code\":1,\"error\":{\"type\":\"server_error\",\"status\":503}}", 1);

        Check(quota.FailureKind == HermesFailureKind.QuotaExceeded &&
              rate.FailureKind == HermesFailureKind.RateLimited &&
              unavailable.FailureKind == HermesFailureKind.TemporarilyUnavailable,
            "Typed quota and rate-limit errors must be distinguished.");
        Check(!quota.Message.Contains("synthetic-private-marker", StringComparison.Ordinal),
            "Provider details must not be copied into an exception or routing log message.");
    }

    public static void IsolatedProfileStoreUsesOnlyItsTemporaryDirectory()
    {
        var directory = CreateIsolatedDirectory();
        try
        {
            var store = new HermesProfileSettingsStore(directory);
            var profiles = AgentProfiles.Defaults();
            profiles[0].Model = "isolated-model";
            store.Save(profiles);
            var loaded = store.Load();

            Check(loaded[0].Model == "isolated-model" && loaded[1].Model == "",
                "Isolated settings must round-trip without registry or Hermes-profile access.");
            Check(Directory.GetFiles(directory).Length == 1,
                "The isolated settings store must write only inside its caller-provided temporary directory.");
        }
        finally
        {
            DeleteIsolatedDirectory(directory);
        }
    }

    private static HermesProviderException ReadFailure(string output, int exitCode)
    {
        try
        {
            _ = HermesStreamJson.ReadResult(output, "", exitCode);
        }
        catch (HermesProviderException error)
        {
            return error;
        }
        throw new Exception("Expected a typed Hermes provider failure.");
    }

    private static string TestExecutable =>
        Path.ChangeExtension(typeof(HermesModelRoutingTests).Assembly.Location, ".exe");

    private static string CreateIsolatedDirectory()
    {
        var scratch = Environment.GetEnvironmentVariable("TMPDIR") ?? Path.GetTempPath();
        var directory = Path.Combine(scratch, "brume-hermes-service-tests", Guid.NewGuid().ToString("N"));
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
