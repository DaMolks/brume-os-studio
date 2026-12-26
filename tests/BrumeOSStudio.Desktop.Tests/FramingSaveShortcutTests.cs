using System.Windows.Input;
using BrumeOSStudio.Desktop.Services;

namespace BrumeOSStudio.Desktop.Tests;

internal static class FramingSaveShortcutTests
{
    public static void MatchesOnlyCtrlS()
    {
        Check(FramingSaveShortcut.Matches(Key.S, ModifierKeys.Control), "Ctrl+S must request a framing save.");
        Check(!FramingSaveShortcut.Matches(Key.S, ModifierKeys.None), "Plain S must remain text input.");
        Check(!FramingSaveShortcut.Matches(Key.S, ModifierKeys.Alt), "Alt+S must not save.");
        Check(!FramingSaveShortcut.Matches(Key.S, ModifierKeys.Control | ModifierKeys.Shift),
            "Ctrl+Shift+S must not be interpreted as Ctrl+S.");
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
