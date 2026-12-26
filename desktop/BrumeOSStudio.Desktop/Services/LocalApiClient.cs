using System.Net;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using BrumeOSStudio.Desktop.Models;

namespace BrumeOSStudio.Desktop.Services;

public sealed class FramingConflictException(string message) : Exception(message);

public sealed class LocalApiClient(Uri baseAddress) : IDisposable
{
    private readonly HttpClient _http = new() { BaseAddress = baseAddress, Timeout = TimeSpan.FromSeconds(8) };
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    public async Task<List<ProjectDto>> GetProjectsAsync(CancellationToken cancellationToken = default)
    {
        using var response = await _http.GetAsync("api/projects", cancellationToken);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<ProjectList>(JsonOptions, cancellationToken);
        return result?.Projects ?? [];
    }

    public async Task<ProjectDto> CreateProjectDraftAsync(string name, string mission, CancellationToken cancellationToken = default)
    {
        var payload = new { draft = true, name, mission };
        using var body = JsonBody(payload);
        using var response = await _http.PostAsync("api/projects", body, cancellationToken);
        var content = await response.Content.ReadAsStringAsync(cancellationToken);
        if (!response.IsSuccessStatusCode)
            throw new InvalidOperationException(ReadError(content, $"Création impossible ({(int)response.StatusCode})."));
        return JsonSerializer.Deserialize<ProjectDto>(content, JsonOptions)
            ?? throw new InvalidOperationException("Réponse invalide du service local.");
    }

    public async Task<FramingDraftDto> GetFramingAsync(string projectId, CancellationToken cancellationToken = default)
    {
        using var response = await _http.GetAsync($"api/projects/{Uri.EscapeDataString(projectId)}/framing", cancellationToken);
        var content = await response.Content.ReadAsStringAsync(cancellationToken);
        if (!response.IsSuccessStatusCode)
            throw new InvalidOperationException(ReadError(content, $"Cadrage introuvable ({(int)response.StatusCode})."));
        return JsonSerializer.Deserialize<FramingDraftDto>(content, JsonOptions)
            ?? throw new InvalidOperationException("Réponse de cadrage invalide.");
    }

    public async Task<FramingDraftDto> SaveFramingAsync(
        string projectId,
        FramingDraftDto draft,
        bool validate,
        CancellationToken cancellationToken = default)
    {
        var payload = new
        {
            revision = draft.Revision,
            step = draft.Step,
            validated_at = (string?)null,
            answers = draft.Answers.Select(answer => new { text = answer.Text, kind = answer.Kind }).ToList(),
            boot_modes = draft.BootModes,
            requirements = draft.Requirements.Select(requirement => new
            {
                title = requirement.Title,
                priority = requirement.Priority,
                acceptance = requirement.Acceptance
            }).ToList(),
            validate
        };
        using var body = JsonBody(payload);
        using var response = await _http.PutAsync(
            $"api/projects/{Uri.EscapeDataString(projectId)}/framing", body, cancellationToken);
        var content = await response.Content.ReadAsStringAsync(cancellationToken);
        if (response.StatusCode == HttpStatusCode.Conflict)
            throw new FramingConflictException(ReadError(content, "Le cadrage a changé ailleurs. Recharge avant de continuer."));
        if (!response.IsSuccessStatusCode)
            throw new InvalidOperationException(ReadError(content, $"Enregistrement impossible ({(int)response.StatusCode})."));
        return JsonSerializer.Deserialize<FramingDraftDto>(content, JsonOptions)
            ?? throw new InvalidOperationException("Réponse d’enregistrement invalide.");
    }

    // Le serveur local lit Content-Length, sans décodage du transfert par blocs.
    private static StringContent JsonBody<T>(T payload) =>
        new(JsonSerializer.Serialize(payload, JsonOptions), Encoding.UTF8, "application/json");

    private static string ReadError(string json, string fallback)
    {
        try
        {
            using var document = JsonDocument.Parse(json);
            if (document.RootElement.TryGetProperty("error", out var error))
                return error.GetString() ?? fallback;
        }
        catch (JsonException)
        {
            // The fallback is safer than exposing a raw response body.
        }
        return fallback;
    }

    public void Dispose() => _http.Dispose();

    private sealed class ProjectList
    {
        public List<ProjectDto> Projects { get; set; } = [];
    }
}