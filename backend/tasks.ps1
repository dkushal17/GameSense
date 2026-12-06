<#
  Local command runner for the backend (Windows replacement for a Makefile).
  Usage:  ./tasks.ps1 <command>
  Commands: install | lint | format | types | imports | test | check | openapi | serve
#>
param([Parameter(Position = 0)][string]$Command = "check")

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

function Invoke-Step([string]$Name, [scriptblock]$Block) {
    Write-Host "==> $Name" -ForegroundColor Cyan
    & $Block
    if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $Name" -ForegroundColor Red; exit $LASTEXITCODE }
}

switch ($Command) {
    "install" {
        if (-not (Test-Path $venvPy)) { python -m venv .venv }
        Invoke-Step "pip install" { & $venvPy -m pip install -q -e ".[dev]" }
    }
    "lint"    { Invoke-Step "ruff check" { & $venvPy -m ruff check src tests } }
    "format"  { Invoke-Step "ruff format" { & $venvPy -m ruff format src tests } }
    "types"   { Invoke-Step "mypy --strict" { & $venvPy -m mypy } }
    "imports" { Invoke-Step "lint-imports" { & (Join-Path $PSScriptRoot ".venv\Scripts\lint-imports.exe") } }
    "test"    { Invoke-Step "pytest" { & $venvPy -m pytest } }
    "openapi" {
        Invoke-Step "export openapi.yaml" { & $venvPy -m cricinsights.entrypoints.cli.export_openapi }
        Push-Location (Join-Path (Split-Path $PSScriptRoot -Parent) "frontend")
        try { Invoke-Step "generate TS entities" { npm run gen:api } } finally { Pop-Location }
    }
    "serve"   { & $venvPy -m uvicorn --factory cricinsights.entrypoints.api.main:create_app --reload --port 8000 }
    "e2e" {
        $frontend = Join-Path (Split-Path $PSScriptRoot -Parent) "frontend"
        Push-Location $frontend
        try {
            Invoke-Step "frontend build" { npm run build }
            Invoke-Step "playwright e2e" { npm run e2e }
        } finally { Pop-Location }
    }
    "check" {
        Invoke-Step "ruff check" { & $venvPy -m ruff check src tests }
        Invoke-Step "mypy --strict" { & $venvPy -m mypy }
        if (Test-Path ".importlinter") {
            Invoke-Step "lint-imports" { & (Join-Path $PSScriptRoot ".venv\Scripts\lint-imports.exe") }
        }
        Invoke-Step "pytest" { & $venvPy -m pytest }
        Write-Host "All checks passed." -ForegroundColor Green
    }
    default { Write-Host "Unknown command: $Command"; exit 2 }
}
