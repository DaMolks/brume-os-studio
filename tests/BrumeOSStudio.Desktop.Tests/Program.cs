namespace BrumeOSStudio.Desktop.Tests;

internal static class Program
{
    private static int Main()
    {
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
                ProjectCatalogQueryTests.SortsByCreationTimeOrNameWithoutMutatingSource)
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
}