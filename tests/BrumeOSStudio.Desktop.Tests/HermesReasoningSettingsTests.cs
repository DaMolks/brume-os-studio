using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class HermesReasoningSettingsTests
{
    public static void ExposesSupportedReasoningOptions()
    {
        var efforts = AgentProfiles.SupportedReasoningEfforts;
        var expected = new[] { "none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra" };
        if (!efforts.SequenceEqual(expected))
            throw new InvalidOperationException("The settings editor choices must match Hermes profile validation.");
        if (!AgentProfiles.IsValidReasoningEffort("") || efforts.Any(effort => !AgentProfiles.IsValidReasoningEffort(effort)))
            throw new InvalidOperationException("Every selectable effort and the Hermes default must be accepted by profile validation.");
    }
}
