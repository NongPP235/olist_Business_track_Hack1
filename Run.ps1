param([ValidateSet('serve','train','test','graph','evidence','operations','assumptions','configure-db','cloud-check','ingest-data')][string]$Mode='serve', [Parameter(ValueFromRemainingArguments=$true)][string[]]$ExtraArgs)
$ErrorActionPreference='Stop'
$pythonExe='C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1201-1055-0_26.1201.1055.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) {
    $pythonExe=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
}
if (-not (Test-Path -LiteralPath $pythonExe)) { throw 'Python 3.12 not found; create .venv and install requirements-lock.txt first.' }
& $pythonExe (Join-Path $PSScriptRoot 'scripts\run.py') $Mode @ExtraArgs
if ($LASTEXITCODE -ne 0) { throw "Olist Operations $Mode failed (exit $LASTEXITCODE)" }
