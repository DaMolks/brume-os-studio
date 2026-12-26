using BrumeOSStudio.Desktop.Models;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class FramingSynthesisBuilderTests
{
    public static void BuildsStructuredBriefWithoutPromotingProposals()
    {
        var project = new ProjectDto
        {
            Name = "Brume essai",
            Mission = "Créer un OS de bureau sobre et réparable.",
            BaseDistribution = "arch",
            CpuTargets = ["x64"]
        };
        var draft = new FramingDraftDto
        {
            Step = 8,
            Answers =
            [
                new() { Text = "Un OS local pour les ateliers.", Kind = "decision" },
                new() { Text = "Les techniciens itinérants.", Kind = "proposal" },
                new() { Text = "", Kind = "question" },
                new() { Text = "", Kind = "question" },
                new() { Text = "Démarrage simple depuis une clé.", Kind = "hypothesis" },
                new() { Text = "Les données locales restent chiffrées.", Kind = "decision" },
                new() { Text = "", Kind = "question" },
                new() { Text = "", Kind = "question" }
            ],
            BootModes = ["uefi"],
            Requirements =
            [
                new()
                {
                    Title = "Démarrage sur clé USB",
                    Priority = "mandatory",
                    Acceptance = "Le système démarre sur la clé dans la VM de recette."
                }
            ]
        };

        var synthesis = FramingSynthesisBuilder.Build(project, draft);
        var brief = FramingSynthesisBuilder.BuildStructuredBrief(project, draft);

        Check(synthesis.Sections.Count == 7, "The synthesis must expose the seven substantive framing sections.");
        Check(synthesis.CoveredSectionCount == 5,
            "Content coverage must count the project mission, explicit answers, and structured technical/acceptance data.");
        Check(synthesis.UnresolvedSteps.SequenceEqual([2, 5]),
            "Proposals and hypotheses must remain visible as unresolved, not accepted decisions.");
        Check(!synthesis.IsValidated, "A generated synthesis must preserve the draft's unvalidated state.");
        Check(brief.Contains("État : Brouillon — non validé", StringComparison.Ordinal),
            "The structured brief must distinguish a draft from validated framing.");
        Check(brief.Contains("## 2. Utilisateurs et usages — Proposition (non validée)", StringComparison.Ordinal),
            "The brief must label a proposal without converting it into a decision.");
        Check(brief.Contains("Créer un OS de bureau sobre et réparable.", StringComparison.Ordinal) &&
              brief.Contains("Cibles CPU : x64", StringComparison.Ordinal) &&
              brief.Contains("Modes de démarrage : UEFI", StringComparison.Ordinal) &&
              brief.Contains("Le système démarre sur la clé dans la VM de recette.", StringComparison.Ordinal),
            "The brief must include the mission and the structured target/acceptance data already present.");
        Check(brief.Contains("présence de contenu, pas de validation", StringComparison.Ordinal),
            "Coverage must be described as information presence, never as an approval gate.");
    }

    public static void PreservesValidatedStateInTheGeneratedBrief()
    {
        var project = new ProjectDto { Name = "Projet validé", Mission = "Mission connue" };
        var draft = new FramingDraftDto { ValidatedAt = "2026-12-26T14:00:00Z" };

        var synthesis = FramingSynthesisBuilder.Build(project, draft);
        var brief = FramingSynthesisBuilder.BuildStructuredBrief(project, draft);

        Check(synthesis.IsValidated, "Validation state must be read from the persisted framing draft.");
        Check(brief.Contains("État : Cadrage validé", StringComparison.Ordinal),
            "The generated brief must not downgrade an already validated draft.");
    }

    public static void BuildsPromptWithCoverageAndExplicitDialogueRules()
    {
        var project = new ProjectDto { Name = "Projet dialogue", Mission = "Créer un poste Linux local.", CpuTargets = ["x64"] };
        var draft = new FramingDraftDto
        {
            Answers = [new() { Text = "Démarrage simple.", Kind = "decision" }]
        };

        var prompt = AtelierCoordinator.BuildPrompt(project, draft, [], "Je reporte ce choix.");

        Check(prompt.Contains("\"coverage\"", StringComparison.Ordinal) &&
              prompt.Contains("\"open_sections\"", StringComparison.Ordinal),
            "The coordinator must receive explicit framing coverage without inferring completion.");
        Check(prompt.Contains("une seule question", StringComparison.OrdinalIgnoreCase) &&
              prompt.Contains("reporter", StringComparison.OrdinalIgnoreCase) &&
              prompt.Contains("contradiction", StringComparison.OrdinalIgnoreCase) &&
              prompt.Contains("Ne récite pas les étapes", StringComparison.Ordinal) &&
              prompt.Contains("synthèse structurée", StringComparison.Ordinal) &&
              prompt.Contains("options comparables", StringComparison.Ordinal) &&
              prompt.Contains("recommandation motivée", StringComparison.Ordinal) &&
              prompt.Contains("réponse entièrement libre", StringComparison.Ordinal) &&
              prompt.Contains("ne remplace rien sans accord explicite", StringComparison.Ordinal),
            "The conversation prompt must guide progressive synthesis, alternatives, free answers, deferrals, and explicit revision consent.");
        Check(prompt.Contains("proposal.step", StringComparison.Ordinal) &&
              prompt.Contains("1 à 7", StringComparison.Ordinal),
            "Only substantive framing sections may receive a proposal.");
    }

    public static void RejectsProposalForSynthesisStep()
    {
        var response = AtelierCoordinator.ParseResponse(
            "{\"reply\":\"Synthèse prête.\",\"proposal\":{\"step\":8,\"text\":\"Cadrage validé.\",\"kind\":\"proposal\"}}");

        Check(response.Proposal is null,
            "Step 8 is a review/validation section, not a writable answer target for an assistant proposal.");
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
