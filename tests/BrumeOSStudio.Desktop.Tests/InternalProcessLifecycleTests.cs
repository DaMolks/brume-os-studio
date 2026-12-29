using System.Diagnostics;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class InternalProcessLifecycleTests
{
    public static async Task BackendCancellationReapsChildAndRetryPreservesData()
    {
        var temporaryDirectory = CreateTemporaryDirectory();
        var dataDirectory = Path.Combine(temporaryDirectory, "user-data");
        Directory.CreateDirectory(dataDirectory);
        var userDataPath = Path.Combine(dataDirectory, "user-data.txt");
        const string userData = "données utilisateur à conserver";
        File.WriteAllText(userDataPath, userData);

        var previousDataDirectory = Environment.GetEnvironmentVariable("BRUME_OS_DATA_DIR");
        var childIds = new List<int>();
        var startCount = 0;
        LocalBackendHost? host = null;
        try
        {
            Environment.SetEnvironmentVariable("BRUME_OS_DATA_DIR", dataDirectory);
            host = new LocalBackendHost(StartIsolatedChild, (_, token) =>
            {
                token.ThrowIfCancellationRequested();
                return Task.FromResult(Volatile.Read(ref startCount) > 1);
            });

            using var cancellation = new CancellationTokenSource(TimeSpan.FromMilliseconds(350));
            var cancelled = false;
            try
            {
                await host.StartOrReuseAsync(cancellation.Token);
            }
            catch (OperationCanceledException) when (cancellation.IsCancellationRequested)
            {
                cancelled = true;
            }

            var firstChildStopped = childIds.Count > 0 && WaitForExit(childIds[0], TimeSpan.FromSeconds(2));
            var endpoint = await host.StartOrReuseAsync();
            host.Dispose();
            var allChildrenStopped = childIds.All(id => WaitForExit(id, TimeSpan.FromSeconds(2)));

            Check(cancelled, "Cancelling backend readiness must preserve caller cancellation.");
            Check(firstChildStopped, "A cancelled backend startup must reap the child it started.");
            Check(startCount == 2 && endpoint.IsLoopback,
                "A failed startup must be recoverable through a fresh isolated child.");
            Check(allChildrenStopped, "Disposing the host must stop its owned child without leaving a process behind.");
            Check(File.ReadAllText(userDataPath) == userData,
                "Startup failure and retry must preserve existing user data in the isolated directory.");
        }
        finally
        {
            host?.Dispose();
            foreach (var childId in childIds)
                StopIsolatedChild(childId);
            Environment.SetEnvironmentVariable("BRUME_OS_DATA_DIR", previousDataDirectory);
        }

        Process StartIsolatedChild(ProcessStartInfo _)
        {
            var startInfo = new ProcessStartInfo(TestExecutable)
            {
                WorkingDirectory = temporaryDirectory,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardInput = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true
            };
            startInfo.ArgumentList.Add("chat");
            startInfo.ArgumentList.Add("--model");
            startInfo.ArgumentList.Add("slow-model");
            var child = Process.Start(startInfo)
                ?? throw new InvalidOperationException("The isolated process double did not start.");
            childIds.Add(child.Id);
            child.StandardInput.Close();
            Interlocked.Increment(ref startCount);
            return child;
        }
    }

    public static async Task HermesTimeoutIsRecoverableWithoutExposingPromptOrLosingData()
    {
        var temporaryDirectory = CreateTemporaryDirectory();
        var userDataPath = Path.Combine(temporaryDirectory, "user-data.txt");
        const string userData = "données utilisateur persistées";
        const string privatePromptMarker = "prompt-test-marker-7319";
        File.WriteAllText(userDataPath, userData);

        var provider = new HermesTextProvider(TestExecutable, temporaryDirectory, null);
        HermesProviderException? failure = null;
        try
        {
            await provider.CompleteAsync(
                privatePromptMarker,
                new AgentModelSettings("slow-model", "", null, 1, []));
        }
        catch (HermesProviderException error) when (error.FailureKind == HermesFailureKind.TimedOut)
        {
            failure = error;
        }

        Check(failure is not null, "The isolated slow child must fail with a typed, recoverable timeout.");
        Check(!failure!.Message.Contains(privatePromptMarker, StringComparison.Ordinal),
            "A process failure message must not echo the user's prompt into a diagnostic or log.");

        var response = await provider.CompleteAsync(
            "données conservées après reprise",
            new AgentModelSettings("recovery-model", "", null, 10, []));

        Check(response == "recovery-model|données conservées après reprise",
            "A new request must succeed after the timed-out child is stopped.");
        Check(File.ReadAllText(userDataPath) == userData,
            "A provider failure and retry must leave user data in its temporary working directory unchanged.");
    }

    private static string TestExecutable =>
        Path.ChangeExtension(typeof(InternalProcessLifecycleTests).Assembly.Location, ".exe");

    private static string CreateTemporaryDirectory()
    {
        var scratch = Environment.GetEnvironmentVariable("TMPDIR") ?? Path.GetTempPath();
        var directory = Path.Combine(scratch, "brume-process-lifecycle-tests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        return directory;
    }

    private static bool WaitForExit(int processId, TimeSpan timeout)
    {
        var timer = Stopwatch.StartNew();
        do
        {
            if (HasExited(processId)) return true;
            Thread.Sleep(25);
        } while (timer.Elapsed < timeout);
        return HasExited(processId);
    }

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
