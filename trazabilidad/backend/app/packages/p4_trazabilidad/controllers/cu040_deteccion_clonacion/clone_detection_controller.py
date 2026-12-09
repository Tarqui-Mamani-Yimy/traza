"""CU-040 - Detección de clonación de dispositivos (HU-1 antifraude)."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.controllers.shared import (
    get_bolivia_now, get_client_ip, get_idusuariotenant, require_roles, resolve_tenant_id,
)
from app.db.session import get_db
from app.models.cu002_usuarios.user import User
from app.models.cu005_bitacora.bitacora import Bitacora
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.models.cu021_eventos_transporte.transport_event import Alerta, EventoUnidad
from app.packages.p4_trazabilidad.models.cu040_deteccion_clonacion.clone_review import (
    ESTADOS_REVISION, RevisionClonacion,
)
from app.packages.p4_trazabilidad.views.cu040_deteccion_clonacion.clone_views import (
    AlertInfo, BlockchainRecordInfo, MatchInfo, ResolveReviewRequest, ReviewDetail,
    ReviewSummary, ScanResponse, UnitInfo,
)
from app.packages.p6_blockchain.models.cu033_blockchain.registro_blockchain import RegistroBlockchain
from app.services.clone_detection_service import detect_clones_for_unit, find_matching_units

router = APIRouter(prefix="/clone-detection", tags=["Detección de Clonación (CU-040)"])

ROLES_ESCRITURA = ("SuperAdministrador", "AdministradorEmpresa")
ROLES_LECTURA = ROLES_ESCRITURA + ("GestorOperaciones", "Auditor")

requires_escritura = require_roles(*ROLES_ESCRITURA)
requires_lectura = require_roles(*ROLES_LECTURA)


def _bitacora(db: Session, user: User, accion: str, identidad: int, ip: str) -> None:
    db.add(Bitacora(
        idusuariotenant=get_idusuariotenant(db, user), accion=accion,
        entidad="RevisionClonacion", identidad=identidad, ip=ip, fechahora=get_bolivia_now(),
    ))


def _get_revision(db: Session, tenant_id: int, idrevision: int) -> RevisionClonacion:
    rev = db.execute(
        select(RevisionClonacion).where(
            RevisionClonacion.idrevision == idrevision, RevisionClonacion.idtenant == tenant_id
        )
    ).scalar_one_or_none()
    if not rev:
        raise HTTPException(status_code=404, detail=f"Revisión {idrevision} no encontrada.")
    return rev


def _summary(rev: RevisionClonacion, serie: Optional[str]) -> ReviewSummary:
    return ReviewSummary(
        idrevision=rev.idrevision, idunidad=rev.idunidad, numeroserie=serie,
        tipoidentificador=rev.tipoidentificador, valoridentificador=rev.valoridentificador,
        coincidencias_misma_empresa=rev.coincidenciasmismaempresa,
        coincidencias_otras_empresas=rev.coincidenciasotrasempresas,
        registros_blockchain=rev.registrosblockchain, idalerta=rev.idalerta, estado=rev.estado,
        fechadeteccion=rev.fechadeteccion, fecharesolucion=rev.fecharesolucion,
    )


@router.post("/scan", response_model=ScanResponse)
def scan_inventory(
    db: Session = Depends(get_db), current_user: User = Depends(requires_escritura)
):
    """Analiza todas las unidades de la empresa en busca de identificadores duplicados."""
    tenant_id = resolve_tenant_id(db, current_user)
    units = db.execute(
        select(UnidadProducto).where(UnidadProducto.idtenant == tenant_id).order_by(UnidadProducto.idunidad)
    ).scalars().all()
    creadas = 0
    for unit in units:
        creadas += len(detect_clones_for_unit(db, unit, current_user.idusuario))
    db.commit()
    return ScanResponse(unidades_analizadas=len(units), revisiones_creadas=creadas)


@router.post("/units/{idunidad}/check", response_model=ScanResponse)
def check_unit(
    idunidad: int, db: Session = Depends(get_db), current_user: User = Depends(requires_escritura)
):
    """Verifica los identificadores de una unidad contra el resto de unidades registradas."""
    tenant_id = resolve_tenant_id(db, current_user)
    unit = db.execute(
        select(UnidadProducto).where(UnidadProducto.idunidad == idunidad, UnidadProducto.idtenant == tenant_id)
    ).scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail=f"Unidad {idunidad} no encontrada.")
    creadas = detect_clones_for_unit(db, unit, current_user.idusuario)
    db.commit()
    return ScanResponse(unidades_analizadas=1, revisiones_creadas=len(creadas))


@router.get("/reviews", response_model=List[ReviewSummary])
def list_reviews(
    estado: Optional[str] = Query(None),
    db: Session = Depends(get_db), current_user: User = Depends(requires_lectura),
):
    tenant_id = resolve_tenant_id(db, current_user)
    query = (
        select(RevisionClonacion, UnidadProducto.numeroserie)
        .join(UnidadProducto, UnidadProducto.idunidad == RevisionClonacion.idunidad)
        .where(RevisionClonacion.idtenant == tenant_id)
    )
    if estado and estado.strip():
        if estado.strip() not in ESTADOS_REVISION:
            raise HTTPException(status_code=422, detail=f"Estado inválido. Valores: {', '.join(ESTADOS_REVISION)}.")
        query = query.where(RevisionClonacion.estado == estado.strip())
    rows = db.execute(query.order_by(RevisionClonacion.idrevision.desc())).all()
    return [_summary(rev, serie) for rev, serie in rows]


@router.get("/reviews/{idrevision}", response_model=ReviewDetail)
def get_review(
    idrevision: int, db: Session = Depends(get_db), current_user: User = Depends(requires_lectura)
):
    tenant_id = resolve_tenant_id(db, current_user)
    rev = _get_revision(db, tenant_id, idrevision)
    unit = db.get(UnidadProducto, rev.idunidad)
    alerta = db.get(Alerta, rev.idalerta) if rev.idalerta else None
    variante = db.get(VarianteProducto, unit.idvariante)
    variante_txt = " ".join(x for x in (
        getattr(variante, "sku", None), getattr(variante, "color", None), getattr(variante, "capacidad", None)
    ) if x) or None

    matches = find_matching_units(db, unit, rev.tipoidentificador, rev.valoridentificador)
    misma = [m for m in matches if m.idtenant == tenant_id]
    otras = len(matches) - len(misma)

    ids = [unit.idunidad] + [m.idunidad for m in misma]
    bc_rows = db.execute(
        select(EventoUnidad.idunidad, RegistroBlockchain)
        .join(RegistroBlockchain, RegistroBlockchain.idevento == EventoUnidad.idevento)
        .where(EventoUnidad.idunidad.in_(ids))
        .order_by(RegistroBlockchain.idregistro)
    ).all()

    return ReviewDetail(
        idrevision=rev.idrevision, estado=rev.estado, tipoidentificador=rev.tipoidentificador,
        valoridentificador=rev.valoridentificador, estadoanteriorunidad=rev.estadoanteriorunidad,
        observacion=rev.observacion, idusuarioresolutor=rev.idusuarioresolutor,
        fechadeteccion=rev.fechadeteccion, fecharesolucion=rev.fecharesolucion,
        alerta=AlertInfo(
            idalerta=alerta.idalerta, gravedad=str(alerta.gravedad),
            descripcion=alerta.descripcion, estado=str(alerta.estado),
        ) if alerta else None,
        unidad=UnitInfo(
            idunidad=unit.idunidad, numeroserie=unit.numeroserie, imei1=unit.imei1, imei2=unit.imei2,
            eid=unit.eid, estado=str(unit.estado) if unit.estado else None,
            idvariante=unit.idvariante, variante=variante_txt,
        ),
        coincidencias_misma_empresa=[
            MatchInfo(idunidad=m.idunidad, numeroserie=m.numeroserie, estado=str(m.estado) if m.estado else None)
            for m in misma
        ],
        coincidencias_otras_empresas=otras,
        registros_blockchain=[
            BlockchainRecordInfo(
                idunidad=idu, txhash=r.txhash, payloadhash=r.payloadhash,
                estado=str(r.estado) if r.estado else None, network=r.network, fechaenvio=r.fechaenvio,
            ) for idu, r in bc_rows
        ],
    )


@router.patch("/reviews/{idrevision}", response_model=ReviewSummary)
def resolve_review(
    idrevision: int, data: ResolveReviewRequest, request: Request,
    db: Session = Depends(get_db), current_user: User = Depends(requires_escritura),
):
    """Registra el resultado de la revisión (CU-040, S6)."""
    tenant_id = resolve_tenant_id(db, current_user)
    rev = _get_revision(db, tenant_id, idrevision)
    if rev.estado != "pendiente":
        raise HTTPException(status_code=409, detail=f"La revisión ya fue resuelta ({rev.estado}).")

    ahora = get_bolivia_now()
    rev.estado = data.resultado
    rev.observacion = data.observacion.strip()
    rev.fecharesolucion = ahora
    rev.idusuarioresolutor = current_user.idusuario
    if rev.idalerta:
        alerta = db.get(Alerta, rev.idalerta)
        if alerta:
            alerta.estado = "resuelta"
            alerta.fecharesolucion = ahora
            alerta.idusuarioresolutor = current_user.idusuario

    unit = db.get(UnidadProducto, rev.idunidad)
    db.flush()
    if data.resultado == "clon_confirmado":
        unit.estado = "retirado"
    else:
        otras_pendientes = db.execute(
            select(RevisionClonacion.idrevision).where(
                RevisionClonacion.idunidad == rev.idunidad,
                RevisionClonacion.estado == "pendiente",
                RevisionClonacion.idrevision != rev.idrevision,
            )
        ).first()
        if not otras_pendientes and unit.estado == "en_revision":
            unit.estado = rev.estadoanteriorunidad or "disponible"
    _bitacora(db, current_user, f"RESOLVER_CLONACION_{data.resultado.upper()}", rev.idrevision, get_client_ip(request))
    db.commit()
    db.refresh(rev)
    return _summary(rev, unit.numeroserie)
