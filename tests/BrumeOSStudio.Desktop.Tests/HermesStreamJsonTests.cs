using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class HermesStreamJsonTests
{
    public static void ReadsOnlyTextResultsAndRejectsToolEvents()
    {
        var response = HermesStreamJson.ReadResult(
            "{\"type\":\"system\",\"subtype\":\"init\"}\n" +
            "{\"type\":\"text\",\"text\":\"Bonjour\"}\n" +
            "{\"type\":\"result\",\"exit_code\":0,\"text\":\"Bonjour\"}");
        var blockedTool = false;
        try
        {
            HermesStreamJson.ReadResult(
                "{\"type\":\"tool_use\",\"name\":\"terminal\"}\n" +
                "{\"type\":\"result\",\"exit_code\":0,\"text\":\"Réponse\"}");
        }
        catch (InvalidOperationException)
        {
            blockedTool = true;
        }

        Check(response == "Bonjour", "The final plain-text response must be extracted from JSONL.");
        Check(blockedTool, "Any tool event must invalidate the response instead of being accepted.");
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
