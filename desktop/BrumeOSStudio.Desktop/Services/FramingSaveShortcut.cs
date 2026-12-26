using System.Windows.Input;

namespace BrumeOSStudio.Desktop.Services;

public static class FramingSaveShortcut
{
    public static bool Matches(Key key, ModifierKeys modifiers) =>
        key == Key.S && modifiers == ModifierKeys.Control;
}
