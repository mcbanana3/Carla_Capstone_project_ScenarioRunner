param(
    [Parameter(Mandatory = $true)][string]$PythonExe,
    [Parameter(Mandatory = $true)][string]$CarlaRoot
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$vendor = Join-Path $repo "scenario_runner"
$agentsRoot = Join-Path $CarlaRoot "PythonAPI\carla"
$venv = Join-Path $repo ".venv-cp2"

if (-not (Test-Path -LiteralPath (Join-Path $agentsRoot "agents\navigation\basic_agent.py"))) {
    throw "BasicAgent source is missing under $agentsRoot."
}
& $PythonExe -c "import sys; assert sys.version_info[:2] == (3, 10) and sys.maxsize > 2**32"
if ($LASTEXITCODE -ne 0) { throw "Use 64-bit Python 3.10." }

if (-not (Test-Path -LiteralPath (Join-Path $venv "Scripts\python.exe"))) {
    & $PythonExe -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "CP2 environment creation failed." }
}
$cp2Python = Join-Path $venv "Scripts\python.exe"
& $cp2Python -c "import sys; assert sys.version_info[:2] == (3, 10) and sys.maxsize > 2**32"
if ($LASTEXITCODE -ne 0) { throw "Existing CP2 environment must use 64-bit Python 3.10." }

& $cp2Python -m pip --retries 0 --timeout 10 install -r (Join-Path $repo "carla_validation_factory\requirements-cp2-lock.txt")
if ($LASTEXITCODE -ne 0) { throw "CP2 dependency installation failed." }
& $cp2Python -m pip check
if ($LASTEXITCODE -ne 0) { throw "CP2 dependency check failed." }

& $cp2Python -c "import sys; from importlib.metadata import version; sys.path[:0] = sys.argv[1:]; import carla; from agents.navigation.basic_agent import BasicAgent; from srunner.scenariomanager.scenario_manager import ScenarioManager; assert version('carla') == '0.9.16'; print('CARLA 0.9.16, BasicAgent and ScenarioManager imports passed')" $vendor $agentsRoot
if ($LASTEXITCODE -ne 0) { throw "CP2 import check failed." }
