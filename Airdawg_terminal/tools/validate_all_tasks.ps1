# Validate tasks #1-#50: clean, docker oracle, preflight, build zip, verify-task
param(
    [int]$Start = 1,
    [int]$End = 50
)

$ErrorActionPreference = "Stop"
$Repo = "C:\Users\rohin\Projects\Airdawg_terminal"
$RegistryPath = Join-Path $Repo "tasks\REGISTRY.md"
$Log = Join-Path $Repo "tasks\VALIDATION_RUN.log"
$PyImg = "python:3.13-slim-bookworm"

function Log([string]$msg) {
    $line = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $msg"
    Add-Content -Path $Log -Value $line
    Write-Host $line
}

function Update-RegistryPass([int]$Num, [string]$Name, [long]$ZipBytes) {
    $ctrf = Join-Path $Repo "tasks\$Name\logs\verifier\ctrf.json"
    $tests = "oracle verified"
    if (Test-Path $ctrf) {
        try {
            $j = Get-Content $ctrf -Raw | ConvertFrom-Json
            $p = $j.results.summary.passed
            $t = $j.results.summary.tests
            if ($p -and $t) { $tests = "oracle ${p}/${t} pytest" }
        } catch { }
    }
    $stamp = Get-Date -Format "yyyy-MM-dd"
    $note = "submission-ready ($tests verified end-to-end with ``--network=none``; ``terminus_zip preflight`` green; flat zip ``tasks/$Name.zip`` ${ZipBytes} bytes via ``terminus_zip build/verify-task``; harbor GPT-5.2/Opus 4.6 trials pending)"
    $prefix = "| $Num | $Name |"
    $lines = Get-Content $RegistryPath
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i].StartsWith($prefix)) {
            $parts = $lines[$i] -split '\|', 0
            if ($parts.Count -ge 10) {
                $parts[8] = " $note "
                if ($parts.Count -gt 9) { $parts[9] = " $stamp " }
                $lines[$i] = ($parts[0..9] -join '|').TrimEnd() + '|'
            }
            break
        }
    }
    Set-Content -Path $RegistryPath -Value $lines -Encoding utf8
}

function Get-TaskName([int]$n) {
    $found = @{}
    Select-String -Path (Join-Path $Repo "tasks\REGISTRY.md") -Pattern '^\| (\d+) \| ([^|]+) \|' | ForEach-Object {
        if ($_.Line -match '^\| (\d+) \| ([^|]+) \|') { $found[[int]$matches[1]] = $matches[2].Trim() }
    }
    return $found[$n]
}

function Normalize-ShellLf([string]$TaskDir) {
    $utf8 = New-Object System.Text.UTF8Encoding $false
    Get-ChildItem "$TaskDir\solution\solve.sh", "$TaskDir\tests\test.sh" -ErrorAction SilentlyContinue | ForEach-Object {
        $t = [IO.File]::ReadAllText($_.FullName)
        if ($t -match "`r") {
            $t = $t -replace "`r`n", "`n" -replace "`r", "`n"
            [IO.File]::WriteAllText($_.FullName, $t, $utf8)
        }
    }
}

function Remove-DevJunk([string]$TaskDir) {
    $patterns = @(
        "__pycache__", ".pytest_cache", ".ruff_cache", "local-audit", "local-plan",
        "_local_audit", "_local_run", "logs", "solution\target"
    )
    foreach ($pat in $patterns) {
        Get-ChildItem -Path $TaskDir -Recurse -Directory -Filter $pat -ErrorAction SilentlyContinue |
            ForEach-Object { Remove-Item -Recurse -Force $_.FullName -ErrorAction SilentlyContinue }
    }
    Get-ChildItem -Path $TaskDir -File -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -match '^_' -or $_.Name -match '^_gen' -or $_.Name -eq '_hashes.txt'
    } | Remove-Item -Force -ErrorAction SilentlyContinue
    Get-ChildItem -Path $TaskDir -Recurse -File -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -match '^_' -and $_.Extension -eq '.py'
    } | Remove-Item -Force -ErrorAction SilentlyContinue
    Get-ChildItem -Path $TaskDir -Recurse -Directory -Filter "_oracle_out" -ErrorAction SilentlyContinue |
        ForEach-Object { Remove-Item -Recurse -Force $_.FullName }
}

function Invoke-ZipCmd([string]$SubCmd, [string]$TaskName) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    docker run --rm `
        -v "${Repo}:/repo:rw" `
        -w /repo `
        $PyImg `
        bash -c "pip install --quiet --no-cache-dir ruff==0.6.9 2>/dev/null; python tools/terminus-task-tools/terminus_zip.py $SubCmd tasks/$TaskName" *> $null
    $rc = $LASTEXITCODE
    $ErrorActionPreference = $prevEap
    if ($rc -ne 0) { throw "terminus_zip $SubCmd failed for $TaskName (exit $rc)" }
}

function Test-TaskOracle([string]$TaskName) {
    $taskDir = Join-Path $Repo "tasks\$TaskName"
    $envDir = Join-Path $taskDir "environment"
    $tag = "td2-val-$TaskName"
    Log "BUILD $TaskName"
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    docker build -t $tag $envDir *> $null
    $buildRc = $LASTEXITCODE
    if ($buildRc -ne 0) { $ErrorActionPreference = $prevEap; throw "docker build failed (exit $buildRc)" }

    $logs = Join-Path $taskDir "logs\verifier"
    New-Item -ItemType Directory -Force -Path $logs | Out-Null
    Remove-Item -Force (Join-Path $logs "reward.txt"), (Join-Path $logs "ctrf.json") -ErrorAction SilentlyContinue

    $td = ($taskDir -replace '\\', '/')
    Log "ORACLE $TaskName"
    docker run --rm --network=none `
        -v "${td}/solution:/solution:ro" `
        -v "${td}/tests:/tests:ro" `
        -v "${td}/logs/verifier:/logs/verifier" `
        $tag bash -c "bash /solution/solve.sh && bash /tests/test.sh" *> $null
    $runRc = $LASTEXITCODE
    $ErrorActionPreference = $prevEap
    if ($runRc -ne 0) { throw "oracle container exit $runRc" }

    $reward = Get-Content (Join-Path $logs "reward.txt") -Raw
    if ($reward.Trim() -ne "1") { throw "reward.txt not 1 (got '$reward')" }
}

Log "=== Validation run Start=$Start End=$End ==="

$results = @()
for ($i = $Start; $i -le $End; $i++) {
    $name = Get-TaskName $i
    if (-not $name) { Log "SKIP #$i (no registry name)"; continue }
    $taskPath = "tasks/$name"
    try {
        Log "--- #$i $name ---"
        Remove-DevJunk (Join-Path $Repo $taskPath)
        Normalize-ShellLf (Join-Path $Repo $taskPath)
        Invoke-ZipCmd "clean" $name
        Test-TaskOracle $name
        Invoke-ZipCmd "preflight" $name
        Invoke-ZipCmd "build" $name
        Invoke-ZipCmd "verify-task" $name
        $zip = Join-Path $Repo "tasks\$name.zip"
        $zipSize = if (Test-Path $zip) { (Get-Item $zip).Length } else { 0 }
        Update-RegistryPass $i $name $zipSize
        Log "PASS #$i $name (zip ${zipSize} bytes)"
        $results += [pscustomobject]@{ Num = $i; Name = $name; Status = "PASS" }
    }
    catch {
        Log "FAIL #$i $name : $($_.Exception.Message)"
        $results += [pscustomobject]@{ Num = $i; Name = $name; Status = "FAIL: $($_.Exception.Message)" }
    }
}

$results | Format-Table -AutoSize | Out-String | Add-Content $Log
Log "=== Done ==="
