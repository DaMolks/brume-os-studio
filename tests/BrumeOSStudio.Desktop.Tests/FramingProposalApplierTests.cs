using BrumeOSStudio.Desktop.Models;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class FramingProposalApplierTests
{
    public static void AppliesProposalOnlyToItsDraftStep()
    {
        var draft = new FramingDraftDto
        {
            Step = 6,
            Answers = [new AnswerDto { Text = "Intention existante", Kind = "decision" }]
        };
        var proposal = new FramingProposal(3, "L’utilisateur installe le système depuis une clé USB.");

        var updated = FramingProposalApplier.Apply(draft, proposal);

        Check(updated.Step == 6, "Applying a proposal must preserve the user's current framing step.");
        Check(updated.ValidatedAt is null, "Applying a proposal must never validate framing.");
        Check(updated.Answers[0].Text == "Intention existante" && updated.Answers[0].Kind == "decision",
            "An unrelated framing answer must remain unchanged.");
        Check(updated.Answers.Count == 3 && updated.Answers[2].Text == proposal.Text &&
              updated.Answers[2].Kind == "proposal",
            "The proposal must be copied to its target step as an unapproved proposal.");
    }

    public static void RejectsValidatedDraftWithoutChangingIt()
    {
        var draft = new FramingDraftDto
        {
            Step = 8,
            ValidatedAt = "2026-12-26T12:00:00Z",
            Answers = [new AnswerDto { Text = "Décision conservée", Kind = "decision" }]
        };
        var rejected = false;
        try
        {
            FramingProposalApplier.Apply(draft, new FramingProposal(1, "Nouvelle proposition."));
        }
        catch (InvalidOperationException)
        {
            rejected = true;
        }

        Check(rejected, "A validated framing must refuse proposal application.");
        Check(draft.Answers.Count == 1 && draft.Answers[0].Text == "Décision conservée" &&
              draft.Answers[0].Kind == "decision",
            "A rejected proposal must leave every persisted framing value unchanged.");
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
