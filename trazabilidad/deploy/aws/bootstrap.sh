#!/bin/bash
# traza backend bootstrap (Amazon Linux 2023)
set -euxo pipefail
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile swap swap defaults 0 0' >> /etc/fstab
dnf install -y docker
systemctl enable --now docker
mkdir -p /opt/traza && chmod 700 /opt/traza

cat > /opt/traza/params.sh <<'EOF'
R=us-east-1
BUCKET=traza-deploy-238391222527
get() { aws ssm get-parameter --region "$R" --name "$1" --with-decryption --query Parameter.Value --output text; }
DBPASS=$(get /traza/db_password)
DBHOST=$(get /traza/db_host)
EOF

cat > /opt/traza/deploy.sh <<'EOF'
#!/bin/bash
# Pull the backend image from S3, migrate and (re)start the container.
set -euo pipefail
source /opt/traza/params.sh
JWT=$(get /traza/jwt_secret)
FRONT=$(get /traza/frontend_url)
aws s3 cp "s3://$BUCKET/backend/traza-backend.tar.gz" /opt/traza/img.tar.gz --region "$R" --only-show-errors
gunzip -c /opt/traza/img.tar.gz | docker load
umask 077
cat > /opt/traza/backend.env <<ENV
DATABASE_URL=postgresql+psycopg://traza_admin:${DBPASS}@${DBHOST}:5432/traza?sslmode=require
JWT_SECRET=${JWT}
ENVIRONMENT=production
FRONTEND_URL=${FRONT}
CORS_ORIGINS=${FRONT}
BLOCKCHAIN_ENABLED=false
ENV
docker run --rm --env-file /opt/traza/backend.env traza-backend:latest alembic upgrade head
docker rm -f traza-backend >/dev/null 2>&1 || true
docker run -d --name traza-backend --restart unless-stopped --log-opt max-size=10m \
  --env-file /opt/traza/backend.env -p 80:8000 traza-backend:latest
docker image prune -f >/dev/null
EOF

cat > /opt/traza/restore.sh <<'EOF'
#!/bin/bash
# One-time restore of the SQL dump into the empty RDS database.
set -euo pipefail
source /opt/traza/params.sh
aws s3 cp "s3://$BUCKET/db/dump.sql.gz" /opt/traza/dump.sql.gz --region "$R" --only-show-errors
gunzip -c /opt/traza/dump.sql.gz | docker run -i --rm -e PGPASSWORD="$DBPASS" -e PGSSLMODE=require \
  postgres:17-alpine psql -h "$DBHOST" -U traza_admin -d traza -q -v ON_ERROR_STOP=0 2>&1 | grep -i error | sort | uniq -c | head -20 || true
docker run --rm -e PGPASSWORD="$DBPASS" -e PGSSLMODE=require postgres:17-alpine \
  psql -h "$DBHOST" -U traza_admin -d traza -tAc "select count(*) from unidadproducto; select version_num from alembic_version;"
rm -f /opt/traza/dump.sql.gz
EOF
chmod 700 /opt/traza/*.sh
touch /opt/traza/bootstrap.done
