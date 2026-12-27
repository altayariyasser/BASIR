# Runs the RTX 4070 tasks of DESKTOP_4070_RESCUE_TASKS.md. Finished tasks are skipped on the next run; a failure does not stop the rest.
# -Only T1,T3   run some tasks      -Force   run them again      -List   show the state
# -Pilot FOLDER -Labels FILE        adds the scoring of the real recordings (T2)
param([string[]]$Only, [switch]$Force, [switch]$List, [string]$Pilot, [string]$Labels, [string]$Reviewer = 'gemma4:12b', [int]$SoakMinutes = 120)
Set-Location (Split-Path $PSScriptRoot)
$Only = @($Only | ForEach-Object { $_ -split "," } | Where-Object { $_ })
$dir = '.local\rescue'; New-Item -ItemType Directory -Force $dir | Out-Null
$stateFile = "$dir\state.json"
$state = @{}
if (Test-Path $stateFile) { (Get-Content $stateFile -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $state[$_.Name] = $_.Value } }
$py = '.\.venv\Scripts\python.exe'
$env:PYTHONIOENCODING = 'utf8'
$tasks = @(
    @{ id = 'T0'; name = 'Install and prepare'; run = { powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup.ps1 -Gpu -Dev } },
    @{ id = 'T1'; name = 'Tests, scenarios and browser'; run = { & $py -m pytest -q tests; $a = $LASTEXITCODE; & $py scripts\evaluate_workflow.py; $b = $LASTEXITCODE; & $py scripts\evaluate_browser.py; $global:LASTEXITCODE = $a + $b + $LASTEXITCODE } },
    @{ id = 'T2'; name = 'Real pilot recordings'; skip = { -not ($Pilot -and $Labels) }; why = 'needs -Pilot and -Labels'; run = { & $py scripts\evaluate_pilot.py $Pilot $Labels validation } },
    @{ id = 'T3'; name = "Second opinion by $Reviewer"; run = { & $py scripts\evaluate_reviewer.py $Reviewer 120 } },
    @{ id = 'T4'; name = "Free questions to $Reviewer"; run = { & $py scripts\evaluate_questions.py $Reviewer } },
    @{ id = 'T5'; name = 'Everything loaded, 15 minutes'; run = { $env:BASIR_REVIEWER = $Reviewer; $env:BASIR_LLM = $Reviewer; & $py scripts\soak.py 15; $x = $LASTEXITCODE; $env:BASIR_REVIEWER = ''; $env:BASIR_LLM = ''; $global:LASTEXITCODE = $x } },
    @{ id = 'T6'; name = "Stability, $SoakMinutes minutes"; run = { & $py scripts\soak.py $SoakMinutes } }
)
if ($List) { $tasks | ForEach-Object { '{0}  {1,-34} {2}' -f $_.id, $_.name, $(if ($state[$_.id]) { $state[$_.id] } else { 'open' }) }; exit 0 }
$failed = 0
foreach ($t in $tasks) {
    if ($Only -and $Only -notcontains $t.id) { continue }
    if ($state[$t.id] -like 'done*' -and -not $Force) { Write-Host "$($t.id) already done"; continue }
    if ($t.skip -and (& $t.skip)) { Write-Host "$($t.id) skipped: $($t.why)"; continue }
    Write-Host "$($t.id) $($t.name) ..."
    $global:LASTEXITCODE = 0
    try { & $t.run *>&1 | ForEach-Object { "$_" } | Tee-Object "$dir\$($t.id).log" | Select-Object -Last 5; $ok = $LASTEXITCODE -eq 0 } catch { "$_" | Add-Content "$dir\$($t.id).log"; $ok = $false }
    $state[$t.id] = "$(if ($ok) { 'done' } else { 'failed' }) $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
    $state | ConvertTo-Json | Set-Content $stateFile -Encoding utf8
    if (-not $ok) { $failed++; Write-Host "$($t.id) FAILED, see $dir\$($t.id).log" }
    if ($t.id -eq 'T0' -and -not $ok) { Write-Host 'Nothing else can run without the installation.'; exit 1 }
}
Write-Host "Finished, $failed failed. Results are in results\, logs in $dir."
exit $failed
