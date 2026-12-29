using System.ComponentModel;
using System.Diagnostics;
using System.Text.RegularExpressions;

namespace BrumeOSStudio.Desktop.Services;

public sealed record PythonRuntimeSelection(string Executable, IReadOnlyList<string> PrefixArguments);

public sealed class RuntimePrerequisiteChecker
{
    private static readonly Regex PythonVersionPattern = new(
        @"^\s*Python\s+(?<major>\d+)\.(?<minor>\d+)(?:(?:\.(?<build>\d+)(?:\s+.*)?)|\s*)$",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant | RegexOptions.Multiline);

    private readonly Func<Version> _dotnetVersion;
    private readonly Func<string, IReadOnlyList<string>, CancellationToken, Task<string?>> _pythonProbe;

    public RuntimePrerequisiteChecker()
        : this(static () => Environment.Version, ProbePythonVersionAsync)
    {
    }

    public RuntimePrerequisiteChecker(
        Func<Version> dotnetVersion,
        Func<string, IReadOnlyList<string>, CancellationToken, Task<string?>> pythonProbe)
    {
        ArgumentNullException.ThrowIfNull(dotnetVersion);
        ArgumentNullException.ThrowIfNull(pythonProbe);
        _dotnetVersion = dotnetVersion;
        _pythonProbe = pythonProbe;
    }

    public async Task<PythonRuntimeSelection> CheckAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var dotnetVersion = _dotnetVersion();
        if (dotnetVersion.Major != 10)
        {
            throw new InvalidOperationException(
                $"Brume OS Studio cible .NET 10 ; le runtime chargé est .NET {dotnetVersion}. " +
                "Lance l’application avec le runtime .NET 10 Windows Desktop.");
        }

        var pythonVersion = await ProbeVersionAsync("python", ["--version"], cancellationToken);
        if (IsSupportedPython(pythonVersion))
            return new PythonRuntimeSelection("python", Array.Empty<string>());

        var launcherVersion = await ProbeVersionAsync("py", ["-3.11", "--version"], cancellationToken);
        if (IsSupportedPython(launcherVersion))
            return new PythonRuntimeSelection("py", ["-3.11"]);

        var defaultLauncherVersion = await ProbeVersionAsync("py", ["-3", "--version"], cancellationToken);
        if (IsSupportedPython(defaultLauncherVersion))
            return new PythonRuntimeSelection("py", ["-3"]);

        throw new InvalidOperationException(
            "Python 3.11 ou ultérieur est requis. Détection : " +
            $"python={Describe(pythonVersion)}, py -3.11={Describe(launcherVersion)}, " +
            $"py -3={Describe(defaultLauncherVersion)}. " +
            "Configure un interpréteur Python compatible, puis relance Brume OS Studio.");
    }

    private async Task<Version?> ProbeVersionAsync(
        string executable,
        IReadOnlyList<string> arguments,
        CancellationToken cancellationToken)
    {
        var output = await _pythonProbe(executable, arguments, cancellationToken);
        var match = PythonVersionPattern.Match(output ?? string.Empty);
        if (!match.Success ||
            !int.TryParse(match.Groups["major"].Value, out var major) ||
            !int.TryParse(match.Groups["minor"].Value, out var minor))
            return null;

        if (int.TryParse(match.Groups["build"].Value, out var build))
            return new Version(major, minor, build);
        return new Version(major, minor);
    }

    private static bool IsSupportedPython(Version? version) =>
        version is { Major: 3, Minor: >= 11 };

    private static string Describe(Version? version) =>
        version?.ToString() ?? "absent ou illisible";

    private static async Task<string?> ProbePythonVersionAsync(
        string executable,
        IReadOnlyList<string> arguments,
        CancellationToken cancellationToken)
    {
        var startInfo = new ProcessStartInfo
        {
            FileName = executable,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true
        };
        foreach (var argument in arguments)
            startInfo.ArgumentList.Add(argument);

        Process? process = null;
        try
        {
            process = Process.Start(startInfo);
            if (process is null)
                return null;

            var standardOutput = process.StandardOutput.ReadToEndAsync();
            var standardError = process.StandardError.ReadToEndAsync();
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            timeout.CancelAfter(TimeSpan.FromSeconds(2));
            try
            {
                await process.WaitForExitAsync(timeout.Token);
            }
            catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
            {
                return null;
            }

            if (process.ExitCode != 0)
                return null;
            var output = await Task.WhenAll(standardOutput, standardError);
            return string.Join(Environment.NewLine, output);
        }
        catch (Win32Exception)
        {
            return null;
        }
        catch (InvalidOperationException)
        {
            return null;
        }
        catch (UnauthorizedAccessException)
        {
            return null;
        }
        finally
        {
            if (process is not null)
            {
                try
                {
                    if (!process.HasExited)
                        process.Kill(entireProcessTree: true);
                    process.WaitForExit(1000);
                }
                catch (InvalidOperationException)
                {
                    // The short-lived version probe may exit during cleanup.
                }
                catch (Win32Exception)
                {
                    // The short-lived version probe may exit during cleanup.
                }
                finally
                {
                    process.Dispose();
                }
            }
        }
    }
}
