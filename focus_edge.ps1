Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class W {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
  [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr hWnd, int X, int Y, int nWidth, int nHeight, bool bRepaint);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
}
"@

$edge = Get-Process -Name msedge -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -ne '' } | Select-Object -First 1
if ($edge) {
  Write-Host "Found Edge window: hWnd=$($edge.MainWindowHandle) Title=$($edge.MainWindowTitle)"
  [W]::ShowWindow($edge.MainWindowHandle, 3) | Out-Null  # SW_MAXIMIZE
  [W]::MoveWindow($edge.MainWindowHandle, 0, 0, 1600, 1000, $true) | Out-Null
  [W]::SetForegroundWindow($edge.MainWindowHandle) | Out-Null
  Write-Host "Activated"
} else {
  Write-Host "No visible Edge window"
  Get-Process -Name msedge -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle, MainWindowHandle | Format-Table -AutoSize
}
