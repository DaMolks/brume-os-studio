using System.ComponentModel;
using System.Diagnostics;

namespace BrumeOSStudio.Desktop.Services;

public sealed class HermesTextProvider(string executable, string workingDirectory, string? model)
{
    public async Task<string> CompleteAsync(string prompt, CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(prompt);
        using var process = new Process
        {
            StartInfo = HermesCommandFactory.CreateStartInfo(executable, workingDirectory, model)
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

        using var stopProcess = cancellationToken.Register(static state =>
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

        var outputTask = process.StandardOutput.ReadToEndAsync(cancellationToken);
        var errorTask = process.StandardError.ReadToEndAsync(cancellationToken);
        try
        {
            await process.StandardInput.WriteAsync(prompt.AsMemory(), cancellationToken);
            await process.StandardInput.FlushAsync(cancellationToken);
            process.StandardInput.Close();
            await process.WaitForExitAsync(cancellationToken);
        }
        catch (OperationCanceledException)
        {
            throw;
        }

        var output = await outputTask;
        _ = await errorTask;
        if (process.ExitCode != 0)
            throw new InvalidOperationException($"Hermes a terminé avec le code {process.ExitCode}; vérifie le fournisseur et le modèle dans Hermes.");
        return HermesStreamJson.ReadResult(output);
    }
}
