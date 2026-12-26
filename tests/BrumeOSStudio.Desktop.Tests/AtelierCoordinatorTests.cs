using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class AtelierCoordinatorTests
{
    public static void ParsesProposalWithoutTreatingItAsApproval()
    {
        var response = AtelierCoordinator.ParseResponse(
            "{\"reply\":\"Voici une formulation possible.\",\"proposal\":{\"step\":2,\"text\":\"L’utilisateur installe le système depuis une clé USB.\",\"kind\":\"proposal\"}}");
        var invalidStep = AtelierCoordinator.ParseResponse(
            "{\"reply\":\"Réponse simple.\",\"proposal\":{\"step\":9,\"text\":\"Hors parcours.\",\"kind\":\"proposal\"}}");
        var plainText = AtelierCoordinator.ParseResponse("Texte non structuré du fournisseur.");

        Check(response.Reply == "Voici une formulation possible.", "The conversational reply must be preserved.");
        Check(response.Proposal is { Step: 2, Kind: "proposal" } &&
              response.Proposal.Text == "L’utilisateur installe le système depuis une clé USB.",
            "A valid proposal must identify one framing step and remain marked as a proposal.");
        Check(invalidStep.Proposal is null, "An out-of-range framing step must never be applicable.");
        Check(plainText.Reply == "Texte non structuré du fournisseur." && plainText.Proposal is null,
            "Unstructured output may be shown, but it must not become an applicable proposal.");
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
