# Starts BASIR and opens the trainee page. Stop with Ctrl+C.
param([switch]$NoBrowser)
Set-Location (Split-Path $PSScriptRoot)
if (-not (Test-Path .venv)) { Write-Host 'Run .\scripts\setup.ps1 first.'; exit 1 }
$port = if ($env:BASIR_PORT) { $env:BASIR_PORT } else { 8420 }
if (-not $NoBrowser) { Start-Job { param($p) for ($i = 0; $i -lt 60; $i++) { try { Invoke-WebRequest "http://127.0.0.1:$p/api/info" -UseBasicParsing -TimeoutSec 1 | Out-Null; Start-Process "http://127.0.0.1:$p/"; break } catch { Start-Sleep -Milliseconds 500 } } } -ArgumentList $port | Out-Null }
& .\.venv\Scripts\python.exe -m basir
