using System.Text.Json;

namespace BrumeOSStudio.Desktop.Services;

public sealed class AgentProfile(string id, string name, string model)
{
    public string Id { get; } = id;
    public string Name { get; set; } = name;
    public string Model { get; set; } = model;
}

public static class AgentProfiles
{
    public static List<AgentProfile> Defaults() =>
    [
        new("guide", "Cadrage", ""), new("lead", "Pilotage", ""),
        new("review", "Relecture indépendante", "")
    ];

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
        if (profiles.Any(p => p == null || string.IsNullOrWhiteSpace(p.Id) || string.IsNullOrWhiteSpace(p.Name) ||
            p.Model is null || p.Model.Length > 200 || p.Model.StartsWith('-') || p.Model.Any(char.IsControl)) ||
            profiles.Select(p => p.Id).Distinct().Count() != profiles.Count ||
            !profiles.Take(3).Select(p => p.Id).SequenceEqual(Defaults().Select(p => p.Id)))
            throw new ArgumentException("Vérifie les noms et identifiants des agents et des modèles.");
    }
}
