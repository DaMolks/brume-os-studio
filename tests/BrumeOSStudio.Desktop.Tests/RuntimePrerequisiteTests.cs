using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class RuntimePrerequisiteTests
{
    public static async Task SelectsCompatiblePythonViaGenericLauncherWhenPinnedVersionIsAbsent()
    {
        var probes = new List<string>();
        var checker = new RuntimePrerequisiteChecker(
            () => new Version(10, 0, 7),
            (executable, arguments, _) =>
            {
                probes.Add($"{executable} {string.Join(" ", arguments)}");
                if (executable == "python")
                    return Task.FromResult<string?>(null);
                if (executable == "py" && arguments.SequenceEqual(new[] { "-3.11", "--version" }))
                    return Task.FromResult<string?>("Python 3.11 was not found");
                if (executable == "py" && arguments.SequenceEqual(new[] { "-3", "--version" }))
                    return Task.FromResult<string?>("Python 3.14.9");
                return Task.FromResult<string?>(null);
            });

        var selection = await checker.CheckAsync();

        Check(selection.Executable == "py" && selection.PrefixArguments.SequenceEqual(new[] { "-3" }),
            "The generic Windows launcher must select its compatible Python 3 runtime.");
        Check(probes.SequenceEqual(new[] { "python --version", "py -3.11 --version", "py -3 --version" }),
            "Python detection must reach the generic launcher after a missing pinned runtime.");
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
