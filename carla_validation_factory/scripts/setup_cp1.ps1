param([string]$PythonExe = "python", [switch]$OfflineOnly)
$ErrorActionPreference = "Stop"
$repoPath = Split-Path -Parent $PSScriptRoot
$workspacePath = Split-Path -Parent $repoPath
$envPath = Join-Path $workspacePath ".venv-cp1"
& $PythonExe -c "import sys; assert sys.version_info[:2] == (3, 10), 'Use Python 3.10 for the recorded CARLA environment'"
if ($LASTEXITCODE -ne 0) { throw "Python 3.10 is required." }
if (-not (Test-Path -LiteralPath $envPath)) {
    & $PythonExe -m venv $envPath
    if ($LASTEXITCODE -ne 0) { throw "Environment creation failed." }
}
$envPython = Join-Path $envPath "Scripts\python.exe"
& $envPython -c "import sys; assert sys.version_info[:2] == (3, 10), 'Existing environment must use Python 3.10'"
if ($LASTEXITCODE -ne 0) { throw "Existing environment uses the wrong Python version." }
$requirements = if ($OfflineOnly) { "requirements-offline.txt" } else { "requirements-dev.txt" }
& $envPython -m pip install -r (Join-Path $repoPath $requirements)
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
& $envPython -m pip check
if ($LASTEXITCODE -ne 0) { throw "Dependency check failed." }
Write-Output "CP1 Python: $envPython"
