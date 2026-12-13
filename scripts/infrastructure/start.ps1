param()

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path `
    -Parent (Split-Path -Parent $PSScriptRoot)

Push-Location $ProjectRoot

try {
    & "$PSScriptRoot/preflight.ps1"

    $ComposeArgs = @(
        "compose",
        "--project-name", "efdeip",
        "--env-file", ".env",
        "--file", "infrastructure/docker/compose.yaml"
    )

    docker @ComposeArgs up `
        -d `
        --wait `
        --wait-timeout 240 `
        mysql kafka schema-registry

    if ($LASTEXITCODE -ne 0) {
        throw "Core infrastructure startup failed."
    }

    docker @ComposeArgs up -d seaweedfs

    if ($LASTEXITCODE -ne 0) {
        throw "Object storage startup failed."
    }

    python scripts/infrastructure/storage_bootstrap.py

    if ($LASTEXITCODE -ne 0) {
        throw "Object storage initialization failed."
    }

    docker @ComposeArgs ps -a

    Write-Host "[PASS] Infrastructure startup"
}
finally {
    Pop-Location
}