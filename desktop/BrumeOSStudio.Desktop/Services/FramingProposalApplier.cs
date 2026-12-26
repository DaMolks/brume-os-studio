using BrumeOSStudio.Desktop.Models;

namespace BrumeOSStudio.Desktop.Services;

public static class FramingProposalApplier
{
    public static FramingDraftDto Apply(FramingDraftDto draft, FramingProposal proposal)
    {
        ArgumentNullException.ThrowIfNull(draft);
        ArgumentNullException.ThrowIfNull(proposal);
        if (draft.ValidatedAt is not null)
            throw new InvalidOperationException("Un cadrage validé ne peut plus recevoir de proposition.");
        if (proposal.Step is < 1 or > 8 || string.IsNullOrWhiteSpace(proposal.Text) || proposal.Kind != "proposal")
            throw new ArgumentException("La proposition de cadrage est invalide.", nameof(proposal));

        while (draft.Answers.Count < proposal.Step)
            draft.Answers.Add(new AnswerDto { Kind = "proposal" });

        var answer = draft.Answers[proposal.Step - 1];
        answer.Text = proposal.Text;
        answer.Kind = "proposal";
        return draft;
    }
}
