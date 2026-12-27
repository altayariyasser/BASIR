# Installs BASIR on Windows. Safe to run again. Options: -Gpu installs CUDA libraries for speech, -Dev adds test tools.
param([switch]$Gpu, [switch]$Dev)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
if (-not (Test-Path .venv)) { python -m venv .venv }
$py = '.\.venv\Scripts\python.exe'
function Invoke-Checked { & $args[0] $args[1..($args.Count - 1)]; if ($LASTEXITCODE -ne 0) { throw "failed: $args" } }
Invoke-Checked $py -m pip install --disable-pip-version-check -q -r requirements.txt
if ($Gpu) { Invoke-Checked $py -m pip install --disable-pip-version-check -q -r requirements-gpu.txt }
if ($Dev) { Invoke-Checked $py -m pip install --disable-pip-version-check -q -r requirements-dev.txt }
Invoke-Checked $py scripts\fetch_models.py
Invoke-Checked $py -m basir.prepare
Write-Host "Ready. Start with: .\scripts\start.ps1"
