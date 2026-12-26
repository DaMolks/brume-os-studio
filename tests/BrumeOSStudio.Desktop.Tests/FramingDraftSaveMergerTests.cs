using BrumeOSStudio.Desktop.Models;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class FramingDraftSaveMergerTests
{
    public static void AppliesServerMetadataWithoutReplacingLiveEdits()
    {
        var answers = new List<AnswerDto> { new() { Text = "Saisie affichée", Kind = "decision" } };
        var requirements = new List<RequirementDto> { new() { Title = "Exigence locale", Acceptance = "Critère" } };
        var current = new FramingDraftDto
        {
            Revision = 2,
            Step = 7,
            Answers = answers,
            Requirements = requirements
        };
        var saved = new FramingDraftDto
        {
            Revision = 3,
            Step = 7,
            ValidatedAt = "2026-12-26T14:00:00+00:00",
            Answers = [new() { Text = "Ancienne copie", Kind = "proposal" }],
            Requirements = [new() { Title = "Ancienne copie", Acceptance = "Ancienne copie" }]
        };

        FramingDraftSaveMerger.ApplyMetadataInPlace(current, saved);

        Check(current.Revision == 3 && current.Step == 7 && current.ValidatedAt == saved.ValidatedAt,
            "The latest revision and validation state must be applied.");
        Check(ReferenceEquals(current.Answers, answers) && current.Answers[0].Text == "Saisie affichée",
            "Saving must not replace the live answer collection or discard concurrent edits.");
        Check(ReferenceEquals(current.Requirements, requirements) && current.Requirements[0].Title == "Exigence locale",
            "Saving must not detach requirement controls from the live draft.");
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
