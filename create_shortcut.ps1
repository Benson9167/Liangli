$ErrorActionPreference = "Stop"
$AppDir = $PSScriptRoot
$Desktop = [Environment]::GetFolderPath("Desktop")
$LnkPath = Join-Path $Desktop "量力.lnk"
$VbsPath = Join-Path $AppDir "start_liangli.vbs"
$IcoPath = Join-Path $AppDir "liangli.ico"

$ws = New-Object -ComObject WScript.Shell
$s = $ws.CreateShortcut($LnkPath)
$s.TargetPath = "$env:SystemRoot\System32\wscript.exe"
$s.Arguments = "`"$VbsPath`""
$s.WorkingDirectory = $AppDir
if (Test-Path $IcoPath) {
    $s.IconLocation = "$IcoPath,0"
}
$s.Description = "量力 (Liangli) · 防过载个人待办工作台"
$s.Save()

Write-Host "已生成桌面快捷方式：$LnkPath"
