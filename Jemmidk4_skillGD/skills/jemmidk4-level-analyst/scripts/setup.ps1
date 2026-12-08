# Windows first step: find Python 3.9+ or install it for this user (winget, no admin), then run setup.py with it.
#   powershell -NoProfile -ExecutionPolicy Bypass -File setup.ps1 [--check] [--dry-run]
# Arguments are passed on to setup.py. Works in Windows PowerShell 5.1.

$ErrorActionPreference = 'Continue'
$dry = $args -contains '--dry-run'

function Test-Python($exe) {
    if (-not $exe -or -not (Test-Path -LiteralPath $exe)) { return $false }
    if ($exe -like '*\WindowsApps\*') { return $false }                       # Microsoft Store stub: opens the Store
    $root = Split-Path (Split-Path $exe)
    if (Test-Path -LiteralPath (Join-Path $root 'pyvenv.cfg')) { return $false }   # another tool's private venv
    & $exe -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2>$null
    return ($LASTEXITCODE -eq 0)
}

function Find-Python {
    $list = @()
    $py = $null
    $cmd = Get-Command py -ErrorAction SilentlyContinue
    if ($cmd) { $py = $cmd.Source }
    else {
        $l = Join-Path $env:LOCALAPPDATA 'Programs\Python\Launcher\py.exe'
        if (Test-Path -LiteralPath $l) { $py = $l }
    }
    if ($py) {
        $p = & $py -3 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $p) { $list += "$p".Trim() }
    }
    foreach ($pat in @("$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$env:ProgramFiles\Python3*\python.exe")) {
        $list += Get-ChildItem -Path $pat -ErrorAction SilentlyContinue | Sort-Object { [int]($_.Directory.Name -replace '\D', '') } -Descending | ForEach-Object { $_.FullName }
    }
    foreach ($n in @('python', 'python3')) {
        $list += Get-Command $n -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source }
    }
    foreach ($p in $list) { if (Test-Python $p) { return $p } }
    return $null
}

$python = Find-Python
if (-not $python) {
    Write-Output "Python not found: installing Python 3.13 for this user (one time, no admin needed) ..."
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    $wingetPath = $null
    if ($winget) { $wingetPath = $winget.Source }
    elseif (Test-Path -LiteralPath "$env:LOCALAPPDATA\Microsoft\WindowsApps\winget.exe") { $wingetPath = "$env:LOCALAPPDATA\Microsoft\WindowsApps\winget.exe" }
    if ($wingetPath) {
        $wargs = @('install', '-e', '--id', 'Python.Python.3.13', '--scope', 'user', '--silent',
                   '--accept-package-agreements', '--accept-source-agreements', '--disable-interactivity',
                   '--override', '/quiet InstallAllUsers=0 InstallLauncherAllUsers=0 Include_launcher=1 PrependPath=1 Include_test=0')
        Write-Output ("  $ winget " + ($wargs -join ' '))
        if (-not $dry) { & $wingetPath @wargs }
        $python = Find-Python
    }
    if (-not $python -and -not $dry) {
        Write-Output ""
        Write-Output "FOR THE USER (say this in plain words):"
        Write-Output "  - Python could not be installed automatically. Please open https://www.python.org/downloads/ ,"
        Write-Output "    download Python, run it, tick 'Add python.exe to PATH', click Install Now, then tell Claude to continue."
        Write-Output ""
        Write-Output "status: MISSING python"
        exit 1
    }
    if (-not $python) { Write-Output "(dry run) Python would be installed, then setup.py would run."; exit 0 }
}

Write-Output "Python: $python"
& $python (Join-Path $PSScriptRoot 'setup.py') @args
exit $LASTEXITCODE
