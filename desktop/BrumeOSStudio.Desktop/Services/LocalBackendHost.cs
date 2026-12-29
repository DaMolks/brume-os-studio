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
    private Process? _ownedProcess;

    public LocalBackendHost() : this(static startInfo => Process.Start(startInfo)) { }

    public LocalBackendHost(
        Func<ProcessStartInfo, Process?> processStarter,
        Func<Uri, CancellationToken, Task<bool>>? healthProbe = null)
    {
        ArgumentNullException.ThrowIfNull(processStarter);
        _processStarter = processStarter;
        _healthProbe = healthProbe;
    }

    public async Task<Uri> StartOrReuseAsync(CancellationToken cancellationToken = default)
    {
        var existing = new Uri("http://127.0.0.1:8765/");
        var storage = Environment.GetEnvironmentVariable("BRUME_OS_DATA_DIR");
        if (string.IsNullOrWhiteSpace(storage) && await IsHealthyAsync(existing, cancellationToken))
            return existing;

        var repositoryRoot = FindRepositoryRoot();
        var port = FindFreePort();
        var dataDirectory = !string.IsNullOrWhiteSpace(storage) ? storage : Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "BrumeOSStudio");
        Directory.CreateDirectory(dataDirectory);

        var info = CreateStartInfo("python", repositoryRoot, port, dataDirectory);
        try
        {
            _ownedProcess = _processStarter(info);
        }
        catch (System.ComponentModel.Win32Exception)
        {
            info = CreateStartInfo("py", repositoryRoot, port, dataDirectory);
            info.ArgumentList.Insert(0, "-3.11");
            _ownedProcess = _processStarter(info);
        }
        if (_ownedProcess is null)
            throw new InvalidOperationException("Le service local Python n’a pas pu démarrer.");

        var endpoint = new Uri($"http://127.0.0.1:{port}/");
        var deadline = DateTime.UtcNow.AddSeconds(12);
        var ready = false;
        try
        {
            while (DateTime.UtcNow < deadline)
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (_ownedProcess.HasExited)
                    throw new InvalidOperationException("Le service local s’est arrêté avant de devenir disponible.");
                if (await IsHealthyAsync(endpoint, cancellationToken))
                {
                    ready = true;
                    return endpoint;
                }
                await Task.Delay(150, cancellationToken);
            }
            throw new TimeoutException("Le service local n’a pas répondu dans les 12 secondes.");
        }
        finally
        {
            if (!ready) StopOwnedProcess();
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

    private static ProcessStartInfo CreateStartInfo(string executable, string repositoryRoot, int port, string dataDirectory)
    {
        var info = new ProcessStartInfo
        {
            FileName = executable,
            WorkingDirectory = repositoryRoot,
            UseShellExecute = false,
            CreateNoWindow = true
        };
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

    private void StopOwnedProcess()
    {
        if (_ownedProcess is null)
            return;
        try
        {
            if (!_ownedProcess.HasExited)
                _ownedProcess.Kill(entireProcessTree: true);
            _ownedProcess.WaitForExit(3000);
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
            _ownedProcess.Dispose();
            _ownedProcess = null;
        }
    }

    public void Dispose()
    {
        StopOwnedProcess();
        _probe.Dispose();
    }
}