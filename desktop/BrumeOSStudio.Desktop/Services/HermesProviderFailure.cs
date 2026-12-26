using System.Text.Json;
using System.Text.RegularExpressions;

namespace BrumeOSStudio.Desktop.Services;

public enum HermesFailureKind
{
    Unknown,
    QuotaExceeded,
    RateLimited,
    TemporarilyUnavailable,
    TimedOut
}

public sealed class HermesProviderException(HermesFailureKind failureKind)
    : InvalidOperationException(SafeMessage(failureKind))
{
    public HermesFailureKind FailureKind { get; } = failureKind;

    public bool AllowsFallback => FailureKind is
        HermesFailureKind.QuotaExceeded or
        HermesFailureKind.RateLimited or
        HermesFailureKind.TemporarilyUnavailable or
        HermesFailureKind.TimedOut;

    private static string SafeMessage(HermesFailureKind kind) => kind switch
    {
        HermesFailureKind.QuotaExceeded => "Le quota du fournisseur Hermes est épuisé.",
        HermesFailureKind.RateLimited => "Le fournisseur Hermes limite temporairement les requêtes.",
        HermesFailureKind.TemporarilyUnavailable => "Le fournisseur Hermes est temporairement indisponible.",
        HermesFailureKind.TimedOut => "Le délai de réponse Hermes est dépassé.",
        _ => "La requête Hermes a échoué."
    };
}

internal static class HermesProviderFailureClassifier
{
    public static HermesProviderException CreateFromStream(string output, string standardError)
    {
        foreach (var line in output.Split(new[] { (char)13, (char)10 },
                     StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            try
            {
                using var document = JsonDocument.Parse(line);
                var root = document.RootElement;
                if (root.TryGetProperty("error", out var error))
                    return Create(error.GetRawText(), standardError);

                if (root.TryGetProperty("type", out var type) && type.ValueKind == JsonValueKind.String &&
                    type.GetString() is "error" or "provider_error")
                {
                    var message = root.TryGetProperty("message", out var messageElement)
                        ? messageElement.GetRawText()
                        : "";
                    var code = root.TryGetProperty("code", out var codeElement)
                        ? codeElement.GetRawText()
                        : "";
                    return Create(code, message, standardError);
                }
            }
            catch (JsonException)
            {
                // Non-JSON diagnostics are only inspected on stderr below.
            }
        }

        return Create(standardError);
    }

    public static HermesProviderException Create(params string?[] details)
    {
        var source = string.Join(" ", details.Where(detail => !string.IsNullOrWhiteSpace(detail)))
            .ToLowerInvariant();
        var kind = ContainsAny(source,
            "insufficient_quota", "quota_exceeded", "quota exceeded", "quota exhausted",
            "billing_hard_limit", "billing limit reached")
            ? HermesFailureKind.QuotaExceeded
            : ContainsAny(source, "rate_limit", "rate limit", "too many requests") ||
              HasStatus(source, "429")
                ? HermesFailureKind.RateLimited
                : ContainsAny(source,
                      "overloaded_error", "server overloaded", "temporarily unavailable", "service unavailable") ||
                  new[] { "502", "503", "504", "529" }.Any(code => HasStatus(source, code))
                    ? HermesFailureKind.TemporarilyUnavailable
                    : HermesFailureKind.Unknown;

        return new HermesProviderException(kind);
    }

    private static bool ContainsAny(string source, params string[] markers) =>
        markers.Any(marker => source.Contains(marker, StringComparison.Ordinal));

    private static bool HasStatus(string source, string code) =>
        Regex.IsMatch(source,
            $@"(?:""(?:status|status_code|code)""\s*:\s*|(?:status|status_code)\s*[:=]\s*|http(?:/\d(?:\.\d)?)?\s+){code}\b",
            RegexOptions.CultureInvariant);
}
