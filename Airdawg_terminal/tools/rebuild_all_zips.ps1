$ErrorActionPreference = "Stop"
$Repo = "C:\Users\rohin\Projects\Airdawg_terminal"
$Img = "python:3.13-slim-bookworm"
# Preflight + clean + build every task; zips -> tasks/_submission_zips/<name>.zip
docker run --rm -v "${Repo}:/repo:rw" -w /repo $Img `
    python tools/batch_preflight_build.py
if ($LASTEXITCODE -ne 0) { throw "batch_preflight_build failed" }
Write-Host "done — see tasks/_submission_zips/"
