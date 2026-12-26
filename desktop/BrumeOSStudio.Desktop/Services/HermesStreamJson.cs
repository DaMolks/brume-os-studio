using System.Text.Json;

namespace BrumeOSStudio.Desktop.Services;

public static class HermesStreamJson
{
    public static string ReadResult(string output)
    {
        ArgumentNullException.ThrowIfNull(output);
        string? response = null;
        foreach (var line in output.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            using var document = JsonDocument.Parse(line);
            var root = document.RootElement;
            if (!root.TryGetProperty("type", out var typeElement) || typeElement.ValueKind != JsonValueKind.String)
                throw new InvalidOperationException("Réponse Hermes invalide.");

            var type = typeElement.GetString();
            if (type is "tool_use" or "tool_result")
                throw new InvalidOperationException("Hermes a émis un événement d’outil; la réponse est refusée.");
            if (type != "result") continue;
            if (response is not null)
                throw new InvalidOperationException("Hermes a émis plusieurs résultats pour une requête.");
            if (!root.TryGetProperty("exit_code", out var exitCodeElement) ||
                !exitCodeElement.TryGetInt32(out var exitCode) || exitCode != 0)
                throw new InvalidOperationException("La requête Hermes a échoué.");
            if (!root.TryGetProperty("text", out var textElement) || textElement.ValueKind != JsonValueKind.String)
                throw new InvalidOperationException("Hermes n’a renvoyé aucun texte.");
            response = textElement.GetString();
        }

        return string.IsNullOrWhiteSpace(response)
            ? throw new InvalidOperationException("Hermes n’a renvoyé aucun résultat textuel.")
            : response;
    }
}
