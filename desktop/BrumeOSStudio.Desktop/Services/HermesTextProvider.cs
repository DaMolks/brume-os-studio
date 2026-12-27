using System.ComponentModel;
using System.Diagnostics;

namespace BrumeOSStudio.Desktop.Services;

public sealed class HermesTextProvider(string executable, string workingDirectory, string? model)
{
    public async Task<string> CompleteAsync(string prompt, CancellationToken cancellationToken = default)
        => (await CompleteWithUsageAsync(prompt,
            new AgentModelSettings(model ?? "", "", null, 180, Array.Empty<string>()), cancellationToken)).Text;

    public async Task<string> CompleteAsync(
        string prompt,
        AgentModelSettings settings,
        CancellationToken cancellationToken = default) =>
        (await CompleteWithUsageAsync(prompt, settings, cancellationToken)).Text;

    public async Task<HermesProviderResult> CompleteWithUsageAsync(
        string prompt,
        CancellationToken cancellationToken = default) =>
        await CompleteWithUsageAsync(prompt,
            new AgentModelSettings(model ?? "", "", null, 180, Array.Empty<string>()), cancellationToken);

    public async Task<HermesProviderResult> CompleteWithUsageAsync(
        string prompt,
        AgentModelSettings settings,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(prompt);
        ArgumentNullException.ThrowIfNull(settings);
        if (settings.TimeoutSeconds is < 1 or > 3600)
            throw new ArgumentOutOfRangeException(nameof(settings), "Le délai Hermes doit être compris entre 1 et 3600 secondes.");
        if (!AgentProfiles.IsValidReasoningEffort(settings.ReasoningEffort))
            throw new ArgumentException("Le niveau de raisonnement Hermes est invalide.", nameof(settings));

        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(settings.TimeoutSeconds));
        using var request = CancellationTokenSource.CreateLinkedTokenSource(timeout.Token, cancellationToken);
        using var process = new Process
        {
            StartInfo = HermesCommandFactory.CreateStartInfo(
                executable, workingDirectory, settings.Model, settings.ReasoningEffort)
        };

        try
        {
            if (!process.Start())
                throw new InvalidOperationException("Le processus Hermes n’a pas démarré.");
        }
        catch (Win32Exception error)
        {
            throw new InvalidOperationException("Le CLI Hermes est introuvable ou ne peut pas démarrer.", error);
        }

        using var stopProcess = request.Token.Register(static state =>
        {
            var running = (Process)state!;
            try
            {
                if (!running.HasExited) running.Kill(entireProcessTree: true);
            }
            catch (InvalidOperationException)
            {
                // The process may exit between the check and Kill.
            }
            catch (Win32Exception)
            {
                // The process may exit while cancellation is being delivered.
            }
        }, process);

        var outputTask = process.StandardOutput.ReadToEndAsync();
        var errorTask = process.StandardError.ReadToEndAsync();
        try
        {
            await process.StandardInput.WriteAsync(prompt.AsMemory(), request.Token);
            await process.StandardInput.FlushAsync(request.Token);
            process.StandardInput.Close();
            await process.WaitForExitAsync(request.Token);
        }
        catch (OperationCanceledException)
        {
            try
            {
                if (!process.HasExited) process.Kill(entireProcessTree: true);
            }
            catch (InvalidOperationException) { }
            catch (Win32Exception) { }

            try { await process.WaitForExitAsync(CancellationToken.None); }
            catch (InvalidOperationException) { }
            _ = await outputTask;
            _ = await errorTask;

            if (timeout.IsCancellationRequested && !cancellationToken.IsCancellationRequested)
                throw new HermesProviderException(HermesFailureKind.TimedOut);
            throw;
        }

        var output = await outputTask;
        var standardError = await errorTask;
        return HermesStreamJson.ReadResponse(output, standardError, process.ExitCode);
    }
}
