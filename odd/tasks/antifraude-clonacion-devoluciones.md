# Antifraud: clone detection + return verification

Objective: implement HU-1 (clone detection) and HU-2 (anti-fraud returns) in backend + web, then deploy to AWS.
Branch: `feature/antifraude-clonacion-devoluciones` · Delivery: ask-on-risk · Runner: `DATABASE_URL=postgresql+psycopg://postgres:traza@127.0.0.1:5435/traza .venv/bin/pytest tests/` (from `trazabilidad/backend`, local docker `traza-db`).

## Specs

### HU-1 — Clone detection (P4, new CU-040)
"Como administrador del sistema, quiero que la plataforma detecte automáticamente dispositivos Apple que presenten números IMEI, números de serie o códigos de identificación duplicados, para prevenir la comercialización de dispositivos falsificados y garantizar la autenticidad de los productos registrados."

- S1 "El sistema debe verificar que el IMEI y número de serie del dispositivo no estén asociados a otro dispositivo registrado." — checked automatically on unit create and on identifier update, across all tenants (other-tenant matches are counted, never exposed), plus a manual per-unit check and a tenant-wide scan.
- S2 "El sistema debe consultar los registros de trazabilidad almacenados en Blockchain." — count `registroblockchain` records (via `eventounidad`) of the matching units; shown in review details; notarized matches raise severity.
- S3 "Si detecta un identificador duplicado, debe generar una alerta de posible clonación." — `alerta.tipoalerta='clonacion_dispositivo'`.
- S4 "El dispositivo sospechoso debe quedar marcado para revisión." — `unidadproducto.estado='en_revision'` (blocks sale, since sale requires `disponible`), previous state stored.
- S5 "El administrador debe poder consultar los detalles de la alerta." — list + detail endpoints and web page.
- S6 "El sistema debe permitir registrar el resultado de la revisión del dispositivo." — `clon_confirmado` → unit `retirado`; `descartado` → unit restored to previous state; alert `resuelta`; Bitacora entry.
- "Resultado esperado: El sistema identifica posibles dispositivos clonados y alerta al administrador antes de que puedan ser comercializados como auténticos."

### HU-2 — Anti-fraud returns (P5, new CU-041)
- S7 "El sistema debe permitir buscar la venta mediante su código o número de factura." — sale code `V-000123` / `123` (derived from `idventa`); invoice number = new optional `venta.numerofactura` (assumption: sales had no invoice number; additive nullable column, no backfill).
- S8 "Debe recuperar los datos originales del dispositivo vendido." — units sold in the sale (serial, IMEI1/2, EID, variant).
- S9 "Debe permitir escanear o ingresar el IMEI y número de serie del dispositivo devuelto." — text inputs (barcode scanners act as keyboard).
- S10 "Debe comparar los identificadores con los datos registrados originalmente."
- S11 "Si los datos coinciden, debe permitir continuar con el proceso de devolución."
- S12 "Si los datos no coinciden, debe bloquear la aprobación automática y generar una alerta." — `alerta.tipoalerta='fraude_devolucion'`; `PATCH /returns/{id}/estado` to `aprobada`/`procesada` returns 409 unless every unit of the return has a latest matching verification (contract change requested by the HU).
- S13 "El sistema debe registrar el resultado de la verificación para mantener la trazabilidad." — table `verificaciondevolucion` + Bitacora.
- "Resultado esperado: Se garantiza que el dispositivo devuelto sea el mismo que fue vendido, reduciendo las pérdidas económicas ocasionadas por fraudes."

### Deployment
- S14 Deploy to AWS after both features ("una vez terminado esto quiero que hagas el despliegue en aws"), with help from `agy` (Neon model). Needs account/region/service authorization.

### Follow-up (2026-12-08)
- S15 "si, quiero que dejes poblado para hacer mis propias pruebas" — demo data for CU-040/CU-041 in tenant 1 (local + AWS), with a guide.
- S16 Keep the E2E tests in the repo (answer "si" to the offer).
- S17 Fix UI issues 2 and 3 found by E2E.
- S18 "si, en el mobile mas quiero que se haga" — mobile (Flutter) version of CU-041 with camera barcode scan + create/approve return, CU-040 review list/detail/resolve, readable alert type labels, app pointing to the AWS deployment.

## Tasks
- [x] T1 S3,S4,S7,S12,S13 foundation: migration + models — inline — 0bc06e4
- [x] T2 S1-S6 clone detection backend + web page — delegated (parallel writer) — 7317e93, fix 2c2d2cd
- [x] T3 S7-S13 return verification backend + web — delegated (parallel writer) — d5df1f7
- [x] T4 docs (HANDOFF, CURRENT_STATE, NEXT_STEPS, USE_CASES_MAP, ADR-017/018) — inline — d7edcc0
- [x] T5 S14 AWS deployment (EC2 + RDS + S3/CloudFront) — inline — 2dc646b; live at https://d1h2syuzohtixp.cloudfront.net

- [x] T6 S15 demo seed script (idempotent, --remove) run local + AWS — inline — 7ef7430
- [x] T7 S16 Playwright E2E suite in repo using the demo seed — inline — 7ef7430
- [x] T8 S17 UI fixes (EID wrap, selector reset) + lazy import fix — inline — 2e3ea29

- [x] T9 S18 shared mobile edits — inline — 359c9c4, a003d32
- [x] T10 S18 mobile CU-041 + scanner + tests — delegated — 70dff95
- [x] T11 S18 mobile CU-040 + tests — delegated — 88abb55

## Log
- L1 (2026-12-08) user request: "PRIMERO: Detección inteligente de dispositivos clonados y SEGUNDO:Sistema antifraude en devoluciones, ademas de que me pasaron lo siguiente, como HU pero desordenado, puedes filtrarlo por favor [HU texts quoted in Specs] ... una vez terminado esto quiero que hagas el despliegue en aws, en donde te abri un compañero en el que te puedes apoyar es agy con el modelo de Neon, ayudate con el"
- L2 baseline: local DB restored from `docs/informes/supabase_dump_completo.sql` into docker `traza-db` (127.0.0.1:5435); 252 passed. Existing data has 4 duplicated IMEIs (useful for scan demo).
- L3 route: T2/T3 are independent units with disjoint surfaces (P4 vs P5, separate frontend pages), launched in parallel after T1 foundation.
- L4 T1 done: commit 0bc06e4; migration d4e5f6a7b8c9 applied locally; suite 252 passed. Repo files are CRLF.
- L5 (2026-12-08) user decisions for S14: architecture "EC2 + RDS (Recommended)" (backend Docker on EC2, PostgreSQL on RDS restored from dump, frontend on S3 + CloudFront); credentials "Sí, us-east-1" (existing local AWS credentials, account 238391222527, IAM user agente-despliegues). Account already has unrelated EC2 i-06a55ec56a5bdde65 and RDS uml-db: do not touch them.
- L6 seam check: 278 passed + `ng build` OK. Independent verifier: S1-S13 PASS, migration up/down/up on isolated DB with unchanged counts, 9 probes passed.
- L7 native review (risk, reliability) on 0bc06e4..7317e93: consent granted; R3-001 CRITICAL (resolved reviews reopened by later scans) fixed with RED/GREEN regression test in 2c2d2cd (280 passed); targeted validation approved; acknowledged (review-534ff19089e04195). 8 non-blocking warnings left as follow-ups.
- L8 AWS: RDS traza-db restored (7697 units) + migration applied; EC2 i-087eba42d44288160 via SSM; CloudFront E33FBHZPV5A2Y7. Smoke: /health 200 db connected, SPA routes 200, API 401 without token, login + clone reviews + sale search OK, HTTP->HTTPS 301, direct EC2 blocked. agy (gemini-4-neon-high) reviewed deploy requirements (env vars, prod apiUrl, .dockerignore, health/debug endpoints).
- L9 native review (risk, resilience) on deploy slice 2dc646b..d7edcc0: consent granted, approved and acknowledged (review-b96621b917d336bd). Advisories: origin reachable from any CloudFront distribution (add secret origin header), PGPASSWORD on docker CLI in restore.sh, no rollback in deploy.sh, DB password not URL-encoded, restore errors swallowed.
- L10 (2026-12-08) user: "si, quiero que dejes poblado para hacer mis propias pruebas" → T6-T8.
- L11 E2E: ad-hoc 14/14 on clean local DB; repo suite 10/10 local, 9/9 on AWS (scan excluded so real units are not flagged). Seed reset verified idempotent and restores non-demo units flagged by a scan. Demo data reseeded on local + AWS after the runs. Pre-existing: protected routes redirect to /dashboard on direct load/F5.
- L12 RDD assess 54de85a..HEAD (2e3ea29, 7ef7430, docs): medium, review_due=false (under_budget); no native review started.
- L13 (2026-12-09) user: "si, en el mobile mas quiero que se haga" → T9-T11. Route: two independent units (disjoint files) in parallel; parent owns shared files.
- L14 mobile seam: flutter analyze no issues; flutter test 12/12; live read-only smoke test of both services against AWS OK; `flutter build apk --debug` OK. Camera scan not exercised on a physical device.
