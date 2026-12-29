using System.Diagnostics;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class DependencyPrerequisiteTests
{
    public static async Task AcceptsCurrentPythonVersionWithoutChangingInterpreter()
    {
        var checker = new RuntimePrerequisiteChecker(
            () => new Version(10, 0, 7),
            (executable, arguments, _) => Task.FromResult<string?>(
                executable == "python" && arguments.SequenceEqual(new[] { "--version" })
                    ? "Python 3.14.9"
                    : null));

        var selection = await checker.CheckAsync();

        Check(selection.Executable == "python" && selection.PrefixArguments.Count == 0,
            "A compatible Python interpreter must be reused for backend startup.");
    }

    public static async Task ReportsIncompatibleDotNetBeforePythonProbe()
    {
        var pythonProbeCount = 0;
        var backendStartCount = 0;
        var checker = new RuntimePrerequisiteChecker(
            () => new Version(9, 0, 8),
            (_, _, _) =>
            {
                pythonProbeCount++;
                return Task.FromResult<string?>("Python 3.14.9");
            });
        using var host = new LocalBackendHost(
            _ =>
            {
                backendStartCount++;
                return null;
            },
            (_, _) => Task.FromResult(true),
            checker);

        InvalidOperationException? failure = null;
        try
        {
            await host.StartOrReuseAsync();
        }
        catch (InvalidOperationException error)
        {
            failure = error;
        }

        Check(failure?.Message.Contains(".NET 10", StringComparison.Ordinal) == true,
            "An incompatible .NET runtime needs a direct .NET 10 diagnostic.");
        Check(pythonProbeCount == 0 && backendStartCount == 0,
            "An incompatible .NET runtime must stop startup before Python or backend use.");
    }

    public static async Task PythonFailureCanRetryWithoutLeakingProbeOutputOrChangingData()
    {
        var scratch = Environment.GetEnvironmentVariable("TMPDIR") ?? Path.GetTempPath();
        var temporaryDirectory = Path.Combine(scratch, "brume-dependency-tests", Guid.NewGuid().ToString("N"));
        var dataDirectory = Path.Combine(temporaryDirectory, "user-data");
        Directory.CreateDirectory(dataDirectory);
        var userDataPath = Path.Combine(dataDirectory, "existing-data.txt");
        const string userData = "données utilisateur à conserver";
        const string probeNoise = "probe-output-not-for-diagnostic";
        File.WriteAllText(userDataPath, userData);

        var previousDataDirectory = Environment.GetEnvironmentVariable("BRUME_OS_DATA_DIR");
        var launcherBecomesAvailable = false;
        var backendStartCount = 0;
        var childIds = new List<int>();
        ProcessStartInfo? backendStartInfo = null;
        var checker = new RuntimePrerequisiteChecker(
            () => new Version(10, 0, 7),
            (executable, arguments, _) =>
            {
                if (executable == "python")
                    return Task.FromResult<string?>("Python 3.10.11 " + probeNoise);
                if (executable == "py" && arguments.SequenceEqual(new[] { "-3.11", "--version" }))
                    return Task.FromResult<string?>(launcherBecomesAvailable ? "Python 3.11.9" : probeNoise);
                return Task.FromResult<string?>(null);
            });
        var host = new LocalBackendHost(
            startInfo =>
            {
                backendStartCount++;
                backendStartInfo = startInfo;
                var childStartInfo = new ProcessStartInfo(TestExecutable)
                {
                    WorkingDirectory = temporaryDirectory,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardInput = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true
                };
                childStartInfo.ArgumentList.Add("chat");
                childStartInfo.ArgumentList.Add("--model");
                childStartInfo.ArgumentList.Add("slow-model");
                var child = Process.Start(childStartInfo)
                    ?? throw new InvalidOperationException("The isolated process double did not start.");
                childIds.Add(child.Id);
                child.StandardInput.Close();
                return child;
            },
            (_, token) =>
            {
                token.ThrowIfCancellationRequested();
                return Task.FromResult(true);
            },
            checker);

        try
        {
            Environment.SetEnvironmentVariable("BRUME_OS_DATA_DIR", dataDirectory);
            InvalidOperationException? failure = null;
            try
            {
                await host.StartOrReuseAsync();
            }
            catch (InvalidOperationException error)
            {
                failure = error;
            }

            Check(failure is not null &&
                failure.Message.Contains("Python 3.11", StringComparison.Ordinal) &&
                failure.Message.Contains("3.10.11", StringComparison.Ordinal),
                "A missing compatible Python runtime needs an actionable version diagnostic.");
            Check(!failure!.Message.Contains(probeNoise, StringComparison.Ordinal),
                "Raw interpreter output must not be copied into diagnostics.");
            Check(backendStartCount == 0 && File.ReadAllText(userDataPath) == userData,
                "A failed prerequisite check must not start a child or change user data.");

            launcherBecomesAvailable = true;
            var endpoint = await host.StartOrReuseAsync();
            host.Dispose();

            Check(endpoint.IsLoopback && backendStartCount == 1,
                "Startup must recover after a compatible interpreter becomes available.");
            Check(backendStartInfo?.FileName == "py" &&
                backendStartInfo.ArgumentList.SequenceEqual(new[] { "-3.11", "-m", "src.server" }),
                "The backend must use the same validated Python launcher and version.");
            Check(childIds.Count == 1 && HasExited(childIds[0]),
                "Disposing the host must stop the isolated backend child.");
            Check(File.ReadAllText(userDataPath) == userData,
                "A failed startup and retry must preserve existing user data.");
        }
        finally
        {
            host.Dispose();
            foreach (var childId in childIds)
                StopIsolatedChild(childId);
            Environment.SetEnvironmentVariable("BRUME_OS_DATA_DIR", previousDataDirectory);
        }
    }

    private static string TestExecutable =>
        Path.ChangeExtension(typeof(DependencyPrerequisiteTests).Assembly.Location, ".exe");

    private static bool HasExited(int processId)
    {
        try
        {
            using var process = Process.GetProcessById(processId);
            return process.HasExited;
        }
        catch (ArgumentException)
        {
            return true;
        }
    }

    private static void StopIsolatedChild(int processId)
    {
        try
        {
            using var process = Process.GetProcessById(processId);
            if (!process.HasExited) process.Kill(entireProcessTree: true);
            process.WaitForExit(3000);
        }
        catch (ArgumentException)
        {
            // The isolated child already exited.
        }
        catch (InvalidOperationException)
        {
            // The isolated child exited during cleanup.
        }
        catch (System.ComponentModel.Win32Exception)
        {
            // The isolated child exited during cleanup.
        }
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
