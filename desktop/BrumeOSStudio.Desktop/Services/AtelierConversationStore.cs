using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using BrumeOSStudio.Desktop.Models;

namespace BrumeOSStudio.Desktop.Services;

public sealed class AtelierConversationStore
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        WriteIndented = true
    };

    private readonly string _directory;
    private readonly object _gate = new();

    public AtelierConversationStore(string? directory = null)
    {
        _directory = directory ?? (Environment.GetEnvironmentVariable("BRUME_OS_DATA_DIR") is { Length: > 0 } custom
            ? Path.Combine(custom, "AtelierConversations") : Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "BrumeOSStudio", "AtelierConversations"));
    }

    public IReadOnlyList<AtelierMessage> Load(string projectId)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(projectId);
        var path = PathFor(projectId);
        lock (_gate)
        {
            if (!File.Exists(path)) return [];
            var document = JsonSerializer.Deserialize<ConversationDocument>(File.ReadAllText(path), JsonOptions)
                ?? throw new InvalidDataException("Conversation locale illisible.");
            if (!string.Equals(document.ProjectId, projectId, StringComparison.Ordinal))
                throw new InvalidDataException("La conversation locale ne correspond pas au projet.");
            return document.Messages ?? [];
        }
    }

    public void Save(string projectId, IReadOnlyCollection<AtelierMessage> messages)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(projectId);
        ArgumentNullException.ThrowIfNull(messages);
        if (messages.Any(message => message.Role is not ("user" or "assistant") || message.Text is null))
            throw new ArgumentException("La conversation contient un message invalide.", nameof(messages));

        var path = PathFor(projectId);
        var temporaryPath = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        var payload = JsonSerializer.Serialize(new ConversationDocument
        {
            ProjectId = projectId,
            Messages = messages.ToList()
        }, JsonOptions);

        lock (_gate)
        {
            Directory.CreateDirectory(_directory);
            try
            {
                File.WriteAllText(temporaryPath, payload, new UTF8Encoding(false));
                File.Move(temporaryPath, path, overwrite: true);
            }
            finally
            {
                if (File.Exists(temporaryPath)) File.Delete(temporaryPath);
            }
        }
    }

    private string PathFor(string projectId)
    {
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(projectId)));
        return Path.Combine(_directory, hash + ".json");
    }

    private sealed class ConversationDocument
    {
        [JsonPropertyName("project_id")] public string ProjectId { get; set; } = "";
        [JsonPropertyName("messages")] public List<AtelierMessage>? Messages { get; set; } = [];
    }
}