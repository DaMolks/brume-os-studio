using System.Text.Json;

namespace BrumeOSStudio.Desktop.Services;

public sealed record HermesTokenUsage(
    int? InputTokens,
    int? OutputTokens,
    int? TotalTokens,
    int? CacheReadTokens,
    int? CacheWriteTokens);

public sealed record HermesProviderResult(string Text, HermesTokenUsage? Usage);

public static class HermesStreamJson
{
    public static string ReadResult(string output) => ReadResponse(output).Text;

    public static string ReadResult(string output, string standardError, int processExitCode) =>
        ReadResponse(output, standardError, processExitCode).Text;

    public static HermesProviderResult ReadResponse(string output) => ReadResponse(output, "", 0);

    public static HermesProviderResult ReadResponse(string output, string standardError, int processExitCode)
    {
        ArgumentNullException.ThrowIfNull(output);
        ArgumentNullException.ThrowIfNull(standardError);
        if (processExitCode != 0)
            throw HermesProviderFailureClassifier.CreateFromStream(output, standardError);

        string? response = null;
        HermesTokenUsage? usage = null;
        foreach (var line in output.Split(new[] { (char)13, (char)10 }, StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            using var document = JsonDocument.Parse(line);
            var root = document.RootElement;
            if (!root.TryGetProperty("type", out var typeElement) || typeElement.ValueKind != JsonValueKind.String)
                throw new InvalidOperationException("Réponse Hermes invalide.");

            var type = typeElement.GetString();
            if (type is "error" or "provider_error")
                throw HermesProviderFailureClassifier.CreateFromStream(line, standardError);
            if (type is "tool_use" or "tool_result")
                throw new InvalidOperationException("Hermes a émis un événement d’outil; la réponse est refusée.");
            if (type != "result") continue;
            if (response is not null)
                throw new InvalidOperationException("Hermes a émis plusieurs résultats pour une requête.");
            if (!root.TryGetProperty("exit_code", out var exitCodeElement) ||
                !exitCodeElement.TryGetInt32(out var exitCode))
                throw new InvalidOperationException("Réponse Hermes invalide.");
            if (exitCode != 0)
                throw HermesProviderFailureClassifier.CreateFromStream(line, standardError);
            if (root.TryGetProperty("error", out var providerError))
                throw HermesProviderFailureClassifier.Create(providerError.GetRawText(), standardError);
            if (!root.TryGetProperty("text", out var textElement) || textElement.ValueKind != JsonValueKind.String)
                throw new InvalidOperationException("Hermes n’a renvoyé aucun texte.");
            response = textElement.GetString();
            if (root.TryGetProperty("tokens", out var tokenElement))
                usage = ReadTokenUsage(tokenElement);
        }

        var text = string.IsNullOrWhiteSpace(response)
            ? throw new InvalidOperationException("Hermes n’a renvoyé aucun résultat textuel.")
            : response;
        return new HermesProviderResult(text, usage);
    }

    private static HermesTokenUsage? ReadTokenUsage(JsonElement tokens)
    {
        if (tokens.ValueKind != JsonValueKind.Object ||
            !TryReadOptionalTokenCount(tokens, "input", out var input) ||
            !TryReadOptionalTokenCount(tokens, "output", out var output) ||
            !TryReadOptionalTokenCount(tokens, "total", out var total) ||
            !TryReadOptionalTokenCount(tokens, "cache_read", out var cacheRead) ||
            !TryReadOptionalTokenCount(tokens, "cache_write", out var cacheWrite))
            return null;

        var usage = new HermesTokenUsage(input, output, total, cacheRead, cacheWrite);
        return usage.InputTokens.HasValue || usage.OutputTokens.HasValue || usage.TotalTokens.HasValue ||
            usage.CacheReadTokens.HasValue || usage.CacheWriteTokens.HasValue
            ? usage
            : null;
    }

    private static bool TryReadOptionalTokenCount(JsonElement tokens, string name, out int? count)
    {
        count = null;
        if (!tokens.TryGetProperty(name, out var value)) return true;
        if (value.ValueKind != JsonValueKind.Number || !value.TryGetInt32(out var parsed) || parsed < 0)
            return false;
        count = parsed;
        return true;
    }
}
