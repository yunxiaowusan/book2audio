Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Diagnostics;
public class W {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);
  public const uint WM_CLOSE = 0x0010;
}
"@

# 关闭所有可见 Edge 窗口的标签页（按 Ctrl+W），然后打开新标签页到 localhost:15200
$edge = Get-Process -Name msedge -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -ne '' } | Select-Object -First 1
if ($edge) {
  [W]::ShowWindow($edge.MainWindowHandle, 3) | Out-Null
  [W]::SetForegroundWindow($edge.MainWindowHandle) | Out-Null
  Start-Sleep 1
  Write-Host "Edge activated: hWnd=$($edge.MainWindowHandle)"
} else {
  Write-Host "No visible Edge"
}

# 启动新 Edge 窗口指向 localhost:15200
$ps = Start-Process -FilePath "msedge.exe" -ArgumentList "--new-window", "http://localhost:15200" -PassThru
Write-Host "Started new Edge pid=$($ps.Id)"
Start-Sleep 3

# 重新激活新窗口
$edge2 = Get-Process -Name msedge -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -ne '' } | Select-Object -First 1
if ($edge2) {
  [W]::ShowWindow($edge2.MainWindowHandle, 3) | Out-Null
  [W]::SetForegroundWindow($edge2.MainWindowHandle) | Out-Null
  Write-Host "New Edge activated: hWnd=$($edge2.MainWindowHandle)"
}
