param(
    [switch]$SkipSecurity
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot

$Python = Join-Path `
    $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Python virtual environment not found."
}

function Invoke-QualityGate {
    param(
        [string]$Name,
        [scriptblock]$Command
    )

    Write-Host "`nRunning: $Name" -ForegroundColor Cyan

    & $Command

    if ($LASTEXITCODE -ne 0) {
        throw "Quality gate failed: $Name"
    }

    Write-Host "[PASS] $Name" -ForegroundColor Green
}

Push-Location $ProjectRoot

try {
    Invoke-QualityGate "Python runtime" {
        & $Python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 13) else 1)"
    }

    Invoke-QualityGate "Dependency compatibility" {
        & $Python -m pip check
    }

    Invoke-QualityGate "Ruff linting" {
        & $Python -m ruff check src tests
    }

    Invoke-QualityGate "Ruff formatting" {
        & $Python -m ruff format --check src tests
    }

    Invoke-QualityGate "Static type checking" {
        & $Python -m mypy src
    }

    Invoke-QualityGate "Unit tests and coverage" {
        & $Python -m pytest `
            -m unit `
            --cov=efdeip `
            --cov-branch `
            --cov-report=term-missing `
            --cov-fail-under=80
    }

    if (-not $SkipSecurity) {
        Invoke-QualityGate "Bandit security analysis" {
            & $Python -m bandit -r src -c pyproject.toml
        }

        Invoke-QualityGate "Dependency security audit" {
            & $Python -m pip_audit
        }
    }
    else {
        Write-Warning "Security checks skipped."
    }

    Invoke-QualityGate "Application health" {
        & $Python -m efdeip health
    }

    Write-Host "`nALL REQUESTED QUALITY GATES PASSED" `
        -ForegroundColor Green
}
finally {
    Pop-Location
}