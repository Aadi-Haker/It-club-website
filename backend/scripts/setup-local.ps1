[CmdletBinding()]
param(
    [switch]$ForTests
)

$ErrorActionPreference = 'Stop'

$backendRoot = Split-Path -Parent $PSScriptRoot
$venvPath = Join-Path $backendRoot '.venv'
$venvPython = Join-Path $venvPath 'Scripts\python.exe'
$requirementsName = if ($ForTests) { 'requirements-dev.txt' } else { 'requirements.txt' }
$requirementsPath = Join-Path $backendRoot $requirementsName

if (-not (Test-Path -LiteralPath $requirementsPath -PathType Leaf)) {
    throw "Backend requirements file not found: $requirementsPath"
}

function Test-SupportedPython {
    param(
        [Parameter(Mandatory = $true)][string]$Executable,
        [string[]]$PrefixArgs = @()
    )

    try {
        $versionCheck = & $Executable @PrefixArgs -c 'import sys; print(sys.version_info >= (3, 11))' 2>$null
        return ($LASTEXITCODE -eq 0 -and [string]$versionCheck -eq 'True')
    }
    catch {
        return $false
    }
}

$pythonExecutable = $null
$pythonPrefixArgs = @()
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if ($pythonCommand -and (Test-SupportedPython -Executable $pythonCommand.Path)) {
    $pythonExecutable = $pythonCommand.Path
}

if (-not $pythonExecutable) {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) {
        foreach ($version in @('3.12', '3.11')) {
            $candidateArgs = @("-$version")
            if (Test-SupportedPython -Executable $launcher.Path -PrefixArgs $candidateArgs) {
                $pythonExecutable = $launcher.Path
                $pythonPrefixArgs = $candidateArgs
                break
            }
        }
    }
}

if (-not $pythonExecutable) {
    throw "Python 3.11 or newer is required. Install Python 3.11+ and make 'python' select it, or install the Windows 'py' launcher with Python 3.11/3.12. No project environment was changed."
}

$baseVersion = & $pythonExecutable @pythonPrefixArgs --version
Write-Host "Using $baseVersion to prepare $venvPath"

if (Test-Path -LiteralPath $venvPath) {
    $venvIsSupported = (
        (Test-Path -LiteralPath $venvPython -PathType Leaf) -and
        (Test-SupportedPython -Executable $venvPython)
    )
    if (-not $venvIsSupported) {
        $backupName = ".venv-incompatible-$(Get-Date -Format 'yyyyMMdd-HHmmssfff')"
        $backupPath = Join-Path $backendRoot $backupName
        Move-Item -LiteralPath $venvPath -Destination $backupPath
        Write-Warning "The old or incomplete virtual environment was preserved at '$backupPath'."
    }
}

if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
    & $pythonExecutable @pythonPrefixArgs -m venv $venvPath
    if ($LASTEXITCODE -ne 0) {
        throw 'Creating backend/.venv failed.'
    }
}

& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    throw 'Upgrading pip in backend/.venv failed.'
}

& $venvPython -m pip install -r $requirementsPath
if ($LASTEXITCODE -ne 0) {
    throw "Installing $requirementsName into backend/.venv failed. Check the network and pip output above, then rerun this script."
}

Write-Host "Backend environment ready: $venvPython ($requirementsName installed)."