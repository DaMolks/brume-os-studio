using System.Text;
using BrumeOSStudio.Desktop.Models;

namespace BrumeOSStudio.Desktop.Services;

public sealed record FramingSynthesisSection(
    int Step,
    string Title,
    string Kind,
    string KindLabel,
    string Text,
    bool HasCapturedContent);

public sealed record FramingSynthesisRequirement(
    string Title,
    string Priority,
    string PriorityLabel,
    string Acceptance);

public sealed record FramingSynthesis(
    string ProjectName,
    string Mission,
    string BaseDistribution,
    IReadOnlyList<string> CpuTargets,
    IReadOnlyList<string> BootModes,
    IReadOnlyList<FramingSynthesisSection> Sections,
    IReadOnlyList<FramingSynthesisRequirement> Requirements,
    IReadOnlyList<int> UnresolvedSteps,
    int CoveredSectionCount,
    bool IsValidated);

public static class FramingSynthesisBuilder
{
    private static readonly string[] SectionTitles =
    [
        "Vision et intention",
        "Utilisateurs et usages",
        "Parcours et expérience",
        "Fonctions et contenu",
        "Cible technique et compatibilité",
        "Contraintes, sécurité et non-objectifs",
        "Critères d’acceptation et tests"
    ];

    public static FramingSynthesis Build(ProjectDto project, FramingDraftDto draft)
    {
        ArgumentNullException.ThrowIfNull(project);
        ArgumentNullException.ThrowIfNull(draft);

        var cpuTargets = DistinctValues(project.CpuTargets);
        var bootModes = DistinctValues(project.BootModes.Concat(draft.BootModes));
        var requirements = draft.Requirements
            .Select(requirement => new FramingSynthesisRequirement(
                requirement.Title ?? "",
                requirement.Priority ?? "",
                FormatPriority(requirement.Priority ?? ""),
                requirement.Acceptance ?? ""))
            .ToArray();

        var sections = SectionTitles.Select((title, index) =>
        {
            var step = index + 1;
            var answer = draft.Answers.ElementAtOrDefault(index);
            var kind = answer?.Kind ?? "";
            var text = answer?.Text ?? "";
            var hasStructuredData = step switch
            {
                1 => !string.IsNullOrWhiteSpace(project.Mission),
                5 => cpuTargets.Count > 0 || bootModes.Count > 0,
                7 => requirements.Any(requirement =>
                    !string.IsNullOrWhiteSpace(requirement.Title) ||
                    !string.IsNullOrWhiteSpace(requirement.Acceptance)),
                _ => false
            };
            return new FramingSynthesisSection(
                step,
                title,
                kind,
                KindLabel(kind),
                text,
                !string.IsNullOrWhiteSpace(text) || hasStructuredData);
        }).ToArray();

        var unresolvedSteps = sections
            .Where(section => !string.IsNullOrWhiteSpace(section.Text) &&
                              !string.Equals(section.Kind.Trim(), "decision", StringComparison.OrdinalIgnoreCase))
            .Select(section => section.Step)
            .ToArray();

        return new FramingSynthesis(
            project.Name ?? "",
            project.Mission ?? "",
            project.BaseDistribution ?? "",
            cpuTargets,
            bootModes,
            sections,
            requirements,
            unresolvedSteps,
            sections.Count(section => section.HasCapturedContent),
            !string.IsNullOrWhiteSpace(draft.ValidatedAt));
    }

    public static string BuildStructuredBrief(ProjectDto project, FramingDraftDto draft)
    {
        var synthesis = Build(project, draft);
        var brief = new StringBuilder();
        brief.AppendLine($"# Cahier de cadrage — {DisplayOrMissing(synthesis.ProjectName)}");
        brief.AppendLine();
        brief.AppendLine(synthesis.IsValidated
            ? "État : Cadrage validé"
            : "État : Brouillon — non validé");
        brief.AppendLine($"Couverture de contenu : {synthesis.CoveredSectionCount}/7 rubriques renseignées (indicateur de présence de contenu, pas de validation).");
        brief.AppendLine($"Mission du projet : {DisplayOrMissing(synthesis.Mission)}");

        foreach (var section in synthesis.Sections)
        {
            brief.AppendLine();
            brief.AppendLine($"## {section.Step}. {section.Title} — {section.KindLabel}");
            brief.AppendLine(string.IsNullOrWhiteSpace(section.Text)
                ? "Aucune réponse enregistrée."
                : section.Text);

            if (section.Step == 5)
            {
                brief.AppendLine($"Distribution de base : {DisplayOrMissing(synthesis.BaseDistribution)}");
                brief.AppendLine($"Cibles CPU : {JoinOrMissing(synthesis.CpuTargets)}");
                brief.AppendLine($"Modes de démarrage : {JoinOrMissing(synthesis.BootModes.Select(FormatBootMode))}");
            }
            else if (section.Step == 7)
            {
                brief.AppendLine("Exigences enregistrées :");
                if (synthesis.Requirements.Count == 0)
                {
                    brief.AppendLine("- Aucune exigence enregistrée.");
                    continue;
                }

                foreach (var requirement in synthesis.Requirements)
                {
                    brief.AppendLine($"- {DisplayOrMissing(requirement.Title)} — priorité : {requirement.PriorityLabel}");
                    brief.AppendLine($"  Critère d’acceptation : {DisplayOrMissing(requirement.Acceptance)}");
                }
            }
        }

        brief.AppendLine();
        brief.AppendLine("## Informations non marquées comme décisions");
        if (synthesis.UnresolvedSteps.Count == 0)
        {
            brief.AppendLine("Aucune réponse non décisionnelle détectée dans les sections renseignées.");
        }
        else
        {
            foreach (var step in synthesis.UnresolvedSteps)
            {
                var section = synthesis.Sections[step - 1];
                brief.AppendLine($"- Étape {step} · {section.Title} · {section.KindLabel} : {section.Text}");
            }
        }

        return brief.ToString().TrimEnd();
    }

    private static IReadOnlyList<string> DistinctValues(IEnumerable<string> values) => values
        .Where(value => !string.IsNullOrWhiteSpace(value))
        .Select(value => value.Trim())
        .Distinct(StringComparer.OrdinalIgnoreCase)
        .ToArray();

    private static string KindLabel(string kind) => kind.Trim().ToLowerInvariant() switch
    {
        "decision" => "Décision déclarée",
        "proposal" => "Proposition (non validée)",
        "hypothesis" => "Hypothèse à vérifier",
        "question" => "Question ouverte",
        "" => "Type d’information non renseigné",
        _ => $"Type d’information non reconnu ({kind})"
    };

    private static string FormatPriority(string priority) => priority.Trim().ToLowerInvariant() switch
    {
        "mandatory" or "obligatoire" => "obligatoire",
        "desired" or "souhaitée" => "souhaitée",
        "optional" or "facultative" => "facultative",
        "" => "non renseignée",
        _ => $"non reconnue ({priority})"
    };

    private static string FormatBootMode(string value) => value.Trim().ToLowerInvariant() switch
    {
        "uefi" => "UEFI",
        "bios_legacy" => "BIOS / Legacy",
        _ => value
    };

    private static string JoinOrMissing(IEnumerable<string> values)
    {
        var materialized = values.ToArray();
        return materialized.Length == 0 ? "Non définis" : string.Join(", ", materialized);
    }

    private static string DisplayOrMissing(string value) =>
        string.IsNullOrWhiteSpace(value) ? "Non renseigné" : value.Trim();
}
