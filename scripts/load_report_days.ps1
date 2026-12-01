<#
.SYNOPSIS
Loads the Power BI sample days through retail_medallion_daily, one date at a time, oldest first.

.DESCRIPTION
For each date:
  1. Skip it if Gold already holds it (so the script can be re-run after a stop).
  2. Run `airflow dags test` for that date, up to -MaxAttempts times.
  3. Accept the day only when AUDIT.C_LOAD_DATES (Gold) reached that date. The DAG writes that
     row in its last task, which runs only after every gate passed.
The script stops at the first day that still fails, so no later day loads on top of a gap,
and it never runs a date older than Gold's newest day (that would trigger the Gold rewind).
It also refuses to start unless the medallion_config Variable points at -Database, so the
evidence database MEDALLION_DB can never be overwritten by mistake.

Run from anywhere, with Docker Desktop running:
    .\scripts\load_report_days.ps1 -DryRun       # list the 58 dates, check the database, load nothing
    .\scripts\load_report_days.ps1 -MaxDays 1    # pilot: load the next missing day only, then stop
    .\scripts\load_report_days.ps1               # load every missing day
Logs: logs\report_load\ (one file per attempt plus run_<timestamp>.log).
#>
param(
    [string]$Database = 'MEDALLION_REPORT_DB',
    [int]$MaxAttempts = 2,
    [int]$RetryDelaySeconds = 60,
    [int]$MaxDays = 0,
    [switch]$DryRun
)

$ErrorActionPreference = 'Continue'
Set-Location (Split-Path $PSScriptRoot -Parent)

$DagId = 'retail_medallion_daily'

# Current-year sample days: 2 per month (a weekday and a weekend day), plus the 10-14 and 20 Nov
# evidence days. Each quarter holds one outlier day (defect bucket 0) and one day whose
# prior-year partner is an outlier day, so outliers do not tilt YoY. 20 Nov 2026 is "today".
$CurrentYear = @(
    '2026-01-13', '2026-01-24', '2026-02-09', '2026-02-21', '2026-03-11', '2026-03-22',
    '2026-04-09', '2026-04-25', '2026-05-12', '2026-05-23', '2026-06-01', '2026-06-20',
    '2026-07-06', '2026-07-18', '2026-08-11', '2026-08-23', '2026-09-07', '2026-09-19',
    '2026-10-15', '2026-10-24',
    '2026-11-02', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14', '2026-11-20'
)
# Prior-year days after the partner of 20 Nov 2026: they show the PY line running on past "today",
# and head-to-head PY totals must leave them out.
$PriorYearOnly = @('2025-11-25', '2025-11-28', '2025-12-06', '2025-12-17')

# Prior-year partner = same ISO week and weekday = date - 364 days.
$Partners = $CurrentYear | ForEach-Object {
    [datetime]::ParseExact($_, 'yyyy-MM-dd', $null).AddDays(-364).ToString('yyyy-MM-dd')
}
$Dates = @($Partners + $PriorYearOnly + $CurrentYear | Sort-Object -Unique)

$LogDir = Join-Path (Get-Location) 'logs\report_load'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$RunLog = Join-Path $LogDir ('run_{0:yyyyMMdd_HHmmss}.log' -f (Get-Date))

function Write-Step([string]$Message, [string]$Color = 'Gray') {
    $line = '{0:HH:mm:ss}  {1}' -f (Get-Date), $Message
    Write-Host $line -ForegroundColor $Color
    Add-Content -Path $RunLog -Value $line
}

function Get-PipelineState {
    $out = @()
    for ($i = 1; $i -le 3; $i++) {
        $out = @(cmd /c "docker compose run --rm airflow-cli python /opt/airflow/scripts/gold_high_water.py 2>&1")
        $db = $out | Select-String -Pattern '^CONFIG_DATABASE=(.+)$' | Select-Object -Last 1
        $hw = $out | Select-String -Pattern '^GOLD_HIGH_WATER=(.+)$' | Select-Object -Last 1
        if ($db -and $hw) {
            $value = $hw.Matches[0].Groups[1].Value.Trim()
            return [pscustomobject]@{
                Database  = $db.Matches[0].Groups[1].Value.Trim()
                HighWater = $(if ($value -eq 'NONE') { '' } else { $value })
            }
        }
        Write-Step "  could not read the pipeline state (try $i of 3), retrying in 15 s" 'Yellow'
        Start-Sleep -Seconds 15
    }
    throw "Pipeline state unreadable. Last output:`n$($out -join "`n")"
}

Write-Step "$($Dates.Count) dates, oldest first"

cmd /c "docker info >nul 2>&1"
if ($LASTEXITCODE -ne 0) { Write-Step 'Docker is not running. Start Docker Desktop, then run docker compose up -d.' 'Red'; exit 1 }

$state = Get-PipelineState
if ($state.Database -ne $Database) {
    Write-Step "medallion_config points at '$($state.Database)', expected '$Database'. Import variables_report.json first." 'Red'
    exit 1
}
$highWater = $state.HighWater
Write-Step ('Database {0}; Gold holds data up to: {1}' -f $state.Database, $(if ($highWater) { $highWater } else { 'nothing (fresh start)' }))

if ($DryRun) {
    for ($i = 0; $i -lt $CurrentYear.Count; $i++) { Write-Step ('  {0} -> PY partner {1}' -f $CurrentYear[$i], $Partners[$i]) }
    Write-Step "  prior-year only: $($PriorYearOnly -join ', ')"
    Write-Step "  load order: $($Dates -join ', ')"
    exit 0
}

Write-Step "Pausing $DagId so the scheduler cannot add runs between these dates"
cmd /c "docker compose run --rm airflow-cli airflow dags pause $DagId >nul 2>&1"

$allTimer = [Diagnostics.Stopwatch]::StartNew()
$loadedNow = 0

for ($n = 0; $n -lt $Dates.Count; $n++) {
    $d = $Dates[$n]
    $tag = '[{0,2}/{1}] {2}' -f ($n + 1), $Dates.Count, $d
    if ($highWater -and $highWater -ge $d) {
        Write-Step "$tag already in Gold, skipped" 'DarkGray'
        continue
    }
    if ($MaxDays -gt 0 -and $loadedNow -ge $MaxDays) {
        Write-Step "Stopped after $loadedNow new day(s) (-MaxDays $MaxDays). Run again to continue from $d." 'Green'
        exit 0
    }

    $loaded = $false
    for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
        $dayLog = Join-Path $LogDir "$($d)_attempt$attempt.log"
        Write-Step "$tag attempt $attempt of $MaxAttempts" 'Cyan'
        $timer = [Diagnostics.Stopwatch]::StartNew()
        cmd /c "docker compose run --rm airflow-cli airflow dags test $DagId $d > `"$dayLog`" 2>&1"
        $exitCode = $LASTEXITCODE
        $timer.Stop()

        $highWater = (Get-PipelineState).HighWater
        if ($highWater -eq $d) {
            Write-Step ('{0} loaded in {1:n1} min' -f $tag, $timer.Elapsed.TotalMinutes) 'Green'
            $loaded = $true
            $loadedNow++
            break
        }
        Write-Step "$tag attempt $attempt did not finish green (exit $exitCode, Gold at '$highWater'). Log: $dayLog" 'Yellow'
        Select-String -Path $dayLog -Pattern 'AirflowFailException|Traceback|Error:' |
            Select-Object -Last 3 | ForEach-Object { Write-Step "    $($_.Line.Trim())" 'Yellow' }
        if ($attempt -lt $MaxAttempts) {
            Write-Step "  waiting $RetryDelaySeconds s before retrying the same date" 'Yellow'
            Start-Sleep -Seconds $RetryDelaySeconds
        }
    }

    if (-not $loaded) {
        Write-Step "$tag failed $MaxAttempts times. Stopped so no later day loads on top of a gap." 'Red'
        Write-Step 'Fix the cause (see the log above), then run this script again: loaded days are skipped.' 'Red'
        exit 1
    }
}

Write-Step ('All {0} dates loaded in {1:n0} min. Gold high water: {2}' -f $Dates.Count, $allTimer.Elapsed.TotalMinutes, $highWater) 'Green'
