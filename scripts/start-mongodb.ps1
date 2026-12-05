<#
Start a local MongoDB from the portable Community zip (no install needed).

Example:
  .\scripts\start-mongodb.ps1 -MongoHome E:\tools\mongodb-win32-x86_64-windows-9.0.8 -DataDir E:\tools\mongo-data

MongoDB listens on 127.0.0.1 only, so other machines cannot reach it.
If MongoDB is already running on the port, the script does nothing and exits.
Without -LogPath, MongoDB runs in this window (Ctrl+C stops it).
With -LogPath, MongoDB writes its log to that file instead (used by the logon task).
#>
param(
    [Parameter(Mandatory = $true)][string]$MongoHome,
    [Parameter(Mandatory = $true)][string]$DataDir,
    [int]$Port = 27017,
    [string]$LogPath = ""
)

$listening = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listening) {
    Write-Output "MongoDB is already running on port $Port."
    exit 0
}

$mongod = Join-Path $MongoHome 'bin\mongod.exe'
if (-not (Test-Path $mongod)) {
    Write-Error "mongod.exe not found at $mongod"
    exit 1
}
New-Item -ItemType Directory -Force $DataDir | Out-Null

$mongoArgs = @('--dbpath', $DataDir, '--bind_ip', '127.0.0.1', '--port', $Port)
if ($LogPath) {
    New-Item -ItemType Directory -Force (Split-Path $LogPath) | Out-Null
    $mongoArgs += @('--logpath', $LogPath, '--logappend')
}
& $mongod @mongoArgs
