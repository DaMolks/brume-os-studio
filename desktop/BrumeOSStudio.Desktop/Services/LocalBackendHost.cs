using System.Diagnostics;
using System.IO;
using System.Net;
using System.Net.Http;
using System.Net.Sockets;

namespace BrumeOSStudio.Desktop.Services;

public sealed class LocalBackendHost : IDisposable
{
    private readonly HttpClient _probe = new() { Timeout = TimeSpan.FromMilliseconds(800) };
    private readonly Func<ProcessStartInfo, Process?> _processStarter;
    private readonly Func<Uri, CancellationToken, Task<bool>>? _healthProbe;
    private readonly RuntimePrerequisiteChecker? _prerequisiteChecker;
    private readonly object _lifecycleLock = new();
    private readonly SemaphoreSlim _startLock = new(1, 1);
    private readonly CancellationTokenSource _shutdown = new();
    private Process? _ownedProcess;
    private Uri? _ownedEndpoint;
    private bool _disposed;

    public LocalBackendHost()
        : this(static startInfo => Process.Start(startInfo), null, new RuntimePrerequisiteChecker()) { }

    public LocalBackendHost(
        Func<ProcessStartInfo, Process?> processStarter,
        Func<Uri, CancellationToken, Task<bool>>? healthProbe = null,
        RuntimePrerequisiteChecker? prerequisiteChecker = null)
    {
        ArgumentNullException.ThrowIfNull(processStarter);
        _processStarter = processStarter;
        _healthProbe = healthProbe;
        _prerequisiteChecker = prerequisiteChecker;
    }

    public async Task<Uri> StartOrReuseAsync(CancellationToken cancellationToken = default)
    {
        CancellationTokenSource startupCancellation;
        lock (_lifecycleLock)
        {
            ObjectDisposedException.ThrowIf(_disposed, this);
            startupCancellation = CancellationTokenSource.CreateLinkedTokenSource(
                cancellationToken, _shutdown.Token);
        }

        using (startupCancellation)
        {
            var startupToken = startupCancellation.Token;
            await _startLock.WaitAsync(startupToken);
            try
            {
                startupToken.ThrowIfCancellationRequested();
                lock (_lifecycleLock)
                {
                    if (_disposed)
                        throw new OperationCanceledException(startupToken);
                    if (_ownedProcess is { } ownedProcess)
                    {
                        if (!ownedProcess.HasExited && _ownedEndpoint is not null)
                            return _ownedEndpoint;

                        _ownedProcess = null;
                        _ownedEndpoint = null;
                        StopProcess(ownedProcess);
                    }
                }

                var python = _prerequisiteChecker is null
                    ? new PythonRuntimeSelection("python", Array.Empty<string>())
                    : await _prerequisiteChecker.CheckAsync(startupToken);

                var existing = new Uri("http://127.0.0.1:8765/");
                var storage = Environment.GetEnvironmentVariable("BRUME_OS_DATA_DIR");
                if (string.IsNullOrWhiteSpace(storage) && await IsHealthyAsync(existing, startupToken))
                {
                    startupToken.ThrowIfCancellationRequested();
                    return existing;
                }
                startupToken.ThrowIfCancellationRequested();

                var repositoryRoot = FindRepositoryRoot();
                var port = FindFreePort();
                var dataDirectory = !string.IsNullOrWhiteSpace(storage) ? storage : Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "BrumeOSStudio");
                Directory.CreateDirectory(dataDirectory);

                var endpoint = new Uri($"http://127.0.0.1:{port}/");
                var child = StartOwnedProcess(
                    repositoryRoot, port, dataDirectory, endpoint, python, startupToken);
                var deadline = DateTime.UtcNow.AddSeconds(12);
                var ready = false;
                try
                {
                    while (DateTime.UtcNow < deadline)
                    {
                        startupToken.ThrowIfCancellationRequested();
                        EnsureOwnedProcessRunning(child, startupToken);
                        if (await IsHealthyAsync(endpoint, startupToken))
                        {
                            startupToken.ThrowIfCancellationRequested();
                            EnsureOwnedProcessRunning(child, startupToken);
                            ready = true;
                            return endpoint;
                        }
                        await Task.Delay(150, startupToken);
                    }
                    throw new TimeoutException("Le service local n’a pas répondu dans les 12 secondes.");
                }
                finally
                {
                    if (!ready) StopOwnedProcess(child);
                }
            }
            finally
            {
                _startLock.Release();
            }
        }
    }

    private Process StartOwnedProcess(
        string repositoryRoot,
        int port,
        string dataDirectory,
        Uri endpoint,
        PythonRuntimeSelection python,
        CancellationToken cancellationToken)
    {
        lock (_lifecycleLock)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (_disposed)
                throw new OperationCanceledException(cancellationToken);

            var info = CreateStartInfo(python, repositoryRoot, port, dataDirectory);
            Process? process;
            try
            {
                process = _processStarter(info);
            }
            catch (System.ComponentModel.Win32Exception)
            {
                throw new InvalidOperationException(
                    "L’interpréteur Python détecté n’a pas pu être lancé. Vérifie Python 3.11 ou ultérieur, puis relance.");
            }

            if (process is null)
                throw new InvalidOperationException("Le service local Python n’a pas pu démarrer.");

            _ownedProcess = process;
            _ownedEndpoint = endpoint;
            return process;
        }
    }

    private void EnsureOwnedProcessRunning(Process process, CancellationToken cancellationToken)
    {
        lock (_lifecycleLock)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (_disposed || !ReferenceEquals(_ownedProcess, process))
                throw new OperationCanceledException(cancellationToken);
            if (process.HasExited)
                throw new InvalidOperationException("Le service local s’est arrêté avant de devenir disponible.");
        }
    }

    private async Task<bool> IsHealthyAsync(Uri address, CancellationToken cancellationToken)
    {
        if (_healthProbe is not null)
            return await _healthProbe(address, cancellationToken);

        try
        {
            using var response = await _probe.GetAsync(new Uri(address, "api/health"), cancellationToken);
            return response.IsSuccessStatusCode;
        }
        catch (HttpRequestException)
        {
            return false;
        }
        catch (TaskCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            return false;
        }
    }

    private static ProcessStartInfo CreateStartInfo(
        PythonRuntimeSelection python, string repositoryRoot, int port, string dataDirectory)
    {
        var info = new ProcessStartInfo
        {
            FileName = python.Executable,
            WorkingDirectory = repositoryRoot,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        foreach (var argument in python.PrefixArguments)
            info.ArgumentList.Add(argument);
        info.ArgumentList.Add("-m");
        info.ArgumentList.Add("src.server");
        info.Environment["BRUME_OS_PORT"] = port.ToString();
        info.Environment["BRUME_OS_DATA_DIR"] = dataDirectory;
        info.Environment["PYTHONUNBUFFERED"] = "1";
        return info;
    }

    private static string FindRepositoryRoot()
    {
        foreach (var start in new[] { Environment.CurrentDirectory, AppContext.BaseDirectory })
        {
            var current = new DirectoryInfo(start);
            while (current is not null)
            {
                if (File.Exists(Path.Combine(current.FullName, "src", "server.py")))
                    return current.FullName;
                current = current.Parent;
            }
        }
        throw new DirectoryNotFoundException(
            "Sources de développement introuvables. Lance l’application depuis le dépôt Brume OS Studio.");
    }

    private static int FindFreePort()
    {
        using var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        return ((IPEndPoint)listener.LocalEndpoint).Port;
    }

    private void StopOwnedProcess(Process process)
    {
        lock (_lifecycleLock)
        {
            if (!ReferenceEquals(_ownedProcess, process))
                return;
            _ownedProcess = null;
            _ownedEndpoint = null;
            StopProcess(process);
        }
    }

    private static void StopProcess(Process process)
    {
        try
        {
            if (!process.HasExited)
                process.Kill(entireProcessTree: true);
            process.WaitForExit(3000);
        }
        catch (InvalidOperationException)
        {
            // Process already exited during shutdown.
        }
        catch (System.ComponentModel.Win32Exception)
        {
            // The process may have exited between the state check and Kill.
        }
        finally
        {
            process.Dispose();
        }
    }

    public void Dispose()
    {
        Process? process;
        lock (_lifecycleLock)
        {
            if (_disposed)
                return;
            _disposed = true;
            process = _ownedProcess;
            _ownedProcess = null;
            _ownedEndpoint = null;
        }

        try
        {
            _shutdown.Cancel();
        }
        finally
        {
            if (process is not null)
                StopProcess(process);
            _probe.Dispose();
            _shutdown.Dispose();
        }
    }
}