using BrumeOSStudio.Desktop.Models;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class AtelierConversationStoreTests
{
    public static void PersistsConversationsSeparatelyPerProject()
    {
        var scratch = Environment.GetEnvironmentVariable("TMPDIR") ?? Path.GetTempPath();
        var directory = Path.Combine(scratch, "brume-atelier-tests", Guid.NewGuid().ToString("N"));
        try
        {
            var store = new AtelierConversationStore(directory);
            var messages = new[]
            {
                new AtelierMessage("user", "Décris le projet", DateTimeOffset.UtcNow),
                new AtelierMessage("assistant", "Commençons par son intention.", DateTimeOffset.UtcNow)
            };

            store.Save("project-a", messages);
            var reloaded = store.Load("project-a");
            var otherProject = store.Load("project-b");

            Check(reloaded.Count == 2, "Both messages must be restored for the same project.");
            Check(reloaded[0].Role == "user" && reloaded[0].Text == "Décris le projet",
                "Message role and text must survive persistence.");
            Check(reloaded[1].Role == "assistant" && reloaded[1].Text == "Commençons par son intention.",
                "Assistant replies must survive persistence.");
            Check(otherProject.Count == 0, "A project must never read another project's conversation.");
        }
        finally
        {
            if (Directory.Exists(directory)) Directory.Delete(directory, recursive: true);
        }
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
