-- ============================================================
-- EFDEIP database initialization
-- ============================================================

CREATE DATABASE IF NOT EXISTS efdeip_control
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE efdeip_control;

CREATE TABLE IF NOT EXISTS infrastructure_metadata (
    metadata_key VARCHAR(100) NOT NULL,
    metadata_value VARCHAR(255) NOT NULL,

    created_at DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    updated_at DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),

    PRIMARY KEY (metadata_key)
) ENGINE=InnoDB;

INSERT IGNORE INTO infrastructure_metadata (
    metadata_key,
    metadata_value
)
VALUES
    ('platform_name', 'EFDEIP'),
    ('schema_version', '0.1.0'),
    ('environment', 'development'),
    ('database_role', 'control');

SELECT
    metadata_key,
    metadata_value
FROM infrastructure_metadata;