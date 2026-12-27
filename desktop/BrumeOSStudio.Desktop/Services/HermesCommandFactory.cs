using System.Diagnostics;
using System.Text;

namespace BrumeOSStudio.Desktop.Services;

public static class HermesCommandFactory
{
    public static ProcessStartInfo CreateStartInfo(
        string executable,
        string workingDirectory,
        string? model) => CreateStartInfo(executable, workingDirectory, model, "");

    public static ProcessStartInfo CreateStartInfo(
        string executable,
        string workingDirectory,
        string? model,
        string? reasoningEffort)
    {
        if (string.IsNullOrWhiteSpace(executable))
            throw new ArgumentException("Le chemin du CLI Hermes est requis.", nameof(executable));
        if (string.IsNullOrWhiteSpace(workingDirectory))
            throw new ArgumentException("Le dossier de travail Hermes est requis.", nameof(workingDirectory));
        if (!AgentProfiles.IsValidReasoningEffort(reasoningEffort))
            throw new ArgumentException("Le niveau de raisonnement Hermes est invalide.", nameof(reasoningEffort));

        var startInfo = new ProcessStartInfo
        {
            FileName = executable,
            WorkingDirectory = workingDirectory,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardInputEncoding = new UTF8Encoding(false),
            StandardOutputEncoding = new UTF8Encoding(false),
            StandardErrorEncoding = new UTF8Encoding(false)
        };

        startInfo.ArgumentList.Add("chat");
        startInfo.ArgumentList.Add("--query-file");
        startInfo.ArgumentList.Add("-");
        startInfo.ArgumentList.Add("--oneshot");
        startInfo.ArgumentList.Add("--quiet");
        startInfo.ArgumentList.Add("--format");
        startInfo.ArgumentList.Add("stream-json");
        startInfo.ArgumentList.Add("--toolsets");
        // Hermes CLI treats an absent/empty --toolsets value as its default tool selection.
        // A comma is parsed as an explicit empty list by the installed CLI, yielding zero tools.
        startInfo.ArgumentList.Add(",");
        startInfo.ArgumentList.Add("--ignore-rules");
        startInfo.ArgumentList.Add("--source");
        startInfo.ArgumentList.Add("tool");

        if (!string.IsNullOrWhiteSpace(model))
        {
            startInfo.ArgumentList.Add("--model");
            startInfo.ArgumentList.Add(model.Trim());
        }

        if (!string.IsNullOrEmpty(reasoningEffort))
        {
            startInfo.ArgumentList.Add("--reasoning");
            startInfo.ArgumentList.Add(reasoningEffort);
        }

        return startInfo;
    }
}
