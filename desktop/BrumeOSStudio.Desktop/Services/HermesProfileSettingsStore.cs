using System.IO;
using System.Text;

namespace BrumeOSStudio.Desktop.Services;

public sealed class HermesProfileSettingsStore
{
    private const string FileName = "hermes-agent-profiles.json";
    private readonly string _directory;

    public HermesProfileSettingsStore(string directory)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(directory);
        _directory = Path.GetFullPath(directory);
    }

    public List<AgentProfile> Load()
    {
        var path = Path.Combine(_directory, FileName);
        return File.Exists(path)
            ? AgentProfiles.Parse(File.ReadAllText(path, Encoding.UTF8))
            : AgentProfiles.Defaults();
    }

    public void Save(List<AgentProfile> profiles)
    {
        var json = AgentProfiles.Serialize(profiles);
        Directory.CreateDirectory(_directory);
        var path = Path.Combine(_directory, FileName);
        var temporaryPath = Path.Combine(_directory, $".{FileName}.{Guid.NewGuid():N}.tmp");
        try
        {
            File.WriteAllText(temporaryPath, json, new UTF8Encoding(false));
            File.Move(temporaryPath, path, overwrite: true);
        }
        finally
        {
            if (File.Exists(temporaryPath)) File.Delete(temporaryPath);
        }
    }
}
