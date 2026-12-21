# aidlc launcher for PowerShell (Windows/macOS/Linux). Needs Python 3.9+. Shell-based gates need Git Bash on Windows.
$ErrorActionPreference = "Stop"
$cli = Join-Path $PSScriptRoot ".aidlc/cli/aidlc.py"
$py = (Get-Command py -ErrorAction SilentlyContinue) ? @("py", "-3") : (Get-Command python3 -ErrorAction SilentlyContinue) ? @("python3") : @("python")
& $py[0] $py[1..($py.Length)] $cli @args
exit $LASTEXITCODE
