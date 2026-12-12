param()

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path `
    -Parent (Split-Path -Parent $PSScriptRoot)

Push-Location $ProjectRoot

try {
    if (-not (Test-Path ".env")) {
        throw "Missing .env file."
    }

    docker info --format '{{.ServerVersion}}'

    if ($LASTEXITCODE -ne 0) {
        throw "Docker engine unavailable."
    }

    python scripts/infrastructure/prepare_storage.py

    if ($LASTEXITCODE -ne 0) {
        throw "Storage configuration generation failed."
    }

    docker compose `
        --project-name efdeip `
        --env-file .env `
        --file infrastructure/docker/compose.yaml `
        config --quiet

    if ($LASTEXITCODE -ne 0) {
        throw "Compose configuration invalid."
    }

    Write-Host "[PASS] Infrastructure preflight"
}
finally {
    Pop-Location
}