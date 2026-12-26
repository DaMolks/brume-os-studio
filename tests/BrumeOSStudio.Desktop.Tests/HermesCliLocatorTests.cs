using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class HermesCliLocatorTests
{
    public static void DetectsCliWithoutStartingIt()
    {
        var scratch = Environment.GetEnvironmentVariable("TMPDIR") ?? Path.GetTempPath();
        var directory = Path.Combine(scratch, "brume-hermes-locator-tests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        var executable = Path.Combine(directory, "hermes.exe");
        try
        {
            File.WriteAllBytes(executable, []);
            var found = HermesCliLocator.FindInPath(directory);
            Check(found == executable, "The installed Windows Hermes executable must be detected from PATH.");
        }
        finally
        {
            Directory.Delete(directory, recursive: true);
        }
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
