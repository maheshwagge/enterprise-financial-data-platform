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

## Maintainer

Mahesh

## License

License selection is pending. No open-source license is currently granted.