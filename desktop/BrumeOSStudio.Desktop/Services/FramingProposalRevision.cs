using BrumeOSStudio.Desktop.Models;

namespace BrumeOSStudio.Desktop.Services;

public static class FramingProposalRevision
{
    public static bool IsEditableStep(int step) => step is >= 1 and <= 7;

    public static string CurrentText(FramingDraftDto draft, int step)
    {
        ArgumentNullException.ThrowIfNull(draft);
        if (!IsEditableStep(step))
            throw new ArgumentOutOfRangeException(nameof(step), "Seules les sept sections de cadrage peuvent recevoir une proposition.");

        return draft.Answers.ElementAtOrDefault(step - 1)?.Text ?? "";
    }

    public static string CurrentKind(FramingDraftDto draft, int step)
    {
        ArgumentNullException.ThrowIfNull(draft);
        if (!IsEditableStep(step))
            throw new ArgumentOutOfRangeException(nameof(step), "Seules les sept sections de cadrage peuvent recevoir une proposition.");

        return draft.Answers.ElementAtOrDefault(step - 1)?.Kind ?? "";
    }

    public static string KindLabel(string? kind) => (kind ?? "").Trim().ToLowerInvariant() switch
    {
        "decision" => "Décision déclarée",
        "proposal" => "Proposition non validée",
        "hypothesis" => "Hypothèse à vérifier",
        "question" => "Question ouverte",
        "" => "Type d’information non renseigné",
        _ => $"Type d’information non reconnu ({kind})"
    };

    public static bool MatchesCurrentAnswer(FramingDraftDto draft, FramingProposal proposal)
    {
        ArgumentNullException.ThrowIfNull(draft);
        ArgumentNullException.ThrowIfNull(proposal);
        return IsEditableStep(proposal.Step) &&
               proposal.PreviousText is not null &&
               proposal.PreviousKind is not null &&
               string.Equals(CurrentText(draft, proposal.Step), proposal.PreviousText, StringComparison.Ordinal) &&
               string.Equals(CurrentKind(draft, proposal.Step), proposal.PreviousKind, StringComparison.Ordinal);
    }
}
