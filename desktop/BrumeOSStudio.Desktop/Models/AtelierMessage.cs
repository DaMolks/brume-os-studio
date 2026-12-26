using System.Text.Json.Serialization;

namespace BrumeOSStudio.Desktop.Models;

public sealed record AtelierMessage(
    [property: JsonPropertyName("role")] string Role,
    [property: JsonPropertyName("text")] string Text,
    [property: JsonPropertyName("created_at")] DateTimeOffset CreatedAt,
    [property: JsonPropertyName("proposal")] FramingProposal? Proposal = null);

public sealed record FramingProposal(
    [property: JsonPropertyName("step")] int Step,
    [property: JsonPropertyName("text")] string Text,
    [property: JsonPropertyName("kind")] string Kind = "proposal",
    [property: JsonPropertyName("previous_text")] string? PreviousText = null,
    [property: JsonPropertyName("previous_kind")] string? PreviousKind = null);

public sealed record AtelierAssistantTurn(
    string Reply,
    FramingProposal? Proposal);
