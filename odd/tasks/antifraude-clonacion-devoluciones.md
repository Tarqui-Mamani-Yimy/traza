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

## Tasks
- [ ] T1 S3,S4,S7,S12,S13 foundation: migration (enum values, `venta.numerofactura`, `revisionclonacion`, `verificaciondevolucion`) + models — inline
- [ ] T2 S1-S6 clone detection backend + web page — delegated (parallel writer, disjoint surface)
- [ ] T3 S7-S13 return verification backend + web — delegated (parallel writer, disjoint surface)
- [ ] T4 docs (HANDOFF, CURRENT_STATE, NEXT_STEPS, USE_CASES_MAP, ADR) — inline
- [ ] T5 S14 AWS deployment — pending user authorization

## Log
- L1 (2026-12-08) user request: "PRIMERO: Detección inteligente de dispositivos clonados y SEGUNDO:Sistema antifraude en devoluciones, ademas de que me pasaron lo siguiente, como HU pero desordenado, puedes filtrarlo por favor [HU texts quoted in Specs] ... una vez terminado esto quiero que hagas el despliegue en aws, en donde te abri un compañero en el que te puedes apoyar es agy con el modelo de Neon, ayudate con el"
- L2 baseline: local DB restored from `docs/informes/supabase_dump_completo.sql` into docker `traza-db` (127.0.0.1:5435); 252 passed. Existing data has 4 duplicated IMEIs (useful for scan demo).
- L3 route: T2/T3 are independent units with disjoint surfaces (P4 vs P5, separate frontend pages), launched in parallel after T1 foundation.
