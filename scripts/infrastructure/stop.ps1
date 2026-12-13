param()

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path `
    -Parent (Split-Path -Parent $PSScriptRoot)

Push-Location $ProjectRoot

try {
    docker compose `
        --project-name efdeip `
        --env-file .env `
        --file infrastructure/docker/compose.yaml `
        stop

    if ($LASTEXITCODE -ne 0) {
        throw "Infrastructure shutdown failed."
    }

    Write-Host "[PASS] EFDEIP infrastructure stopped."
    Write-Host "Persistent volumes preserved."
}
finally {
    Pop-Location
}