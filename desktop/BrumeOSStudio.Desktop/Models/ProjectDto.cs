using System.Text.Json.Serialization;

namespace BrumeOSStudio.Desktop.Models;

public sealed class ProjectDto
{
    [JsonPropertyName("id")] public string Id { get; set; } = "";
    [JsonPropertyName("name")] public string Name { get; set; } = "";
    [JsonPropertyName("mission")] public string Mission { get; set; } = "";
    [JsonPropertyName("base_distribution")] public string BaseDistribution { get; set; } = "arch";
    [JsonPropertyName("cpu_targets")] public List<string> CpuTargets { get; set; } = [];
    [JsonPropertyName("boot_modes")] public List<string> BootModes { get; set; } = [];
    [JsonPropertyName("requirements")] public List<RequirementDto> Requirements { get; set; } = [];
    [JsonPropertyName("created_at")] public string CreatedAt { get; set; } = "";
    [JsonPropertyName("framing_step")] public int? FramingStep { get; set; }
    [JsonPropertyName("validated_at")] public string? ValidatedAt { get; set; }
}

public sealed class RequirementDto
{
    [JsonPropertyName("title")] public string Title { get; set; } = "";
    [JsonPropertyName("priority")] public string Priority { get; set; } = "mandatory";
    [JsonPropertyName("acceptance")] public string Acceptance { get; set; } = "";
}

public sealed class AnswerDto
{
    [JsonPropertyName("text")] public string Text { get; set; } = "";
    [JsonPropertyName("kind")] public string Kind { get; set; } = "proposal";
}

public sealed class FramingDraftDto
{
    [JsonPropertyName("revision")] public int Revision { get; set; }
    [JsonPropertyName("step")] public int Step { get; set; } = 1;
    [JsonPropertyName("validated_at")] public string? ValidatedAt { get; set; }
    [JsonPropertyName("answers")] public List<AnswerDto> Answers { get; set; } = [];
    [JsonPropertyName("boot_modes")] public List<string> BootModes { get; set; } = [];
    [JsonPropertyName("requirements")] public List<RequirementDto> Requirements { get; set; } = [];
}
