param(
    [int]$Port = 8000,
    [string]$BindHost = "127.0.0.1"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $RepoRoot "server.pid"
$LogDir = Join-Path $RepoRoot "logs"
$LogPath = Join-Path $LogDir "server.log"

function Get-ListenerPid {
    param([int]$TargetPort)

    $connection = Get-NetTCPConnection -LocalPort $TargetPort -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($null -ne $connection) {
        return [int]$connection.OwningProcess
    }

    $netstatLine = netstat -ano | Select-String -Pattern "LISTENING\s+(\d+)$" | ForEach-Object {
        if ($_ -match "127\.0\.0\.1:$TargetPort\s+\S+\s+LISTENING\s+(\d+)$") {
            return [int]$Matches[1]
        }
    } | Select-Object -First 1

    return $netstatLine
}

function Get-ManagedPid {
    if (-not (Test-Path -LiteralPath $PidFile)) {
        return $null
    }

    $raw = (Get-Content -LiteralPath $PidFile -ErrorAction Stop | Select-Object -First 1).Trim()
    if (-not $raw) {
        Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
        return $null
    }

    try {
        return [int]$raw
    } catch {
        Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
        throw "server.pid contains an invalid PID: '$raw'"
    }
}

function Test-PidAlive {
    param([int]$TargetPid)

    return $null -ne (Get-Process -Id $TargetPid -ErrorAction SilentlyContinue)
}

function Test-Health {
    param([string]$TargetBindHost, [int]$TargetPort)

    try {
        $response = Invoke-RestMethod -Uri "http://$TargetBindHost`:$TargetPort/health" -TimeoutSec 2
        return $response.status -eq "ok"
    } catch {
        return $false
    }
}

function Get-PythonPath {
    $pythonCommand = Get-Command python -ErrorAction Stop
    return $pythonCommand.Source
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$managedPid = Get-ManagedPid
if ($null -ne $managedPid) {
    if (Test-PidAlive -TargetPid $managedPid) {
        throw "A managed server is already running with wrapper PID $managedPid. Run .\stop-server.ps1 first."
    }

    Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
}

$listenerPid = Get-ListenerPid -TargetPort $Port
if ($null -ne $listenerPid) {
    throw "Port $Port is already in use by PID $listenerPid. Stop that listener before starting a new server."
}

$pythonExe = Get-PythonPath
$cmdExe = [System.Environment]::GetEnvironmentVariable("ComSpec", "Process")
if (-not $cmdExe) {
    throw "The current shell does not expose ComSpec, so cmd.exe could not be located."
}

Add-Content -LiteralPath $LogPath -Encoding utf8 -Value ""
Add-Content -LiteralPath $LogPath -Encoding utf8 -Value ("==== {0} start-server.ps1 ====" -f (Get-Date -Format o))
$runnerCommand = ('""{0}" -m uvicorn app.main:app --host {1} --port {2} --reload >> "{3}" 2>&1"' -f $pythonExe, $BindHost, $Port, $LogPath)
Add-Content -LiteralPath $LogPath -Encoding utf8 -Value ("runner-command={0}" -f $runnerCommand)

$startInfo = New-Object System.Diagnostics.ProcessStartInfo
$startInfo.FileName = $cmdExe
$startInfo.Arguments = "/d /c $runnerCommand"
$startInfo.WorkingDirectory = $RepoRoot
$startInfo.UseShellExecute = $false
$startInfo.CreateNoWindow = $true
$startInfo.EnvironmentVariables.Clear()

foreach ($name in @("SystemRoot", "ComSpec", "TEMP", "TMP", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "OS", "PATHEXT", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA")) {
    $value = [System.Environment]::GetEnvironmentVariable($name, "Process")
    if ($value) {
        $startInfo.EnvironmentVariables[$name] = $value
    }
}

$pathValue = [System.Environment]::GetEnvironmentVariable("Path", "Process")
if (-not $pathValue) {
    throw "The current shell does not expose a usable Path environment variable."
}

$startInfo.EnvironmentVariables["Path"] = $pathValue
$startInfo.EnvironmentVariables["PYTHONUNBUFFERED"] = "1"
$startInfo.EnvironmentVariables["APP_ENV"] = "local"

$process = New-Object System.Diagnostics.Process
$process.StartInfo = $startInfo

if (-not $process.Start()) {
    throw "Failed to start the background PowerShell wrapper for uvicorn."
}

$healthy = $false
for ($attempt = 1; $attempt -le 20; $attempt++) {
    Start-Sleep -Seconds 1

    if ($process.HasExited) {
        break
    }

    if (Test-Health -TargetBindHost $BindHost -TargetPort $Port) {
        $healthy = $true
        break
    }
}

if (-not $healthy) {
    try {
        cmd /c "taskkill /PID $($process.Id) /T /F" | Out-Null
    } catch {
    }

    $tail = if (Test-Path -LiteralPath $LogPath) {
        (Get-Content -LiteralPath $LogPath -Tail 80) -join [Environment]::NewLine
    } else {
        "Log file was not created."
    }

    throw "Server failed to become healthy on http://$BindHost`:$Port. Log tail:`n$tail"
}

Set-Content -LiteralPath $PidFile -Value $process.Id -Encoding ascii

$listenerPid = Get-ListenerPid -TargetPort $Port
Write-Output "SERVER_STARTED"
Write-Output "WRAPPER_PID=$($process.Id)"
Write-Output "LISTENER_PID=$listenerPid"
Write-Output "HEALTH_URL=http://$BindHost`:$Port/health"
Write-Output "DOCS_URL=http://$BindHost`:$Port/docs"
Write-Output "LOG_PATH=$LogPath"
Write-Output "PID_FILE=$PidFile"
