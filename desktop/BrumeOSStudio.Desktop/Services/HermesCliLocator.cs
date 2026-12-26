using System.IO;

namespace BrumeOSStudio.Desktop.Services;

public static class HermesCliLocator
{
    public static string? Find()
    {
        var fromPath = FindInPath(Environment.GetEnvironmentVariable("PATH"));
        if (fromPath is not null) return fromPath;

        var localInstall = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "hermes", "hermes-agent", ".hermes", "bin", "hermes.exe");
        return File.Exists(localInstall) ? localInstall : null;
    }

    public static string? FindInPath(string? path)
    {
        if (string.IsNullOrWhiteSpace(path)) return null;
        foreach (var entry in path.Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            var directory = entry.Trim('"');
            if (directory.Length == 0) continue;
            var executable = Path.Combine(directory, "hermes.exe");
            if (File.Exists(executable)) return Path.GetFullPath(executable);
        }
        return null;
    }
}
