<#
.SYNOPSIS
  Creates ./python/.venv and installs dependencies.txt into it.
.PARAMETER Python
  Python interpreter used to create the venv. Defaults to d:\softdev\python3.12\python.exe
  if present, otherwise the `py -3.12` launcher, otherwise `python` from PATH.
.EXAMPLE
  .\setup-venv.ps1
  .\setup-venv.ps1 -Python C:\Python312\python.exe
#>
param([string]$Python)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$default = 'd:\softdev\python3.12\python.exe'
if ($Python) { $cmd = @($Python) }
elseif (Test-Path $default) { $cmd = @($default) }
elseif (Get-Command py -ErrorAction SilentlyContinue) { $cmd = @('py', '-3.12') }
else { $cmd = @('python') }

Write-Host "Using: $($cmd -join ' ')"
& $cmd[0] $cmd[1..($cmd.Length)] --version
if ($LASTEXITCODE -ne 0) { throw 'Python interpreter not usable.' }

if (-not (Test-Path .venv\Scripts\python.exe)) {
    & $cmd[0] $cmd[1..($cmd.Length)] -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'venv creation failed.' }
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r dependencies.txt
if ($LASTEXITCODE -ne 0) { throw 'pip install failed.' }

Write-Host "`nDone. Run scripts with: .\.venv\Scripts\python.exe <script>.py"
