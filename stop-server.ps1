param(
    [int]$Port = 8000,
    [string]$BindHost = "127.0.0.1"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $RepoRoot "server.pid"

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

function Test-PidAlive {
    param([int]$TargetPid)

    return $null -ne (Get-Process -Id $TargetPid -ErrorAction SilentlyContinue)
}

function Stop-ProcessTree {
    param([int]$TargetPid)

    cmd /c "taskkill /PID $TargetPid /T /F" | Out-Null
}

function Is-ThisAppHealthy {
    param([string]$TargetBindHost, [int]$TargetPort)

    try {
        $response = Invoke-RestMethod -Uri "http://$TargetBindHost`:$TargetPort/health" -TimeoutSec 2
        return $response.status -eq "ok"
    } catch {
        return $false
    }
}

$managedPid = $null
if (Test-Path -LiteralPath $PidFile) {
    $raw = (Get-Content -LiteralPath $PidFile | Select-Object -First 1).Trim()
    if ($raw) {
        $managedPid = [int]$raw
    } else {
        Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
    }
}

if ($null -ne $managedPid) {
    if (Test-PidAlive -TargetPid $managedPid) {
        Stop-ProcessTree -TargetPid $managedPid
        Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
        Write-Output "SERVER_STOPPED"
        Write-Output "WRAPPER_PID=$managedPid"
        exit 0
    }

    Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
}

$listenerPid = Get-ListenerPid -TargetPort $Port
if ($null -eq $listenerPid) {
    Write-Output "SERVER_NOT_RUNNING"
    exit 0
}

if (-not (Is-ThisAppHealthy -TargetBindHost $BindHost -TargetPort $Port)) {
    throw "Port $Port is owned by PID $listenerPid, but /health did not identify it as this app. Refusing to kill it."
}

Stop-ProcessTree -TargetPid $listenerPid
Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
Write-Output "SERVER_STOPPED_BY_PORT"
Write-Output "LISTENER_PID=$listenerPid"
