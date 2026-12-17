param(
    [ValidateSet("app", "browser", "widget")]
    [string]$Mode = "app",
    [int]$Port = $(if ($env:LIANGLI_PORT) { [int]$env:LIANGLI_PORT } else { 18765 })
)

$ErrorActionPreference = "SilentlyContinue"
$AppDir = $PSScriptRoot
$url = "http://127.0.0.1:$Port"
$healthUrl = "$url/api/health"

function Resolve-PythonExe {
    param([string]$Prefer)
    $cmd = Get-Command $Prefer -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $fallback = Get-Command "python.exe" -ErrorAction SilentlyContinue
    if ($fallback) { return $fallback.Source }
    return $Prefer
}

function Test-LiangliReady {
    try {
        $resp = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 1
        return ($resp.StatusCode -eq 200 -and $resp.Content -match '"liangli"')
    } catch {
        return $false
    }
}

$pyw = Resolve-PythonExe -Prefer "pythonw.exe"
$env:LIANGLI_PORT = "$Port"

if (-not (Test-LiangliReady)) {
    Start-Process -FilePath $pyw -ArgumentList @("-X", "utf8", (Join-Path $AppDir "server.py"), "--host", "127.0.0.1", "--port", "$Port") -WorkingDirectory $AppDir -WindowStyle Hidden
    for ($i = 0; $i -lt 25; $i++) {
        Start-Sleep -Milliseconds 160
        if (Test-LiangliReady) { break }
    }
}

if ($Mode -eq "widget") {
    Start-Process -FilePath $pyw -ArgumentList @("-X", "utf8", (Join-Path $AppDir "float_widget.py")) -WorkingDirectory $AppDir -WindowStyle Hidden
    exit 0
}

if ($Mode -eq "app") {
    $edgeCandidates = @(
        "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
    )
    $edge = $edgeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($edge) {
        Start-Process -FilePath $edge -ArgumentList @("--app=$url", "--window-size=1320,880")
        exit 0
    }
}

Start-Process $url
