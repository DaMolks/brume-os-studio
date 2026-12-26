using BrumeOSStudio.Desktop.Models;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class AtelierProposalRevisionTests
{
    public static void CapturesThePreviousAnswerForExplicitRevision()
    {
        var draft = new FramingDraftDto
        {
            Answers = [new AnswerDto { Text = "Choix actuel", Kind = "decision" }]
        };
        var turn = AtelierCoordinator.ParseResponse(
            "{\"reply\":\"Je propose de réviser ce choix.\",\"proposal\":{\"step\":1,\"text\":\"Nouveau choix\",\"kind\":\"proposal\"}}",
            draft);

        Check(turn.Proposal is { PreviousText: "Choix actuel", PreviousKind: "decision" },
            "A proposal must retain the exact answer and status it was based on so the user can review the change.");
    }

    public static void RejectsStaleUnversionedAndSynthesisProposals()
    {
        var proposal = new FramingProposal(
            1, "Nouveau choix", PreviousText: "Choix actuel", PreviousKind: "decision");
        var sameDraft = new FramingDraftDto
        {
            Answers = [new AnswerDto { Text = "Choix actuel", Kind = "decision" }]
        };
        var changedDraft = new FramingDraftDto
        {
            Answers = [new AnswerDto { Text = "Modification manuelle", Kind = "decision" }]
        };
        var changedKindDraft = new FramingDraftDto
        {
            Answers = [new AnswerDto { Text = "Choix actuel", Kind = "proposal" }]
        };

        Check(FramingProposalRevision.MatchesCurrentAnswer(sameDraft, proposal),
            "A proposal may be applied only while its source answer is unchanged.");
        Check(!FramingProposalRevision.MatchesCurrentAnswer(changedDraft, proposal),
            "A stale proposal must not overwrite an answer edited after generation.");
        Check(!FramingProposalRevision.MatchesCurrentAnswer(changedKindDraft, proposal),
            "A changed decision/proposal status must make the old proposal stale even when its text is unchanged.");
        Check(!FramingProposalRevision.MatchesCurrentAnswer(sameDraft,
                new FramingProposal(1, "Ancienne proposition")),
            "A persisted proposal without a source snapshot must be regenerated before application.");
        Check(!FramingProposalRevision.IsEditableStep(8),
            "Synthesis/validation is not an editable proposal target.");
        Check(FramingProposalRevision.IsEditableStep(7),
            "The last substantive framing section remains an editable proposal target.");
    }

    public static void PersistsRevisionSnapshotAcrossConversationReload()
    {
        var scratch = Environment.GetEnvironmentVariable("TMPDIR") ??
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "hermes", "cache", "scratch");
        var directory = Path.Combine(scratch, "brume-atelier-revision-tests", Guid.NewGuid().ToString("N"));
        try
        {
            var proposal = new FramingProposal(
                1, "Nouvelle formulation", PreviousText: "Choix actuel", PreviousKind: "decision");
            var store = new AtelierConversationStore(directory);
            store.Save("project-revision", [new AtelierMessage(
                "assistant", "Révision proposée", DateTimeOffset.UtcNow, proposal)]);

            var restored = new AtelierConversationStore(directory).Load("project-revision");

            Check(restored.Single().Proposal is { PreviousText: "Choix actuel", PreviousKind: "decision" },
                "The answer and status snapshot must survive a restart so stale proposals can still be detected.");
        }
        finally
        {
            if (Directory.Exists(directory)) Directory.Delete(directory, recursive: true);
        }
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
