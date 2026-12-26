using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class HermesCommandFactoryTests
{
    public static void BuildsToollessNonInteractiveInvocation()
    {
        var startInfo = HermesCommandFactory.CreateStartInfo(
            "hermes.exe", "C:\\BrumeTest", "model-for-test");
        var args = startInfo.ArgumentList.ToArray();
        var toolsetsIndex = Array.IndexOf(args, "--toolsets");

        Check(startInfo.FileName == "hermes.exe", "The configured Hermes executable must be used.");
        Check(!startInfo.UseShellExecute, "Hermes must start without a command shell.");
        Check(startInfo.RedirectStandardInput, "The prompt must travel through stdin.");
        Check(startInfo.RedirectStandardOutput && startInfo.RedirectStandardError,
            "The non-interactive response must be captured.");
        Check(args.Contains("--oneshot") && args.Contains("--query-file") && args.Contains("-"),
            "The request must be a one-shot query read from stdin.");
        Check(args.Contains("--format") && args.Contains("stream-json"),
            "The output must use Hermes' machine-readable one-shot protocol.");
        Check(toolsetsIndex >= 0 && args[toolsetsIndex + 1] == ",",
            "An explicit empty toolset selection must disable every Hermes tool.");
        Check(args.Contains("--ignore-rules"), "Project rules and skills must not expand the coordinator scope.");
        Check(args.Contains("--model") && args[^1] == "model-for-test",
            "The configured model must be passed as a separate argument.");
        Check(!args.Contains("--yolo") && !args.Contains("--worktree") && !args.Contains("--resume"),
            "The coordinator must not grant execution, create a worktree, or resume a worker session.");
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
