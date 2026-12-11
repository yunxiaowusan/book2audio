Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class W {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
  [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr hWnd, int X, int Y, int nWidth, int nHeight, bool bRepaint);
}
"@

# hWnd 131626 = localhost:15200 page
$hwnd = [IntPtr]131626
[W]::ShowWindow($hwnd, 3) | Out-Null   # SW_MAXIMIZE
[W]::MoveWindow($hwnd, 0, 0, 1920, 1200, $true) | Out-Null
[W]::SetForegroundWindow($hwnd) | Out-Null
Write-Host "Activated hwnd=131626 (Edge on localhost:15200)"
