"""CU-040 - Clone detection: flags units whose identifiers are already registered elsewhere."""
from typing import List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.models.cu021_eventos_transporte.transport_event import Alerta, EventoUnidad
from app.packages.p4_trazabilidad.models.cu040_deteccion_clonacion.clone_review import RevisionClonacion
from app.packages.p6_blockchain.models.cu033_blockchain.registro_blockchain import RegistroBlockchain

ESTADO_EN_REVISION = "en_revision"
_ETIQUETAS = {"numeroserie": "número de serie", "imei": "IMEI", "eid": "EID"}


def _norm(value: Optional[str]) -> Optional[str]:
    value = (value or "").strip().upper()
    return value or None


def unit_identifiers(unit: UnidadProducto) -> List[Tuple[str, str]]:
    """Distinct (tipoidentificador, normalized value) pairs of a unit."""
    pairs: List[Tuple[str, str]] = []
    for tipo, raw in (
        ("numeroserie", unit.numeroserie), ("imei", unit.imei1),
        ("imei", unit.imei2), ("eid", unit.eid),
    ):
        val = _norm(raw)
        if val and (tipo, val) not in pairs:
            pairs.append((tipo, val))
    return pairs


def _match_condition(tipo: str, valor: str):
    if tipo == "numeroserie":
        return func.upper(func.trim(UnidadProducto.numeroserie)) == valor
    if tipo == "imei":
        return or_(
            func.upper(func.trim(UnidadProducto.imei1)) == valor,
            func.upper(func.trim(UnidadProducto.imei2)) == valor,
        )
    return func.upper(func.trim(UnidadProducto.eid)) == valor


def find_matching_units(db: Session, unit: UnidadProducto, tipo: str, valor: str) -> List[UnidadProducto]:
    """Other units (any tenant) sharing the identifier. Callers must not expose other-tenant rows."""
    return list(db.execute(
        select(UnidadProducto).where(
            UnidadProducto.idunidad != unit.idunidad, _match_condition(tipo, valor)
        )
    ).scalars().all())


def count_blockchain_records(db: Session, unit_ids: List[int]) -> int:
    if not unit_ids:
        return 0
    return db.execute(
        select(func.count(func.distinct(RegistroBlockchain.idregistro)))
        .join(EventoUnidad, EventoUnidad.idevento == RegistroBlockchain.idevento)
        .where(EventoUnidad.idunidad.in_(unit_ids))
    ).scalar_one()


def detect_clones_for_unit(db: Session, unit: UnidadProducto, user_id: Optional[int] = None) -> List[RevisionClonacion]:
    """Create alert + review per duplicated identifier and mark the unit en_revision.

    Flushes only; the caller owns the commit.
    """
    # Imported lazily: app.controllers imports this module through unit_controller.
    from app.controllers.shared import get_bolivia_now

    created: List[RevisionClonacion] = []
    for tipo, valor in unit_identifiers(unit):
        matches = find_matching_units(db, unit, tipo, valor)
        if not matches:
            continue
        existing = db.execute(
            select(RevisionClonacion.idrevision).where(
                RevisionClonacion.idunidad == unit.idunidad,
                RevisionClonacion.tipoidentificador == tipo,
                RevisionClonacion.valoridentificador == valor,
            )
        ).first()
        # Any review (pending or resolved) is final for this identifier value: a
        # resolved outcome must not be reopened by later scans, checks or edits.
        if existing:
            continue

        misma = sum(1 for m in matches if m.idtenant == unit.idtenant)
        otras = len(matches) - misma
        bc = count_blockchain_records(db, [m.idunidad for m in matches])
        desc = (
            f"Posible clonación: el {_ETIQUETAS[tipo]} '{valor}' de la unidad {unit.numeroserie} "
            f"(ID: {unit.idunidad}) ya está registrado en otro dispositivo. "
            f"Coincidencias en la misma empresa: {misma}; en otras empresas: {otras}; "
            f"registros Blockchain asociados: {bc}."
        )
        alerta = Alerta(
            idtenant=unit.idtenant, idunidad=unit.idunidad, tipoalerta="clonacion_dispositivo",
            descripcion=desc, gravedad="critica" if bc > 0 else "alta",
            fechadeteccion=get_bolivia_now(), estado="pendiente",
        )
        db.add(alerta)
        db.flush()

        estado_previo = unit.estado
        if estado_previo == ESTADO_EN_REVISION:
            prev = db.execute(
                select(RevisionClonacion.estadoanteriorunidad).where(
                    RevisionClonacion.idunidad == unit.idunidad,
                    RevisionClonacion.estado == "pendiente",
                ).order_by(RevisionClonacion.idrevision)
            ).scalars().first()
            estado_previo = prev
        revision = RevisionClonacion(
            idtenant=unit.idtenant, idunidad=unit.idunidad, idalerta=alerta.idalerta,
            tipoidentificador=tipo, valoridentificador=valor,
            coincidenciasmismaempresa=misma, coincidenciasotrasempresas=otras,
            registrosblockchain=bc, estadoanteriorunidad=estado_previo,
            estado="pendiente", fechadeteccion=get_bolivia_now(),
        )
        db.add(revision)
        unit.estado = ESTADO_EN_REVISION
        db.flush()
        created.append(revision)
    return created
