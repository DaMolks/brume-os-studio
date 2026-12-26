using System.Text.Json;

namespace BrumeOSStudio.Desktop.Services;

public sealed class AgentProfile(string id, string name, string model)
{
    public string Id { get; } = id;
    public string Name { get; set; } = name;
    public string Model { get; set; } = model;
    public string ReasoningEffort { get; set; } = "";
    public int? ContextLimitTokens { get; set; }
    public int TimeoutSeconds { get; set; } = 180;
    public List<string> FallbackModels { get; set; } = [];
    public Dictionary<string, AgentProfileOverride> ProjectOverrides { get; set; } = new(StringComparer.Ordinal);
}

public sealed class AgentProfileOverride
{
    public string? Model { get; set; }
    public string? ReasoningEffort { get; set; }
    public int? ContextLimitTokens { get; set; }
    public int? TimeoutSeconds { get; set; }
    public List<string>? FallbackModels { get; set; }
}

public sealed record AgentModelSettings(
    string Model,
    string ReasoningEffort,
    int? ContextLimitTokens,
    int TimeoutSeconds,
    IReadOnlyList<string> FallbackModels);

public static class AgentProfiles
{
    public static IReadOnlyList<string> SupportedReasoningEfforts { get; } = Array.AsReadOnly(new[]
    {
        "none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"
    });
    private static readonly HashSet<string> ReasoningEfforts = new(SupportedReasoningEfforts, StringComparer.Ordinal);

    public static List<AgentProfile> Defaults() =>
    [
        new("guide", "Cadrage", ""), new("lead", "Pilotage", ""),
        new("review", "Relecture indépendante", "")
    ];

    public static bool IsValidReasoningEffort(string? value) =>
        string.IsNullOrEmpty(value) || ReasoningEfforts.Contains(value);

    public static AgentModelSettings Resolve(AgentProfile profile, string? projectId)
    {
        ArgumentNullException.ThrowIfNull(profile);
        ValidateProfile(profile);

        var model = profile.Model;
        var reasoningEffort = profile.ReasoningEffort;
        var contextLimitTokens = profile.ContextLimitTokens;
        var timeoutSeconds = profile.TimeoutSeconds;
        var fallbackModels = profile.FallbackModels;
        if (!string.IsNullOrEmpty(projectId) &&
            profile.ProjectOverrides.TryGetValue(projectId, out var projectOverride))
        {
            model = projectOverride.Model ?? model;
            reasoningEffort = projectOverride.ReasoningEffort ?? reasoningEffort;
            contextLimitTokens = projectOverride.ContextLimitTokens ?? contextLimitTokens;
            timeoutSeconds = projectOverride.TimeoutSeconds ?? timeoutSeconds;
            fallbackModels = projectOverride.FallbackModels ?? fallbackModels;
        }

        return new AgentModelSettings(
            model, reasoningEffort, contextLimitTokens, timeoutSeconds, fallbackModels.ToArray());
    }

    public static string Serialize(List<AgentProfile> profiles)
    {
        Validate(profiles);
        return JsonSerializer.Serialize(profiles);
    }

    public static List<AgentProfile> Parse(string json)
    {
        var profiles = JsonSerializer.Deserialize<List<AgentProfile>>(json) ?? [];
        Validate(profiles);
        return profiles;
    }

    private static void Validate(List<AgentProfile> profiles)
    {
        if (profiles.Any(p => p == null) ||
            profiles.Select(p => p.Id).Distinct().Count() != profiles.Count ||
            !profiles.Take(3).Select(p => p.Id).SequenceEqual(Defaults().Select(p => p.Id)))
            throw new ArgumentException("Vérifie les noms et identifiants des agents et des modèles.");

        foreach (var profile in profiles) ValidateProfile(profile);
    }

    private static void ValidateProfile(AgentProfile profile)
    {
        if (string.IsNullOrWhiteSpace(profile.Id) || profile.Id.Length > 200 ||
            profile.Id != profile.Id.Trim() || profile.Id.Any(char.IsControl) ||
            string.IsNullOrWhiteSpace(profile.Name) || profile.Name.Length > 200 || profile.Name.Any(char.IsControl) ||
            !IsValidModel(profile.Model) || !IsValidReasoningEffort(profile.ReasoningEffort) ||
            profile.ContextLimitTokens is < 1 or > 1_000_000 ||
            profile.TimeoutSeconds is < 1 or > 3600 || profile.FallbackModels is null ||
            profile.ProjectOverrides is null)
            throw new ArgumentException("Vérifie les modèles, les délais et les paramètres des profils Hermes.");

        ValidateFallbacks(profile.FallbackModels, profile.Model);
        foreach (var (projectId, projectOverride) in profile.ProjectOverrides)
        {
            if (string.IsNullOrWhiteSpace(projectId) || projectId.Length > 200 ||
                projectId != projectId.Trim() || projectId.Any(char.IsControl) || projectOverride is null ||
                projectOverride.Model is not null && !IsValidModel(projectOverride.Model) ||
                projectOverride.ReasoningEffort is not null && !IsValidReasoningEffort(projectOverride.ReasoningEffort) ||
                projectOverride.ContextLimitTokens is < 1 or > 1_000_000 ||
                projectOverride.TimeoutSeconds is < 1 or > 3600)
                throw new ArgumentException("Vérifie les surcharges Hermes propres aux projets.");

            var effectivePrimaryModel = projectOverride.Model ?? profile.Model;
            var effectiveFallbackModels = projectOverride.FallbackModels ?? profile.FallbackModels;
            ValidateFallbacks(effectiveFallbackModels, effectivePrimaryModel);
        }
    }

    private static bool IsValidModel(string? model) =>
        model is not null && model.Length <= 200 && model == model.Trim() &&
        !model.StartsWith('-') && !model.Any(char.IsControl);

    private static void ValidateFallbacks(List<string> models, string primaryModel)
    {
        if (models.Count > 10 || models.Any(model => string.IsNullOrWhiteSpace(model) || !IsValidModel(model)) ||
            models.Distinct(StringComparer.OrdinalIgnoreCase).Count() != models.Count ||
            models.Any(model => string.Equals(model, primaryModel, StringComparison.OrdinalIgnoreCase)))
            throw new ArgumentException("Vérifie la chaîne de secours Hermes; chaque modèle doit être distinct.");
    }
}
