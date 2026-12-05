<#
Start a local MongoDB from the portable Community zip (no install needed).

Example:
  .\scripts\start-mongodb.ps1 -MongoHome E:\tools\mongodb-windows-x86_64-9.0.8 -DataDir E:\tools\mongo-data

MongoDB listens on 127.0.0.1 only, so other machines cannot reach it.
Leave this window open while you use Irin; press Ctrl+C to stop MongoDB.
#>
param(
    [Parameter(Mandatory = $true)][string]$MongoHome,
    [Parameter(Mandatory = $true)][string]$DataDir,
    [int]$Port = 27017
)

$mongod = Join-Path $MongoHome 'bin\mongod.exe'
if (-not (Test-Path $mongod)) {
    Write-Error "mongod.exe not found at $mongod"
    exit 1
}
New-Item -ItemType Directory -Force $DataDir | Out-Null
& $mongod --dbpath $DataDir --bind_ip 127.0.0.1 --port $Port
