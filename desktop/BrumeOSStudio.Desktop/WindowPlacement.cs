using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;

namespace BrumeOSStudio.Desktop;

public partial class MainWindow
{
    [StructLayout(LayoutKind.Sequential)] private struct PixelPoint { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] private struct RectPx { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)] private struct MonitorInfo
    {
        public int Size;
        public RectPx Monitor, Work;
        public uint Flags;
    }
    [DllImport("user32")] private static extern bool GetCursorPos(out PixelPoint point);
    [DllImport("user32")] private static extern IntPtr MonitorFromPoint(PixelPoint point, uint flags);
    [DllImport("user32", EntryPoint = "GetMonitorInfoW")] private static extern bool GetMonitorInfo(IntPtr monitor, ref MonitorInfo info);
    [DllImport("user32")] private static extern bool SetWindowPos(IntPtr hwnd, IntPtr after, int x, int y, int width, int height, uint flags);
    [DllImport("dwmapi")] private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attribute, ref int value, int size);

    private void Minimize_Click(object sender, RoutedEventArgs e) => SystemCommands.MinimizeWindow(this);
    private void Close_Click(object sender, RoutedEventArgs e) => SystemCommands.CloseWindow(this);

    private void Maximize_Click(object sender, RoutedEventArgs e)
    {
        if (WindowState == WindowState.Maximized) SystemCommands.RestoreWindow(this);
        else SystemCommands.MaximizeWindow(this);
    }

    protected override void OnSourceInitialized(EventArgs e)
    {
        base.OnSourceInitialized(e);
        var handle = new WindowInteropHelper(this).Handle;
        int dark = 1;
        DwmSetWindowAttribute(handle, 20, ref dark, sizeof(int));
        // DWMWA_WINDOW_CORNER_PREFERENCE : Windows conserve les zones de redimensionnement.
        int rounded = 2; // DWMWCP_ROUND
        DwmSetWindowAttribute(handle, 33, ref rounded, sizeof(int));
        GetCursorPos(out var cursor);
        var info = new MonitorInfo { Size = Marshal.SizeOf<MonitorInfo>() };
        if (!GetMonitorInfo(MonitorFromPoint(cursor, 2), ref info)) return;
        var area = info.Work;
        int w = area.Right - area.Left, h = area.Bottom - area.Top;
        int width = (int)Math.Round(w * .8), height = (int)Math.Round(h * .8);
        int x = area.Left + (w - width) / 2, y = area.Top + (h - height) / 2;
        // Le changement de moniteur peut provoquer un WM_DPICHANGED synchrone.
        SetWindowPos(handle, IntPtr.Zero, x, y, width, height, 0x14);
        SetWindowPos(handle, IntPtr.Zero, x, y, width, height, 0x14);
    }
}