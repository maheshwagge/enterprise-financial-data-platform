# Enterprise Financial Data Engineering and Intelligence Platform

**Project Code:** EFDEIP  
**Version:** 0.1.0  
**Domain:** Banking, Financial Services and FinTech  
**Status:** Engineering foundation — Sprint 2

## Overview

EFDEIP is a production-oriented data engineering reference project designed to ingest, process, validate, reconcile and serve financial data using batch and real-time streaming pipelines.

The project uses synthetic financial data and does not process actual banking transactions or real customer information.

## Business Objectives

- Centralize financial data from multiple source systems.
- Implement reliable batch and incremental ingestion.
- Enable real-time streaming and change data capture.
- Build Bronze, Silver and Gold data layers.
- Implement financial reconciliation and data quality controls.
- Deliver analytical datasets through Snowflake and dbt.
- Support business intelligence and machine learning feature datasets.
- Implement security, governance, monitoring and disaster recovery.

## Target Architecture

MySQL, REST APIs, CSV and JSON files, Kafka events  
→ Python ingestion and Debezium CDC  
→ S3-compatible Bronze storage  
→ PySpark and Delta Lake Silver processing  
→ Gold analytical datasets  
→ Snowflake Data Warehouse  
→ dbt analytical marts  
→ BI, analytics and ML feature consumption.

Apache Airflow will orchestrate batch workflows. Streaming applications will use independently managed execution and recovery mechanisms.

## Technology Stack

- Python 3.12
- SQL and MySQL
- Apache Kafka and Debezium
- Apache Spark and PySpark
- Apache Parquet and Delta Lake
- MinIO and AWS S3
- Snowflake and dbt
- Apache Airflow
- Pytest and Great Expectations
- Docker and Terraform
- Git and GitHub Actions
- Prometheus, Grafana and OpenLineage

Technologies beyond the initial Python foundation are planned and will be introduced in subsequent sprints.

## Repository Structure

- `src/efdeip/` — Application source code.
- `configs/` — Environment and pipeline configurations.
- `contracts/` — Versioned data contracts.
- `tests/` — Automated testing.
- `sql/` — Database schemas and SQL scripts.
- `infrastructure/` — Infrastructure definitions.
- `scripts/` — Development and operational utilities.
- `docs/` — Architecture, requirements and runbooks.
- `data/` — Local generated datasets, excluded from Git.
- `logs/` — Local application logs, excluded from Git.

## Prerequisites

- Python 3.12
- Git
- PowerShell
- VS Code
- Docker Desktop and WSL2 for upcoming infrastructure modules

## Initial Application Setup

```powershell
py -3.12 -m venv .venv

.\.venv\Scripts\python.exe -m pip install -e .
```

## Application Commands

```powershell
.\.venv\Scripts\python.exe -m efdeip --version

.\.venv\Scripts\python.exe -m efdeip info

.\.venv\Scripts\python.exe -m efdeip health
```

The initial health command validates the Python runtime only. External infrastructure health checks will be implemented in subsequent modules.

## Local Storage Bootstrap

Install the storage dependencies into the project environment before running the S3-compatible storage bootstrap:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[storage]"
.\.venv\Scripts\python.exe scripts\infrastructure\storage_bootstrap.py
```

## Configuration

The `.env.example` file defines the proposed configuration interface.

Local environment files must never be committed to Git. Actual service configuration and secret management will be implemented during the engineering foundation sprint.

## Development Workflow

1. Create a feature branch from `develop`.
2. Implement the assigned user story.
3. Execute relevant tests and validation.
4. Review implementation changes.
5. Merge approved changes into `develop`.
6. Promote validated releases into `main`.

## Security

- Use synthetic financial data.
- Never commit credentials or private keys.
- Apply least-privilege access.
- Maintain separate development and production configurations.
- Do not store sensitive payment authentication information.

## Project Roadmap

| Sprint | Capability |
|---|---|
| 1 | Requirements and architecture |
| 2 | Engineering foundation |
| 3 | Source systems and synthetic data |
| 4 | Batch ingestion |
| 5 | Bronze data lake |
| 6 | PySpark and medallion architecture |
| 7 | Kafka and CDC |
| 8 | Streaming processing |
| 9 | Snowflake warehouse |
| 10 | dbt analytical marts |
| 11 | Data quality and reconciliation |
| 12 | Airflow orchestration |
| 13 | Testing and optimization |
| 14 | Cloud infrastructure and CI/CD |
| 15 | Monitoring, security and governance |
| 16 | Production readiness |

## Current Scope

Module 2.1 initializes the repository, Python package and command-line interface. No external infrastructure deployment or financial data processing is included in this module.

## Configuration Management

EFDEIP uses strongly typed Pydantic configuration models
and environment-specific YAML files.

### Supported Environments

- development
- staging
- production

### Configuration Precedence

1. Explicit runtime overrides
2. Operating system environment variables
3. Local .env file (development only)
4. Environment-specific YAML
5. Base YAML
6. Model defaults

### Validate Application Configuration

python -m efdeip config --env development

### Validate Pipeline Configuration

python -m efdeip pipeline-config --file configs/pipelines/transactions.yaml

### Security

- Never commit .env files containing credentials.
- Secrets are represented using Pydantic SecretStr.
- Production configuration requires encrypted transport.
- Production secrets will be managed through cloud infrastructure.
- Configuration validation does not verify service connectivity.

## Structured Logging

EFDEIP uses structlog integrated with standard Python logging.

### Features

- Structured JSON logging
- Human-readable development logs
- UTC timestamps
- Correlation IDs
- Pipeline run IDs
- Batch-level context
- Context-local execution metadata
- Recursive sensitive-data redaction
- Sanitized exception logging
- Execution timing
- Rotating local log files

### Logging Configuration

Logging settings are defined in:

- configs/base.yaml
- configs/environments/development.yaml
- configs/environments/staging.yaml
- configs/environments/production.yaml

The application log level is controlled through LOG_LEVEL.

### Run Logging Demonstration

python scripts/logging_demo.py

### Logging Security

Never log raw financial records, passwords, tokens,
card details or customer PII.

Redaction is a secondary protection mechanism,
not permission to log sensitive data.

### Production Strategy

Production services emit JSON logs to standard error.
Centralized log collection will be configured during
the monitoring and infrastructure sprint.


# EFDEIP Database Connectivity Architecture

## 1. Document Information

- Project: EFDEIP
- Sprint: 2
- User Story: US-014
- Module: 2.6
- Status: Development validation

## 2. Objective

Provide a reusable, secure and resilient database
connectivity framework for financial data pipelines.

## 3. Technology Stack

- Python 3.13.12
- MySQL 8.4.5
- SQLAlchemy
- PyMySQL
- Pydantic
- Tenacity
- Pytest
- Docker Compose

## 4. Component Architecture

| Component | Responsibility |
|---|---|
| url_builder.py | Database URL construction |
| engine.py | Engine and pool configuration |
| connection.py | Connection lifecycle |
| session.py | ORM session management |
| transaction.py | Transaction boundaries |
| executor.py | Query and bulk execution |
| retry.py | Bounded transient retries |
| repository.py | Data access abstraction |
| health.py | Database health inspection |
| metrics.py | Connection pool metrics |
| exceptions.py | Database exception hierarchy |

## 5. Connection Management

The database engine is reusable within an application
process.

Connections and sessions must not be shared across
concurrent workers.

Connections are returned to the pool after use.

Pool pre-ping detects stale connections during checkout.

## 6. Transaction Management

Transactions commit after successful execution and
roll back when exceptions occur.

Bulk operations use a single transaction across all
batches.

Database retries must not blindly repeat writes when
the previous transaction outcome is unknown.

## 7. Security Controls

- Externalized credentials
- Password masking
- Parameterized SQL
- Hidden SQL parameters
- Disabled SQL echo
- Non-root application accounts
- Local development network restrictions
- TLS certificate verification support

Production TLS connectivity and least-privilege
role provisioning require additional validation.

## 8. Retry Strategy

Transient connection and concurrency failures may
be retried using bounded exponential backoff.

Permanent authentication, SQL syntax and integrity
errors are not retried automatically.

Only explicitly safe or idempotent operations
should be retried.

## 9. Financial Data Integrity

Financial amounts must use DECIMAL database types
and Python Decimal objects.

Bulk transactions must preserve atomicity.

Data reconciliation must verify record counts and
financial aggregates.

## 10. Testing Strategy

- Unit testing with SQLite and mocks
- MySQL integration testing
- Security testing
- Connection pool recovery testing
- Controlled infrastructure outage testing

Minimum unit coverage: 80%.

Actual test results must be recorded from the
executed validation reports.

## 11. Known Limitations

- Production TLS validation is pending.
- Production database roles are pending.
- Large-scale performance benchmarking is pending.
- Database schema migration tooling is pending.
- Automatic secret rotation is pending.

## 12. Future Extensions

- MySQL source extractors
- Incremental extraction
- Watermark repositories
- Pipeline metadata repositories
- Database schema migrations
- Snowflake connectivity
- CDC integration
- Database performance monitoring

## Maintainer

Mahesh

## License

License selection is pending. No open-source license is currently granted.