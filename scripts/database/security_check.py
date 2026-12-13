"""Inspect EFDEIP MySQL database security controls."""

from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from efdeip.core.config import get_settings
from efdeip.database.engine import create_database_engine
from efdeip.database.url_builder import build_mysql_url

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "configs"


def main() -> int:
    """Execute database security checks."""

    settings = get_settings(config_dir=CONFIG_DIR)
    mysql = settings.mysql

    url = build_mysql_url(
        host=mysql.host,
        port=mysql.port,
        database=mysql.database,
        username=mysql.user,
        password=mysql.password,
    )

    if mysql.ssl_enabled:
        print("[FAIL] TLS-enabled configuration requires an explicitly configured CA certificate.")
        return 1

    engine = create_database_engine(
        url,
        pool_size=mysql.pool_size,
        max_overflow=mysql.max_overflow,
        connect_timeout=mysql.connect_timeout,
        pool_recycle=mysql.pool_recycle,
        ssl_enabled=mysql.ssl_enabled,
    )

    failures: list[str] = []

    try:
        with engine.connect() as connection:
            identity = (
                connection.execute(
                    text(
                        """
                    SELECT
                        CURRENT_USER() AS authenticated_user,
                        DATABASE() AS database_name,
                        VERSION() AS server_version
                    """
                    )
                )
                .mappings()
                .one()
            )

            authenticated_user = str(identity["authenticated_user"])

            print(
                "[INFO] Authenticated user:",
                authenticated_user,
            )

            print(
                "[INFO] Database:",
                identity["database_name"],
            )

            print(
                "[INFO] MySQL version:",
                identity["server_version"],
            )

            account_name = authenticated_user.split("@", 1)[0]

            if account_name.lower() == "root":
                failures.append("Application is connected as root.")
            else:
                print("[PASS] Non-root database account")

            if account_name != mysql.user:
                failures.append("Authenticated account does not match configuration.")

            if identity["database_name"] != mysql.database:
                failures.append("Connected database does not match configuration.")
            else:
                print("[PASS] Expected database selected")

            if engine.hide_parameters:
                print("[PASS] SQL parameter hiding enabled")
            else:
                failures.append("SQL parameter hiding is disabled.")

            if engine.echo is False:
                print("[PASS] SQL echo disabled")
            else:
                failures.append("SQL echo is enabled.")

            local_infile = connection.execute(text("SHOW VARIABLES LIKE 'local_infile'")).one()

            if str(local_infile[1]).upper() == "OFF":
                print("[PASS] LOCAL INFILE disabled")
            else:
                failures.append("LOCAL INFILE is enabled.")

            ssl_status = connection.execute(text("SHOW SESSION STATUS LIKE 'Ssl_cipher'")).one()

            cipher = str(ssl_status[1])

            if cipher:
                print("[INFO] Active TLS cipher:", cipher)
            else:
                print("[WARN] Current connection is not encrypted using TLS.")

            grants = connection.execute(text("SHOW GRANTS FOR CURRENT_USER")).scalars().all()

            print("\nDatabase grants:")

            for grant in grants:
                print(f"  {grant}")

                normalized = str(grant).upper()

                if "ALL PRIVILEGES ON *.*" in normalized or "WITH GRANT OPTION" in normalized:
                    failures.append("Potential excessive database privileges.")

        if failures:
            print("\nSecurity validation failures:")

            for failure in failures:
                print(f"[FAIL] {failure}")

            return 1

        print("\n[PASS] Development database security checks completed.")

        print("[INFO] Manual privilege review and production TLS validation are still required.")

        return 0

    except SQLAlchemyError as exc:
        print(
            "[FAIL] Database security inspection failed:",
            type(exc).__name__,
        )

        return 1

    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
