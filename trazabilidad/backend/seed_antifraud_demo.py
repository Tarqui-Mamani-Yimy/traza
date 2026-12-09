"""Demo data for manual and E2E testing of CU-040 (clone detection) and CU-041 (return anti-fraud).

Idempotent: every run removes the previous demo rows (identified by the DEMO-AF prefix,
the 3599000000000xx IMEI range and the F-DEMO-* invoice numbers) and recreates them.

Usage (from trazabilidad/backend):
    python seed_antifraud_demo.py            # reset + create demo scenarios
    python seed_antifraud_demo.py --remove   # only remove demo rows
"""
import argparse
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import delete, or_, select

import app.models  # noqa: F401  (registers every mapper)
from app.controllers.shared import get_bolivia_now
from app.db.session import SessionLocal
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.models.cu021_eventos_transporte.transport_event import Alerta, EventoUnidad
from app.packages.p2_catalogo.models.cu006_productos_variantes.variant import VarianteProducto
from app.packages.p4_trazabilidad.models.cu040_deteccion_clonacion.clone_review import RevisionClonacion
from app.packages.p5_comercial.models.cu025_ventas.venta import Venta, VentaDetalle
from app.packages.p5_comercial.models.cu026_asignacion_unidades_venta.venta_unidad import VentaUnidad
from app.packages.p5_comercial.models.cu029_devoluciones.devolucion import Devolucion
from app.packages.p5_comercial.models.cu030_asignacion_devolucion.devolucion_unidad import DevolucionUnidad
from app.packages.p5_comercial.models.cu041_verificacion_devolucion.return_verification import VerificacionDevolucion
from app.packages.p6_blockchain.models.cu033_blockchain.registro_blockchain import RegistroBlockchain
from app.services.clone_detection_service import detect_clones_for_unit

SERIAL_PREFIX = "DEMO-AF-"
IMEI_PREFIX = "3599000000000"
INVOICE_PREFIX = "F-DEMO-"


def _demo_unit_filter():
    return or_(
        UnidadProducto.numeroserie.like(f"{SERIAL_PREFIX}%"),
        UnidadProducto.imei1.like(f"{IMEI_PREFIX}%"),
    )


def remove_demo(db) -> int:
    unit_ids = db.execute(select(UnidadProducto.idunidad).where(_demo_unit_filter())).scalars().all()
    sale_ids = db.execute(select(Venta.idventa).where(Venta.numerofactura.like(f"{INVOICE_PREFIX}%"))).scalars().all()
    if sale_ids:
        db.execute(delete(VerificacionDevolucion).where(VerificacionDevolucion.idventa.in_(sale_ids)))
        ret_ids = db.execute(select(Devolucion.iddevolucion).where(Devolucion.idventa.in_(sale_ids))).scalars().all()
        if ret_ids:
            db.execute(delete(DevolucionUnidad).where(DevolucionUnidad.iddevolucion.in_(ret_ids)))
            db.execute(delete(Devolucion).where(Devolucion.iddevolucion.in_(ret_ids)))
    if unit_ids:
        # Reviews opened on NON-demo units because they share an identifier with a demo unit
        # (e.g. after a manual scan): drop them and give those units their previous state back.
        values = set()
        for u in db.execute(select(UnidadProducto).where(UnidadProducto.idunidad.in_(unit_ids))).scalars():
            values.update(v for v in (u.numeroserie, u.imei1, u.imei2, u.eid) if v)
        linked = db.execute(select(RevisionClonacion).where(
            RevisionClonacion.valoridentificador.in_(values),
            RevisionClonacion.idunidad.notin_(unit_ids))).scalars().all()
        for rev in linked:
            unit = db.get(UnidadProducto, rev.idunidad)
            if unit and unit.estado == "en_revision":
                unit.estado = rev.estadoanteriorunidad or "disponible"
            alert_id = rev.idalerta
            db.delete(rev)
            db.flush()
            if alert_id:
                db.execute(delete(Alerta).where(Alerta.idalerta == alert_id))
        db.execute(delete(VerificacionDevolucion).where(VerificacionDevolucion.idunidad.in_(unit_ids)))
        db.execute(delete(RevisionClonacion).where(RevisionClonacion.idunidad.in_(unit_ids)))
        db.execute(delete(Alerta).where(Alerta.idunidad.in_(unit_ids)))
        db.execute(delete(VentaUnidad).where(VentaUnidad.idunidad.in_(unit_ids)))
    if sale_ids:
        db.execute(delete(VentaDetalle).where(VentaDetalle.idventa.in_(sale_ids)))
        db.execute(delete(Venta).where(Venta.idventa.in_(sale_ids)))
    if unit_ids:
        db.execute(delete(UnidadProducto).where(UnidadProducto.idunidad.in_(unit_ids)))
    return len(unit_ids)


def _unit(db, tenant_id, variante, serie, imei1=None, imei2=None, estado="disponible"):
    unit = UnidadProducto(idtenant=tenant_id, idvariante=variante.idvariante, numeroserie=serie,
                          imei1=imei1, imei2=imei2, estado=estado)
    db.add(unit)
    db.flush()
    return unit


def _sale(db, tenant_id, cliente, variante, factura, units, days_ago):
    precio = Decimal("1199.00")
    venta = Venta(idtenant=tenant_id, idcliente=cliente.idactor, total=precio * len(units), estado="entregada",
                  numerofactura=factura, fechaventa=get_bolivia_now() - timedelta(days=days_ago))
    db.add(venta)
    db.flush()
    det = VentaDetalle(idventa=venta.idventa, idvariante=variante.idvariante, cantidad=len(units),
                       preciounitario=precio, subtotal=precio * len(units))
    db.add(det)
    db.flush()
    for u in units:
        db.add(VentaUnidad(idventadetalle=det.idventadetalle, idunidad=u.idunidad))
        u.fechaventa = venta.fechaventa
    db.flush()
    return venta


def create_demo(db, tenant_id: int) -> list:
    cliente = db.execute(select(ActorCadena).where(ActorCadena.idtenant == tenant_id,
                                                   ActorCadena.tipoactor == "CONSUMIDOR")
                         .order_by(ActorCadena.idactor)).scalars().first()
    variante = db.execute(select(VarianteProducto).where(VarianteProducto.sku.like("IP16%"))
                          .order_by(VarianteProducto.idvariante)).scalars().first() \
        or db.execute(select(VarianteProducto).order_by(VarianteProducto.idvariante)).scalars().first()
    if not cliente or not variante:
        raise SystemExit("Missing a CONSUMIDOR actor or a product variant for the tenant.")
    bc_unit = db.execute(
        select(UnidadProducto).join(EventoUnidad, EventoUnidad.idunidad == UnidadProducto.idunidad)
        .join(RegistroBlockchain, RegistroBlockchain.idevento == EventoUnidad.idevento)
        .where(UnidadProducto.idtenant == tenant_id, UnidadProducto.imei1.isnot(None))
        .order_by(UnidadProducto.idunidad)).scalars().first()
    other_unit = db.execute(select(UnidadProducto).where(UnidadProducto.idtenant != tenant_id)
                            .order_by(UnidadProducto.idunidad)).scalars().first()

    rows = []
    # CU-040 scenarios: originals stay available, suspicious copies get a pending review.
    orig = _unit(db, tenant_id, variante, f"{SERIAL_PREFIX}ORIG-01", imei1=f"{IMEI_PREFIX}11")
    copy = _unit(db, tenant_id, variante, f"{SERIAL_PREFIX}CLON-01", imei1=f"{IMEI_PREFIX}11")
    detect_clones_for_unit(db, copy)
    rows.append(("CU-040", "IMEI duplicado en la misma empresa", f"{copy.numeroserie} (copia de {orig.numeroserie})",
                 f"IMEI {IMEI_PREFIX}11", "revisión pendiente, gravedad alta"))
    if other_unit:
        cross = _unit(db, tenant_id, variante, other_unit.numeroserie, imei1=f"{IMEI_PREFIX}21")
        detect_clones_for_unit(db, cross)
        rows.append(("CU-040", "Serie registrada en OTRA empresa", f"unidad #{cross.idunidad}",
                     f"Serie {other_unit.numeroserie}", "solo muestra el conteo de la otra empresa"))
    if bc_unit:
        bc = _unit(db, tenant_id, variante, f"{SERIAL_PREFIX}CLON-BC", imei1=bc_unit.imei1)
        detect_clones_for_unit(db, bc)
        rows.append(("CU-040", "Clona un equipo notarizado en Blockchain", bc.numeroserie,
                     f"IMEI {bc_unit.imei1}", "gravedad CRÍTICA + registros Blockchain"))
    manual = _unit(db, tenant_id, variante, f"{SERIAL_PREFIX}ORIG-02", imei1=f"{IMEI_PREFIX}41")
    rows.append(("CU-040", "Para probar a mano: crear una unidad con este IMEI", manual.numeroserie,
                 f"IMEI {IMEI_PREFIX}41", "la nueva unidad queda en_revision al guardarla"))

    # CU-041 scenarios: delivered sales with known identifiers.
    v1u = _unit(db, tenant_id, variante, f"{SERIAL_PREFIX}VTA-01", imei1=f"{IMEI_PREFIX}51", estado="vendido")
    v1 = _sale(db, tenant_id, cliente, variante, f"{INVOICE_PREFIX}0001", [v1u], 10)
    v2a = _unit(db, tenant_id, variante, f"{SERIAL_PREFIX}VTA-02A", imei1=f"{IMEI_PREFIX}61", estado="vendido")
    v2b = _unit(db, tenant_id, variante, f"{SERIAL_PREFIX}VTA-02B", imei1=f"{IMEI_PREFIX}62",
                imei2=f"{IMEI_PREFIX}63", estado="vendido")
    v2 = _sale(db, tenant_id, cliente, variante, f"{INVOICE_PREFIX}0002", [v2a, v2b], 8)
    v3u = _unit(db, tenant_id, variante, f"{SERIAL_PREFIX}VTA-03", imei1=f"{IMEI_PREFIX}71", estado="vendido")
    v3 = _sale(db, tenant_id, cliente, variante, f"{INVOICE_PREFIX}0003", [v3u], 5)
    for venta, units, uso in [(v1, [v1u], "verificar OK/fallido y aprobar"),
                              (v2, [v2a, v2b], "2 unidades: verificar solo una y ver el bloqueo"),
                              (v3, [v3u], "crear devolución SIN verificar -> aprobación bloqueada (409)")]:
        ids = "; ".join(f"#{u.idunidad} {u.numeroserie} IMEI {u.imei1}" for u in units)
        rows.append(("CU-041", uso, f"V-{venta.idventa:06d} / {venta.numerofactura}", ids, "venta entregada"))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tenant", type=int, default=1, help="tenant id (default 1 = login empresa 'demo')")
    parser.add_argument("--remove", action="store_true", help="only remove demo rows")
    args = parser.parse_args()
    db = SessionLocal()
    try:
        removed = remove_demo(db)
        rows = [] if args.remove else create_demo(db, args.tenant)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    print(f"Removed {removed} previous demo units.")
    for cu, caso, ref, ident, esperado in rows:
        print(f"[{cu}] {caso}\n    {ref} | {ident} | {esperado}")


if __name__ == "__main__":
    main()
