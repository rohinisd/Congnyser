param(
    [Parameter(Mandatory)][string]$TaskName,
    [Parameter(Mandatory)][string]$LabDir,
    [Parameter(Mandatory)][string]$ReportFile,
    [Parameter(Mandatory)][string]$EnvPrefix,
    [string]$ImageTag = ""
)
$ErrorActionPreference = "Stop"
$Repo = "C:\Users\rohin\Projects\Airdawg_terminal"
$td = "$Repo/tasks/$TaskName".Replace('\', '/')
if (-not $ImageTag) { $ImageTag = "td2-val-$TaskName" }
$envDir = "$Repo/tasks/$TaskName/environment"
docker build -t $ImageTag $envDir | Out-Null
$auditVar = "${EnvPrefix}_AUDIT_PATH"
$labVar = "${EnvPrefix}_LAB_DIR"
docker run --rm --network=none `
    -v "${td}/solution:/solution:ro" `
    -v "${td}:/workspace:rw" `
    $ImageTag `
    bash -c "${auditVar}=/workspace/$ReportFile ${labVar}=/app/$LabDir bash /solution/solve.sh"
$py = @"
import hashlib, json, re
from pathlib import Path
task = Path(r'$Repo/tasks/$TaskName')
lab = task/'environment'/'$LabDir'
report = task/'$ReportFile'
rep = json.loads(report.read_text())
h = hashlib.sha256()
for p in sorted(lab.rglob('*'), key=lambda x: x.relative_to(lab).as_posix()):
    if p.is_file():
        rel = p.relative_to(lab).as_posix()
        h.update(rel.encode()); h.update(b'\0'); h.update(p.read_bytes()); h.update(b'\0')
tree = h.hexdigest()
canon = hashlib.sha256(report.read_bytes()).hexdigest()
fields = ['constrained_evicted_count','integrity_finding_count','merge_contested_count']
for key in list(rep['summary']):
    if key.endswith('_count') or key in ('merge_contested_count','evicted_overflow_share'):
        pass
print(json.dumps({'tree': tree, 'canon': canon}))
"@
# simplified: use docker python
docker run --rm -v "${td}:/repo/task:ro" python:3.13-slim-bookworm python -c "
import hashlib, json
from pathlib import Path
task = Path('/repo/task')
lab = task/'environment/$LabDir'
report = task/'$ReportFile'
rep = json.loads(report.read_text())
h = hashlib.sha256()
for p in sorted(lab.rglob('*'), key=lambda x: x.relative_to(lab).as_posix()):
    if p.is_file():
        rel = p.relative_to(lab).as_posix()
        h.update(rel.encode()); h.update(b'\0'); h.update(p.read_bytes()); h.update(b'\0')
print('TREE='+h.hexdigest())
print('CANON='+hashlib.sha256(report.read_bytes()).hexdigest())
"
Remove-Item "$Repo/tasks/$TaskName/$ReportFile" -Force -ErrorAction SilentlyContinue
