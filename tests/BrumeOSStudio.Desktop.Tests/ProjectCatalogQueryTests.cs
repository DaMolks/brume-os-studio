using BrumeOSStudio.Desktop.Models;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class ProjectCatalogQueryTests
{
    public static void SearchMatchesNameAndMissionWithoutCaseSensitivity()
    {
        var projects = new[]
        {
            Project("Photo", "Créer un poste créatif", "p1"),
            Project("Bureau", "Poste de travail quotidien", "p2")
        };

        var byName = ProjectCatalogQuery.Apply(projects, "  PHOTO ", ProjectCatalogFilter.All, ProjectCatalogSort.MostRecent);
        var byMission = ProjectCatalogQuery.Apply(projects, "CRÉATIF", ProjectCatalogFilter.All, ProjectCatalogSort.MostRecent);

        Check(byName.Select(project => project.Id).SequenceEqual(["p1"]), "Search must match a trimmed project name.");
        Check(byMission.Select(project => project.Id).SequenceEqual(["p1"]), "Search must match a mission without case sensitivity.");
    }

    public static void FiltersProjectsByFramingState()
    {
        var projects = new[]
        {
            Project("Validé", "Mission validée", "validated", step: 8, validatedAt: "2026-12-26T12:00:00+00:00"),
            Project("En cours", "Mission active", "active", step: 3),
            Project("À commencer", "Mission à cadrer", "new")
        };

        var validated = ProjectCatalogQuery.Apply(projects, "", ProjectCatalogFilter.Validated, ProjectCatalogSort.MostRecent);
        var active = ProjectCatalogQuery.Apply(projects, "", ProjectCatalogFilter.InProgress, ProjectCatalogSort.MostRecent);
        var notStarted = ProjectCatalogQuery.Apply(projects, "", ProjectCatalogFilter.NotStarted, ProjectCatalogSort.MostRecent);

        Check(validated.Select(project => project.Id).SequenceEqual(["validated"]), "Validated projects must not appear in other state filters.");
        Check(active.Select(project => project.Id).SequenceEqual(["active"]), "Only a saved framing step is in progress.");
        Check(notStarted.Select(project => project.Id).SequenceEqual(["new"]), "Projects without a saved framing step are not started.");
    }

    public static void SortsByCreationTimeOrNameWithoutMutatingSource()
    {
        var projects = new[]
        {
            Project("Zulu", "Mission Z", "old", createdAt: "2026-12-24T10:00:00+00:00"),
            Project("alpha", "Mission A", "new", createdAt: "2026-12-26T10:00:00+00:00")
        };

        var recent = ProjectCatalogQuery.Apply(projects, "", ProjectCatalogFilter.All, ProjectCatalogSort.MostRecent);
        var alphabetical = ProjectCatalogQuery.Apply(projects, "", ProjectCatalogFilter.All, ProjectCatalogSort.NameAscending);

        Check(recent.Select(project => project.Id).SequenceEqual(["new", "old"]), "Recent sorting must use the creation timestamp.");
        Check(alphabetical.Select(project => project.Id).SequenceEqual(["new", "old"]), "Name sorting must ignore case.");
        Check(projects.Select(project => project.Id).SequenceEqual(["old", "new"]), "Querying must not reorder the source collection.");
    }

    private static ProjectDto Project(
        string name,
        string mission,
        string id,
        int? step = null,
        string? validatedAt = null,
        string? createdAt = null) => new()
    {
        Id = id,
        Name = name,
        Mission = mission,
        FramingStep = step,
        ValidatedAt = validatedAt,
        CreatedAt = createdAt ?? "2026-12-25T10:00:00+00:00"
    };

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
