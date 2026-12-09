# Despliegue en AWS (us-east-1)

URL pública: **https://d1h2syuzohtixp.cloudfront.net**

| Recurso | Identificador |
| --- | --- |
| CloudFront | `E33FBHZPV5A2Y7` (`/*` → S3, `/api/*` y `/health` → EC2) |
| S3 frontend (privado, OAC) | `traza-web-238391222527` |
| S3 artefactos | `traza-deploy-238391222527` (`backend/traza-backend.tar.gz`, `scripts/bootstrap.sh`) |
| EC2 backend | `i-087eba42d44288160` (t3.micro, AL2023, IP elástica `32.193.70.222`) |
| RDS | `traza-db` (PostgreSQL 17, db.t3.micro, privada) |
| Security groups | `traza-ec2-sg` (80 solo desde CloudFront), `traza-rds-sg` (5432 solo desde `traza-ec2-sg`) |
| IAM | rol `traza-ec2-role` / perfil `traza-ec2-profile` (SSM, lectura de `/traza/*` y del bucket de artefactos) |
| Secretos (SSM Parameter Store) | `/traza/db_password`, `/traza/jwt_secret` (SecureString), `/traza/db_host`, `/traza/frontend_url` |

La instancia se administra con **SSM** (Session Manager / Run Command); no tiene SSH.
`bootstrap.sh` (este directorio) es el user data: instala Docker, agrega swap y crea
`/opt/traza/deploy.sh` y `/opt/traza/restore.sh`.

## Redesplegar el backend
1. `cd trazabilidad/backend && docker build -t traza-backend:latest . && docker save traza-backend:latest | gzip -1 > traza-backend.tar.gz`
2. Subir el archivo a `s3://traza-deploy-238391222527/backend/traza-backend.tar.gz`.
3. Ejecutar por SSM Run Command (`AWS-RunShellScript`) en la instancia: `/opt/traza/deploy.sh`
   (carga la imagen, aplica `alembic upgrade head` y reinicia el contenedor).

## Redesplegar el frontend
1. `cd trazabilidad/frontend && npx ng build` (usa `environment.prod.ts` con `apiUrl: '/api/v1'`).
2. Subir `dist/frontend/browser/*` a `s3://traza-web-238391222527/` con `Cache-Control: no-cache`.
3. Si se cambió algo cacheable, crear una invalidación `/*` en la distribución.

## Datos demo para pruebas
Ver `docs/GUIA_PRUEBAS_ANTIFRAUDE.md`. Resembrar por SSM:
`docker run --rm --env-file /opt/traza/backend.env traza-backend:latest python seed_antifraud_demo.py`

## Variables opcionales
Gemini, SMTP, Stripe y Blockchain no están configurados. Para habilitarlos, crear
parámetros `/traza/...` y agregarlos al `backend.env` que genera `/opt/traza/deploy.sh`.

## Costo aproximado
EC2 t3.micro (~US$8/mes) + RDS db.t3.micro 20 GB (~US$15/mes) + IP pública (~US$3.6/mes)
+ CloudFront/S3 (centavos con poco tráfico), salvo que aplique el free tier.
Para detener costos: borrar la distribución, la EC2, la IP elástica y la RDS.
