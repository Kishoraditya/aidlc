# get.ps1: install aidlc into the current git repository on Windows in one line (PowerShell 5.1+).
#
#   irm https://raw.githubusercontent.com/Kishoraditya/aidlc/main/get.ps1 | iex
#   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/Kishoraditya/aidlc/main/get.ps1))) -Ref v4.1.0 -Dir C:\src\myrepo
#
# Read it first: piping a script into iex runs it as you. It downloads the release zip of -Ref (default: the latest
# GitHub release, else main), then runs aidlc-kit/install.sh with Git Bash, which verifies every kit file against
# KIT_MANIFEST.json, never overwrites an existing file and refuses downgrades. Needs Git for Windows (Git Bash) and
# Python 3.9+. The kit runs every command through Git Bash on Windows, never cmd.exe.
param([string]$Ref = "", [string]$Dir = ".")
$ErrorActionPreference = "Stop"
$Repo = "Kishoraditya/aidlc"

function Find-Bash {
  $cands = @("$env:ProgramFiles\Git\bin\bash.exe", "${env:ProgramFiles(x86)}\Git\bin\bash.exe", "$env:LocalAppData\Programs\Git\bin\bash.exe")
  foreach ($c in $cands) { if ($c -and (Test-Path $c)) { return $c } }
  $g = Get-Command git -ErrorAction SilentlyContinue
  if ($g) { $b = Join-Path (Split-Path (Split-Path $g.Source)) "bin\bash.exe"; if (Test-Path $b) { return $b } }
  throw "Git Bash not found: install Git for Windows (https://git-scm.com/download/win). The WSL bash stub is not used."
}

function To-Posix([string]$p) {   # C:\src\repo -> /c/src/repo (Git Bash paths); works on PowerShell 5.1
  $p = $p -replace '\\', '/'
  if ($p -match '^([A-Za-z]):(.*)$') { return "/" + $Matches[1].ToLower() + $Matches[2] }
  return $p
}

$Target = (Resolve-Path $Dir).Path
& git -C $Target rev-parse --is-inside-work-tree *> $null
if ($LASTEXITCODE -ne 0) { throw "$Target is not a git repository (git init first)" }
if (-not (Get-Command python -ErrorAction SilentlyContinue) -and -not (Get-Command py -ErrorAction SilentlyContinue)) { throw "Python 3.9+ is required" }
$Bash = Find-Bash

if (-not $Ref) {
  try { $Ref = (Invoke-RestMethod "https://api.github.com/repos/$Repo/releases/latest").tag_name } catch { $Ref = "" }
  if (-not $Ref) { $Ref = "main" }
}
$Tmp = Join-Path ([IO.Path]::GetTempPath()) ("aidlc-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Tmp | Out-Null
try {
  Write-Host "Downloading aidlc $Ref from github.com/$Repo"
  Invoke-WebRequest "https://codeload.github.com/$Repo/zip/$Ref" -OutFile (Join-Path $Tmp "aidlc.zip") -UseBasicParsing
  Expand-Archive (Join-Path $Tmp "aidlc.zip") -DestinationPath $Tmp
  $Inst = Get-ChildItem $Tmp -Recurse -Filter install.sh | Where-Object { $_.Directory.Name -eq "aidlc-kit" } | Select-Object -First 1
  if (-not $Inst) { throw "the download holds no aidlc-kit/install.sh" }
  & $Bash -c ("bash '" + (To-Posix $Inst.FullName) + "' '" + (To-Posix $Target) + "'")
  if ($LASTEXITCODE -ne 0) { throw "install.sh failed" }
  Write-Host ""
  Write-Host "Next:  cd $Target; .\aidlc.cmd init; .\aidlc.cmd      (new here? .\aidlc.cmd try runs a guided demo)"
} finally {
  Remove-Item -Recurse -Force $Tmp -ErrorAction SilentlyContinue
}
