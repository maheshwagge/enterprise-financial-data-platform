# EFDEIP Database Operations Runbook

## 1. Development Database

Host: 127.0.0.1
Port: 3309
Database: efdeip_control

Credentials are loaded from application configuration.

## 2. Connectivity Failure

Check Docker service status.

```powershell
docker ps --filter "name=efdeip"
```

Check TCP connectivity.

```powershell
Test-NetConnection 127.0.0.1 -Port 3309
```

Execute application connectivity validation.

```powershell
python scripts/database/connectivity_check.py
```

## 3. Authentication Failure

Verify:

- Configured username
- Secret availability
- Database account existence
- Authentication plugin compatibility
- Cryptography dependency
- TLS requirements

Never print passwords during troubleshooting.

## 4. Connection Pool Exhaustion

Inspect:

- Checked-out connections
- Pool size
- Maximum overflow
- Long-running transactions
- Unclosed sessions
- Unclosed streaming results

Do not increase pool size without investigating
connection leaks and database capacity.

## 5. Database Recovery

Start the existing MySQL service.

```powershell
docker compose --project-name efdeip --env-file .env --file infrastructure/docker/compose.yaml start mysql
```

Revalidate database connectivity.

Never remove persistent volumes during routine
database recovery.

## 6. Retry Exhaustion

Inspect the underlying exception category.

Do not retry permanent authentication failures,
invalid SQL or integrity violations.

Do not repeat writes when commit status is unknown.

## 7. Security Incident

- Stop the affected application.
- Restrict unauthorized access.
- Rotate affected credentials.
- Review audit and application logs.
- Restore connectivity using approved credentials.
- Document the incident.

## 8. Escalation

Escalate unresolved database availability,
security and financial integrity incidents to
the appropriate infrastructure or database owner.