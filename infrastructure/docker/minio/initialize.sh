#!/bin/sh

set -eu

echo "Waiting for MinIO readiness..."

attempt=0

until mc alias set \
    local \
    http://minio:9000 \
    "$MINIO_ROOT_USER" \
    "$MINIO_ROOT_PASSWORD" >/dev/null 2>&1 &&
    mc ready local >/dev/null 2>&1
do
    attempt=$((attempt + 1))

    if [ "$attempt" -ge 60 ]; then
        echo "MinIO readiness timeout."
        exit 1
    fi

    sleep 2
done

echo "Creating EFDEIP buckets..."

mc mb --ignore-existing local/efdeip-bronze
mc mb --ignore-existing local/efdeip-silver
mc mb --ignore-existing local/efdeip-gold
mc mb --ignore-existing local/efdeip-system

echo "Disabling anonymous access..."

mc anonymous set none local/efdeip-bronze
mc anonymous set none local/efdeip-silver
mc anonymous set none local/efdeip-gold
mc anonymous set none local/efdeip-system

echo "Configuring application policy..."

mc admin policy create \
    local \
    efdeip-app \
    /bootstrap/policies/efdeip-app.json

echo "Configuring application identity..."

mc admin user add \
    local \
    "$S3_ACCESS_KEY" \
    "$S3_SECRET_KEY"

mc admin policy attach \
    local \
    efdeip-app \
    --user "$S3_ACCESS_KEY"

echo "Validating application access..."

mc alias set \
    app \
    http://minio:9000 \
    "$S3_ACCESS_KEY" \
    "$S3_SECRET_KEY" >/dev/null

mc ls app/efdeip-bronze
mc ls app/efdeip-silver
mc ls app/efdeip-gold
mc ls app/efdeip-system

echo "MinIO initialization completed."