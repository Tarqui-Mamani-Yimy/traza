# Guía de pruebas: Clonados (CU-040) y Antifraude en devoluciones (CU-041)

**Dónde:** https://d1h2syuzohtixp.cloudfront.net (AWS) o `http://localhost:4200` (local).
**Login:** Empresa `demo` · `admin@trazabilidad.com` · `Admin123!` (iStore Bolivia, tenant 1).

> Abrí las páginas desde el menú superior. Si recargás (F5) una página interna, la app vuelve al dashboard (comportamiento previo de la app).

## Datos demo cargados

Los crea `trazabilidad/backend/seed_antifraud_demo.py`. Todo lo demo usa el prefijo `DEMO-AF-`, IMEIs `3599000000000xx` y facturas `F-DEMO-000x`.

### CU-040 · Menú "Clonación (CU-040)"
| Caso | Unidad | Identificador | Qué vas a ver |
| --- | --- | --- | --- |
| IMEI duplicado en la misma empresa | `DEMO-AF-CLON-01` (copia de `DEMO-AF-ORIG-01`) | IMEI `359900000000011` | Revisión pendiente, gravedad alta, coincidencia listada |
| Serie registrada en **otra** empresa | unidad con serie `DEMO-2-SN-001` | Serie `DEMO-2-SN-001` | Solo el conteo de la otra empresa (sin datos, por privacidad) |
| Clon de un equipo notarizado | `DEMO-AF-CLON-BC` | IMEI `351100000001` | Gravedad **crítica** y registros Blockchain del original |

Pruebas sugeridas:
1. **Ver detalle** de cada revisión.
2. Resolver una como **Descartado**: la unidad vuelve a `disponible` y la alerta queda resuelta.
3. Resolver otra como **Clon confirmado**: la unidad pasa a `retirado`.
4. **Escanear inventario**: además encuentra 4 unidades reales con IMEI duplicado. Una revisión resuelta no se reabre.
5. **Detección automática:** en "Unidades (Serial/IMEI)" creá una unidad con IMEI `359900000000041` (ya lo usa `DEMO-AF-ORIG-02`). Se guarda en estado `en_revision` y aparece una revisión nueva.
6. En "Ventas" intentá vender una unidad `en_revision`: el sistema lo rechaza.
7. En "Alertas (CU-024)" las alertas aparecen como "Posible clonación".

### CU-041 · Menú "Postventa" → pestaña "Verificación antifraude (CU-041)"
| Factura | Unidad(es) vendida(s) | Para probar |
| --- | --- | --- |
| `F-DEMO-0001` | `DEMO-AF-VTA-01` · IMEI `359900000000051` | Verificación fallida y luego exitosa, crear devolución y aprobarla |
| `F-DEMO-0002` | `DEMO-AF-VTA-02A` · IMEI `359900000000061`<br>`DEMO-AF-VTA-02B` · IMEI `359900000000062` (IMEI2 `359900000000063`) | Devolver las 2 unidades verificando solo una: la aprobación queda bloqueada |
| `F-DEMO-0003` | `DEMO-AF-VTA-03` · IMEI `359900000000071` | Crear la devolución **sin** verificar: al aprobar sale "Aprobación bloqueada" |

Pruebas sugeridas:
1. Buscar por factura (`F-DEMO-0001`) o por código de venta (`V-0xxxxx`, que se muestra en el resultado).
2. Ingresar una serie falsa: aparece "No coincide: aprobación bloqueada, alerta generada" y una alerta "Fraude en devolución".
3. Ingresar la serie real, aunque sea en minúsculas o con espacios en el IMEI: aparece "Coincide" y **Continuar con la devolución** precarga el formulario.
4. En la pestaña Devoluciones, cambiar el estado a `aprobada`. Funciona solo si cada unidad tiene una verificación exitosa.

## En la app móvil (Flutter)
La app apunta por defecto a AWS. En el login, el ícono de servidor permite elegir "AWS (CloudFront)", USB, Wi-Fi o Emulador. Entrá con las mismas credenciales.
- **Detección de Clonados (CU-040):** tarjeta en el dashboard (roles Admin, Gestor de Operaciones y Auditor). Tiene filtros por estado, detalle y, solo para el Admin, "Escanear inventario" y el formulario para resolver.
- **Verificación Antifraude (CU-041):** tarjeta en el dashboard (roles Admin y Gestor de Ventas/Postventa).
  1. Buscá `F-DEMO-0001` y elegí la unidad.
  2. Usá el botón de cámara de cada campo para escanear el código de barras de la serie o del IMEI, o escribilos a mano.
  3. Si coincide, tocá **Registrar devolución** y después **Aprobar devolución**.
  4. Con `F-DEMO-0002`, verificando solo una unidad, la aprobación muestra el bloqueo (409).
  5. Para probar el escáner sin caja real, generá en la PC un código de barras Code128 con el texto `DEMO-AF-VTA-01` (cualquier generador online) y escanealo desde la pantalla.

## Volver a empezar

Para resetear solo los datos demo (borra y recrea todo lo `DEMO-AF-`; el resto queda igual):
- **Local** (desde `trazabilidad/backend`):
  `DATABASE_URL=postgresql+psycopg://postgres:traza@127.0.0.1:5435/traza .venv/bin/python seed_antifraud_demo.py`
- **AWS**: SSM Run Command (`AWS-RunShellScript`) sobre `i-087eba42d44288160`:
  `docker run --rm --env-file /opt/traza/backend.env traza-backend:latest python seed_antifraud_demo.py`
- Agregá `--remove` para borrar los datos demo sin recrearlos.

## Pruebas automáticas (Playwright)

Desde `trazabilidad/frontend`, con los datos demo recién sembrados:
- **Local:** backend en `:8000` y `ng serve` en `:4200`, luego `npm run e2e`.
- **AWS:** `E2E_BASE_URL=https://d1h2syuzohtixp.cloudfront.net E2E_API_URL=/api/v1 npx playwright test --grep-invert "inventory scan"`.
  El filtro evita escanear y marcar unidades reales.
- La primera vez instalá el navegador con `npx playwright install chromium`.
- Volvé a sembrar después: las pruebas resuelven revisiones y crean devoluciones.
