param()

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path `
    -Parent (Split-Path -Parent $PSScriptRoot)

Push-Location $ProjectRoot

try {
    $ComposeArgs = @(
        "compose",
        "--project-name", "efdeip",
        "--env-file", ".env",
        "--file", "infrastructure/docker/compose.yaml"
    )

    foreach ($Service in @(
        "mysql",
        "kafka",
        "schema-registry"
    )) {
        $ContainerId = docker @ComposeArgs ps -q $Service

        if ($LASTEXITCODE -ne 0 -or -not $ContainerId) {
            throw "Container unavailable: $Service"
        }

        $Health = docker inspect `
            --format '{{.State.Health.Status}}' `
            $ContainerId

        if ($Health -ne "healthy") {
            throw "Unhealthy service: $Service"
        }

        Write-Host "[PASS] $Service health"
    }

    docker @ComposeArgs exec -T mysql sh -ec `
        'MYSQL_PWD="$MYSQL_PASSWORD" mysql -h 127.0.0.1 -u "$MYSQL_USER" "$MYSQL_DATABASE" -e "SELECT COUNT(*) FROM infrastructure_metadata"'

    if ($LASTEXITCODE -ne 0) {
        throw "MySQL query failed."
    }

    Write-Host "[PASS] MySQL authenticated query"

    docker @ComposeArgs exec -T kafka `
        /opt/kafka/bin/kafka-topics.sh `
        --bootstrap-server kafka:9092 `
        --list

    if ($LASTEXITCODE -ne 0) {
        throw "Kafka metadata request failed."
    }

    Write-Host "[PASS] Kafka metadata request"

    docker @ComposeArgs exec -T schema-registry `
        curl -fsS http://127.0.0.1:8081/subjects

    if ($LASTEXITCODE -ne 0) {
        throw "Schema Registry request failed."
    }

    Write-Host "[PASS] Schema Registry API"

    python scripts/infrastructure/storage_bootstrap.py `
        --check-only

    if ($LASTEXITCODE -ne 0) {
        throw "S3 validation failed."
    }

    Write-Host "[PASS] All infrastructure smoke checks"
}
finally {
    Pop-Location
}