using System.Globalization;
using BrumeOSStudio.Desktop.Models;

namespace BrumeOSStudio.Desktop.Services;

public enum ProjectCatalogFilter
{
    All,
    NotStarted,
    InProgress,
    Validated
}

public enum ProjectCatalogSort
{
    MostRecent,
    NameAscending
}

public static class ProjectCatalogQuery
{
    public static List<ProjectDto> Apply(
        IEnumerable<ProjectDto> projects,
        string? search,
        ProjectCatalogFilter filter,
        ProjectCatalogSort sort)
    {
        var term = search?.Trim();
        IEnumerable<ProjectDto> result = projects.Where(project => MatchesFilter(project, filter));
        if (!string.IsNullOrEmpty(term))
        {
            result = result.Where(project =>
                project.Name.Contains(term, StringComparison.OrdinalIgnoreCase) ||
                project.Mission.Contains(term, StringComparison.OrdinalIgnoreCase));
        }

        return sort switch
        {
            ProjectCatalogSort.MostRecent => result
                .OrderByDescending(CreationTime)
                .ThenBy(project => project.Id, StringComparer.Ordinal)
                .ToList(),
            ProjectCatalogSort.NameAscending => result
                .OrderBy(project => project.Name, StringComparer.CurrentCultureIgnoreCase)
                .ThenBy(project => project.Id, StringComparer.Ordinal)
                .ToList(),
            _ => throw new ArgumentOutOfRangeException(nameof(sort), sort, "Tri de projets inconnu.")
        };
    }

    private static bool MatchesFilter(ProjectDto project, ProjectCatalogFilter filter) => filter switch
    {
        ProjectCatalogFilter.All => true,
        ProjectCatalogFilter.Validated => project.ValidatedAt is not null,
        ProjectCatalogFilter.InProgress => project.ValidatedAt is null && project.FramingStep is >= 1 and <= 8,
        ProjectCatalogFilter.NotStarted => project.ValidatedAt is null && project.FramingStep is not (>= 1 and <= 8),
        _ => throw new ArgumentOutOfRangeException(nameof(filter), filter, "Filtre de projets inconnu.")
    };

    private static DateTimeOffset CreationTime(ProjectDto project) =>
        DateTimeOffset.TryParse(project.CreatedAt, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal,
            out var createdAt)
            ? createdAt
            : DateTimeOffset.MinValue;
}
