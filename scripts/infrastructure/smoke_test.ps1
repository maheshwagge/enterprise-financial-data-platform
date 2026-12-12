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

    # --------------------------------------------
    # 1. Container health checks
    # --------------------------------------------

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

        if ($LASTEXITCODE -ne 0) {
            throw "Unable to inspect service: $Service"
        }

        if ($Health -ne "healthy") {
            throw "Unhealthy service: $Service"
        }

        Write-Host "[PASS] $Service health"
    }

    # --------------------------------------------
    # 2. MySQL authenticated query
    # --------------------------------------------

    $MySqlContainerId = docker @ComposeArgs ps -q mysql

    if ($LASTEXITCODE -ne 0 -or -not $MySqlContainerId) {
        throw "MySQL container unavailable."
    }

    $Sql = "SELECT COUNT(*) FROM infrastructure_metadata;"

    $MySqlCommand = 'export MYSQL_PWD=$MYSQL_PASSWORD; exec mysql --protocol=TCP -h 127.0.0.1 -u $MYSQL_USER -D $MYSQL_DATABASE -N'

    $Result = $Sql |
        docker exec -i $MySqlContainerId sh -c $MySqlCommand

    if ($LASTEXITCODE -ne 0) {
        throw "MySQL query failed."
    }

    $MetadataCount = 0

    if (-not [int]::TryParse(
        ($Result -join "").Trim(),
        [ref]$MetadataCount
    )) {
        throw "Invalid MySQL query response."
    }

    if ($MetadataCount -le 0) {
        throw "Infrastructure metadata is missing."
    }

    Write-Host "[PASS] MySQL authenticated query"
    Write-Host "[PASS] Infrastructure metadata count: $MetadataCount"

    # --------------------------------------------
    # 3. Kafka metadata
    # --------------------------------------------

    docker @ComposeArgs exec -T kafka `
        /opt/kafka/bin/kafka-topics.sh `
        --bootstrap-server kafka:9092 `
        --list

    if ($LASTEXITCODE -ne 0) {
        throw "Kafka metadata request failed."
    }

    Write-Host "[PASS] Kafka metadata request"

    # --------------------------------------------
    # 4. Schema Registry API
    # --------------------------------------------

    docker @ComposeArgs exec -T schema-registry `
        curl -fsS http://127.0.0.1:8081/subjects

    if ($LASTEXITCODE -ne 0) {
        throw "Schema Registry request failed."
    }

    Write-Host "[PASS] Schema Registry API"

    # --------------------------------------------
    # 5. Object storage validation
    # --------------------------------------------

    python scripts/infrastructure/storage_bootstrap.py `
        --check-only

    if ($LASTEXITCODE -ne 0) {
        throw "S3 validation failed."
    }

    # --------------------------------------------
    # 6. Final result
    # --------------------------------------------

    Write-Host ""
    Write-Host "========================================"
    Write-Host "[PASS] All infrastructure smoke checks"
    Write-Host "========================================"
}
finally {
    Pop-Location
}