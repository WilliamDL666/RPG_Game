# Saves a screenshot of the running game window (works even when the window is behind others).
#   powershell -File Scripts/test/cap.ps1 -Out E:/RPG/Saved/Shots/shot.png
param([string]$Out)
Add-Type -TypeDefinition @'
using System; using System.Drawing; using System.Runtime.InteropServices;
public class WinCapX {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint f);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  public static void Save(IntPtr h, string path) {
    RECT r; GetWindowRect(h, out r);
    var bmp = new Bitmap(r.R - r.L, r.B - r.T);
    using (var g = Graphics.FromImage(bmp)) { var dc = g.GetHdc(); PrintWindow(h, dc, 2); g.ReleaseHdc(dc); }
    bmp.Save(path, System.Drawing.Imaging.ImageFormat.Png);
  }
}
'@ -ReferencedAssemblies System.Drawing
$p = Get-Process UnrealEditor -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if ($p) { [WinCapX]::Save($p.MainWindowHandle, $Out) } else { Write-Output "no game window" }
