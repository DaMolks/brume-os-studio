using System.IO;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

namespace BrumeOSStudio.Desktop;

public partial class MainWindow
{
    // Uniquement compilé dans la variante de recette. PrintWindow est noir sur bureau non actif.
    private void StartPrivateCapture()
    {
        var path = Environment.GetEnvironmentVariable("BRUME_OS_DATA_DIR");
        if (string.IsNullOrEmpty(path)) return;
        var request = Path.Combine(path, "capture.request");
        var timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(100) };
        timer.Tick += (_, _) =>
        {
            if (!File.Exists(request) || Content is not FrameworkElement el || el.ActualWidth <= 0) return;
            File.Delete(request);
            el.UpdateLayout();
            var dpi = VisualTreeHelper.GetDpi(el);
            var bitmap = new RenderTargetBitmap((int)Math.Ceiling(el.ActualWidth * dpi.DpiScaleX),
                (int)Math.Ceiling(el.ActualHeight * dpi.DpiScaleY), dpi.PixelsPerInchX, dpi.PixelsPerInchY, PixelFormats.Pbgra32);
            var visual = new DrawingVisual();
            using (var ctx = visual.RenderOpen())
            {
                var box = new Rect(el.RenderSize);
                ctx.DrawRectangle(Background, null, box);
                ctx.DrawRectangle(new VisualBrush(el) { ViewboxUnits = BrushMappingMode.Absolute, Viewbox = box }, null, box);
            }
            bitmap.Render(visual);
            var png = new PngBitmapEncoder();
            png.Frames.Add(BitmapFrame.Create(bitmap));
            var temp = Path.Combine(path, "frame.tmp");
            using (var stream = File.Create(temp)) png.Save(stream);
            File.Move(temp, Path.Combine(path, "frame.png"), true);
        };
        timer.Start();
    }
}
