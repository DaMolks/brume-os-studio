using BrumeOSStudio.Desktop.Models;

namespace BrumeOSStudio.Desktop.Services;

public static class FramingDraftSaveMerger
{
    public static void ApplyMetadataInPlace(FramingDraftDto current, FramingDraftDto saved)
    {
        ArgumentNullException.ThrowIfNull(current);
        ArgumentNullException.ThrowIfNull(saved);
        current.Revision = saved.Revision;
        current.Step = saved.Step;
        current.ValidatedAt = saved.ValidatedAt;
    }
}
