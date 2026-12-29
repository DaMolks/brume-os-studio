namespace BrumeOSStudio.Desktop.Tests;

internal static class Program
{
    private static int Main(string[] args)
    {
        if (args.Length > 0 && args[0] == "chat") return RunFakeHermes(args);

        var tests = new (string Name, Action Run)[]
        {
            ("Profils indépendants", () => {
                var roles = BrumeOSStudio.Desktop.Services.AgentProfiles.Defaults();
                roles[0].Model = "modele-a";
                roles.Add(new("sp-2", "Tests", "modele-b"));
                var saved = BrumeOSStudio.Desktop.Services.AgentProfiles.Serialize(roles);
                var loaded = BrumeOSStudio.Desktop.Services.AgentProfiles.Parse(saved);
                if (loaded[0].Model != "modele-a" || loaded[1].Model != "" || loaded[^1].Model != "modele-b")
                    throw new Exception("Affectations confondues");
            }),
            (nameof(HermesCommandFactoryTests.BuildsToollessNonInteractiveInvocation),
                HermesCommandFactoryTests.BuildsToollessNonInteractiveInvocation),
            (nameof(AtelierConversationStoreTests.PersistsConversationsSeparatelyPerProject),
                AtelierConversationStoreTests.PersistsConversationsSeparatelyPerProject),
            (nameof(AtelierConversationStoreTests.PersistsComposerDraftsSeparatelyPerProject),
                AtelierConversationStoreTests.PersistsComposerDraftsSeparatelyPerProject),
            (nameof(FramingSaveShortcutTests.MatchesOnlyCtrlS), FramingSaveShortcutTests.MatchesOnlyCtrlS),
            (nameof(FramingDraftSaveMergerTests.AppliesServerMetadataWithoutReplacingLiveEdits),
                FramingDraftSaveMergerTests.AppliesServerMetadataWithoutReplacingLiveEdits),
            (nameof(AtelierCoordinatorTests.ParsesProposalWithoutTreatingItAsApproval),
                AtelierCoordinatorTests.ParsesProposalWithoutTreatingItAsApproval),
            (nameof(FramingSynthesisBuilderTests.BuildsStructuredBriefWithoutPromotingProposals),
                FramingSynthesisBuilderTests.BuildsStructuredBriefWithoutPromotingProposals),
            (nameof(FramingSynthesisBuilderTests.PreservesValidatedStateInTheGeneratedBrief),
                FramingSynthesisBuilderTests.PreservesValidatedStateInTheGeneratedBrief),
            (nameof(FramingSynthesisBuilderTests.BuildsPromptWithCoverageAndExplicitDialogueRules),
                FramingSynthesisBuilderTests.BuildsPromptWithCoverageAndExplicitDialogueRules),
            (nameof(FramingSynthesisBuilderTests.RejectsProposalForSynthesisStep),
                FramingSynthesisBuilderTests.RejectsProposalForSynthesisStep),
            (nameof(AtelierProposalRevisionTests.CapturesThePreviousAnswerForExplicitRevision),
                AtelierProposalRevisionTests.CapturesThePreviousAnswerForExplicitRevision),
            (nameof(AtelierProposalRevisionTests.RejectsStaleUnversionedAndSynthesisProposals),
                AtelierProposalRevisionTests.RejectsStaleUnversionedAndSynthesisProposals),
            (nameof(AtelierProposalRevisionTests.PersistsRevisionSnapshotAcrossConversationReload),
                AtelierProposalRevisionTests.PersistsRevisionSnapshotAcrossConversationReload),
            (nameof(FramingProposalApplierTests.AppliesProposalOnlyToItsDraftStep),
                FramingProposalApplierTests.AppliesProposalOnlyToItsDraftStep),
            (nameof(FramingProposalApplierTests.RejectsValidatedDraftWithoutChangingIt),
                FramingProposalApplierTests.RejectsValidatedDraftWithoutChangingIt),
            (nameof(HermesStreamJsonTests.ReadsOnlyTextResultsAndRejectsToolEvents),
                HermesStreamJsonTests.ReadsOnlyTextResultsAndRejectsToolEvents),
            (nameof(HermesCliLocatorTests.DetectsCliWithoutStartingIt),
                HermesCliLocatorTests.DetectsCliWithoutStartingIt),
            (nameof(ProjectCatalogQueryTests.SearchMatchesNameAndMissionWithoutCaseSensitivity),
                ProjectCatalogQueryTests.SearchMatchesNameAndMissionWithoutCaseSensitivity),
            (nameof(ProjectCatalogQueryTests.FiltersProjectsByFramingState),
                ProjectCatalogQueryTests.FiltersProjectsByFramingState),
            (nameof(ProjectCatalogQueryTests.SortsByCreationTimeOrNameWithoutMutatingSource),
                ProjectCatalogQueryTests.SortsByCreationTimeOrNameWithoutMutatingSource),
            (nameof(HermesReasoningSettingsTests.ExposesSupportedReasoningOptions),
                HermesReasoningSettingsTests.ExposesSupportedReasoningOptions),
            (nameof(HermesRouteEventJournalTests.JournalsRoutedEventsWithoutPromptOrProjectIds),
                () => HermesRouteEventJournalTests.JournalsRoutedEventsWithoutPromptOrProjectIds().GetAwaiter().GetResult()),
            (nameof(HermesModelRoutingTests.ProfileSettingsRoundTripAndResolveProjectOverrides),
                HermesModelRoutingTests.ProfileSettingsRoundTripAndResolveProjectOverrides),
            (nameof(HermesModelRoutingTests.RejectsProjectPrimaryDuplicatedInInheritedFallbacks),
                HermesModelRoutingTests.RejectsProjectPrimaryDuplicatedInInheritedFallbacks),
            (nameof(HermesModelRoutingTests.CommandFactoryAddsReasoningWithoutBreakingLegacySignature),
                HermesModelRoutingTests.CommandFactoryAddsReasoningWithoutBreakingLegacySignature),
            (nameof(HermesModelRoutingTests.RoutesQuotaFailureToFallbackWithSamePrompt),
                () => HermesModelRoutingTests.RoutesQuotaFailureToFallbackWithSamePrompt().GetAwaiter().GetResult()),
            (nameof(HermesModelRoutingTests.ReturnsToPrimaryOnTheNextRequest),
                () => HermesModelRoutingTests.ReturnsToPrimaryOnTheNextRequest().GetAwaiter().GetResult()),
            (nameof(HermesModelRoutingTests.RouterUsesProjectOverrideForPrimaryAndFallbacks),
                () => HermesModelRoutingTests.RouterUsesProjectOverrideForPrimaryAndFallbacks().GetAwaiter().GetResult()),
            (nameof(HermesModelRoutingTests.DoesNotFallbackForUnclassifiedFailures),
                () => HermesModelRoutingTests.DoesNotFallbackForUnclassifiedFailures().GetAwaiter().GetResult()),
            (nameof(HermesModelRoutingTests.AppliesProfileTimeoutAndPreservesUserCancellation),
                () => HermesModelRoutingTests.AppliesProfileTimeoutAndPreservesUserCancellation().GetAwaiter().GetResult()),
            (nameof(HermesModelRoutingTests.ClassifiesQuotaAndRateErrorsWithoutEchoingProviderText),
                HermesModelRoutingTests.ClassifiesQuotaAndRateErrorsWithoutEchoingProviderText),
            (nameof(HermesModelRoutingTests.IsolatedProfileStoreUsesOnlyItsTemporaryDirectory),
                HermesModelRoutingTests.IsolatedProfileStoreUsesOnlyItsTemporaryDirectory),
            (nameof(HermesUsageTrackingTests.ParsesReportedTokenUsageWithoutInventingMissingCounts),
                HermesUsageTrackingTests.ParsesReportedTokenUsageWithoutInventingMissingCounts),
            (nameof(HermesUsageTrackingTests.RoutesUsageToProjectScopedJournalWithoutPromptsOrProjectIds),
                () => HermesUsageTrackingTests.RoutesUsageToProjectScopedJournalWithoutPromptsOrProjectIds().GetAwaiter().GetResult()),
            (nameof(DependencyPrerequisiteTests.AcceptsCurrentPythonVersionWithoutChangingInterpreter),
                () => DependencyPrerequisiteTests.AcceptsCurrentPythonVersionWithoutChangingInterpreter().GetAwaiter().GetResult()),
            (nameof(DependencyPrerequisiteTests.ReportsIncompatibleDotNetBeforePythonProbe),
                () => DependencyPrerequisiteTests.ReportsIncompatibleDotNetBeforePythonProbe().GetAwaiter().GetResult()),
            (nameof(DependencyPrerequisiteTests.PythonFailureCanRetryWithoutLeakingProbeOutputOrChangingData),
                () => DependencyPrerequisiteTests.PythonFailureCanRetryWithoutLeakingProbeOutputOrChangingData().GetAwaiter().GetResult()),
            (nameof(RuntimePrerequisiteTests.SelectsCompatiblePythonViaGenericLauncherWhenPinnedVersionIsAbsent),
                () => RuntimePrerequisiteTests.SelectsCompatiblePythonViaGenericLauncherWhenPinnedVersionIsAbsent().GetAwaiter().GetResult()),
            (nameof(InternalProcessLifecycleTests.BackendCancellationReapsChildAndRetryPreservesData),
                () => InternalProcessLifecycleTests.BackendCancellationReapsChildAndRetryPreservesData().GetAwaiter().GetResult()),
            (nameof(InternalProcessLifecycleTests.HermesTimeoutIsRecoverableWithoutExposingPromptOrLosingData),
                () => InternalProcessLifecycleTests.HermesTimeoutIsRecoverableWithoutExposingPromptOrLosingData().GetAwaiter().GetResult())
        };
        var failed = 0;
        foreach (var test in tests)
        {
            try
            {
                test.Run();
                Console.WriteLine($"PASS {test.Name}");
            }
            catch (Exception error)
            {
                failed++;
                Console.Error.WriteLine($"FAIL {test.Name}: {error.Message}");
            }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} tests passed");
        return failed == 0 ? 0 : 1;
    }

    private static int RunFakeHermes(string[] args)
    {
        Console.InputEncoding = new System.Text.UTF8Encoding(false);
        Console.OutputEncoding = new System.Text.UTF8Encoding(false);
        var modelIndex = Array.IndexOf(args, "--model");
        var model = modelIndex >= 0 && modelIndex + 1 < args.Length ? args[modelIndex + 1] : "default-model";
        var reasoningIndex = Array.IndexOf(args, "--reasoning");
        var reasoning = reasoningIndex >= 0 && reasoningIndex + 1 < args.Length
            ? "|reasoning=" + args[reasoningIndex + 1]
            : "";
        var prompt = Console.In.ReadToEnd();
        if (model == "slow-model")
        {
            Thread.Sleep(TimeSpan.FromSeconds(8));
            Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new
            {
                type = "result", exit_code = 0, text = model + "|" + prompt + reasoning,
                tokens = new { input = prompt.Length, output = 7, total = prompt.Length + 7, cache_read = 0, cache_write = 0 }
            }));
            return 0;
        }
        if (model == "quota-primary")
        {
            Console.WriteLine("{\"type\":\"result\",\"exit_code\":1," +
                "\"error\":{\"type\":\"insufficient_quota\",\"message\":\"synthetic test error\"}}");
            return 1;
        }
        Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new
        {
            type = "result", exit_code = 0, text = model + "|" + prompt + reasoning,
            tokens = new { input = prompt.Length, output = 7, total = prompt.Length + 7, cache_read = 0, cache_write = 0 }
        }));
        return 0;
    }
}