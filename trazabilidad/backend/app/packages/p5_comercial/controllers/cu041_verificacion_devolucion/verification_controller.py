"""CU-041 - Verificación antifraude de dispositivos devueltos."""
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.controllers.shared import (
    get_bolivia_now, get_client_ip, get_idusuariotenant, require_roles, resolve_tenant_id,
)
from app.db.session import get_db
from app.models.cu002_usuarios.user import User
from app.models.cu005_bitacora.bitacora import Bitacora
from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu013_actores_cadena.actor import ActorCadena
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.packages.p4_trazabilidad.models.cu021_eventos_transporte.transport_event import Alerta
from app.packages.p5_comercial.models.cu025_ventas.venta import Venta, VentaDetalle
from app.packages.p5_comercial.models.cu026_asignacion_unidades_venta.venta_unidad import VentaUnidad
from app.packages.p5_comercial.models.cu029_devoluciones.devolucion import Devolucion
from app.packages.p5_comercial.models.cu041_verificacion_devolucion.return_verification import (
    VerificacionDevolucion,
)
from app.packages.p5_comercial.views.cu025_ventas.sale_views import codigo_venta
from app.packages.p5_comercial.views.cu041_verificacion_devolucion.verification_views import (
    UnidadVendidaResponse, VentaBusquedaResponse, VerificacionHistorialItem,
    VerificacionResponse, VerificarDevolucionRequest,
)

# Distinct prefix: /returns/{iddevolucion} would shadow sub-paths of /returns.
router = APIRouter(prefix="/return-verification", tags=["Verificación antifraude de devoluciones (CU-041)"])

ROLES_VERIFICACION = ("AdministradorEmpresa", "GestorVentasPostventa")
requires_verificacion = require_roles(*ROLES_VERIFICACION)

_CODE_RE = re.compile(r"^(?:V-?)?0*(\d{1,9})$", re.IGNORECASE)


def normalize_identifier(value: Optional[str]) -> str:
    """Strip, upper-case and drop spaces/dashes so scanner input compares reliably."""
    return re.sub(r"[\s\-]", "", (value or "").strip()).upper()


class VerificationController:

    @staticmethod
    def _unidades_vendidas(db: Session, idventa: int) -> List[UnidadVendidaResponse]:
        rows = db.execute(
            select(UnidadProducto, VarianteProducto, Producto)
            .join(VentaUnidad, VentaUnidad.idunidad == UnidadProducto.idunidad)
            .join(VentaDetalle, VentaDetalle.idventadetalle == VentaUnidad.idventadetalle)
            .join(VarianteProducto, VarianteProducto.idvariante == UnidadProducto.idvariante)
            .join(Producto, Producto.idproducto == VarianteProducto.idproducto)
            .where(VentaDetalle.idventa == idventa)
            .order_by(UnidadProducto.idunidad)
        ).all()
        return [
            UnidadVendidaResponse(
                idunidad=u.idunidad, numeroserie=u.numeroserie, imei1=u.imei1, imei2=u.imei2,
                eid=u.eid, uuidpublico=u.uuidpublico,
                variante=" ".join(p for p in (prod.nombre, var.color, var.capacidad) if p),
                estado=str(u.estado) if u.estado else None,
            )
            for u, var, prod in rows
        ]

    @staticmethod
    def search_sale(db: Session, user: User, q: str) -> VentaBusquedaResponse:
        tenant_id = resolve_tenant_id(db, user)
        term = (q or "").strip()
        if not term:
            raise HTTPException(status_code=422, detail="Indique el código de venta o número de factura.")
        conditions = [func.lower(Venta.numerofactura) == term.lower()]
        match = _CODE_RE.match(term)
        if match:
            conditions.append(Venta.idventa == int(match.group(1)))
        venta = db.execute(
            select(Venta).where(Venta.idtenant == tenant_id, conditions[0] if len(conditions) == 1
                                else conditions[0] | conditions[1])
            .order_by(Venta.idventa).limit(1)
        ).scalar_one_or_none()
        if not venta:
            raise HTTPException(status_code=404, detail="No se encontró una venta con ese código o factura.")
        cliente = db.execute(
            select(ActorCadena.nombre).where(ActorCadena.idactor == venta.idcliente)
        ).scalar_one_or_none()
        return VentaBusquedaResponse(
            idventa=venta.idventa, codigo=codigo_venta(venta.idventa),
            numerofactura=venta.numerofactura, fechaventa=venta.fechaventa,
            estado=str(venta.estado), total=venta.total, clientenombre=cliente,
            unidades=VerificationController._unidades_vendidas(db, venta.idventa),
        )

    @staticmethod
    def verify(db: Session, user: User, request: Request,
               body: VerificarDevolucionRequest) -> VerificacionResponse:
        tenant_id = resolve_tenant_id(db, user)
        venta = db.execute(
            select(Venta).where(Venta.idventa == body.idventa, Venta.idtenant == tenant_id)
        ).scalar_one_or_none()
        if not venta:
            raise HTTPException(status_code=404, detail="La venta no existe en su empresa.")
        unidad = db.execute(
            select(UnidadProducto)
            .join(VentaUnidad, VentaUnidad.idunidad == UnidadProducto.idunidad)
            .join(VentaDetalle, VentaDetalle.idventadetalle == VentaUnidad.idventadetalle)
            .where(
                VentaDetalle.idventa == venta.idventa,
                UnidadProducto.idunidad == body.idunidad,
                UnidadProducto.idtenant == tenant_id,
            )
        ).scalar_one_or_none()
        if not unidad:
            raise HTTPException(status_code=404, detail="La unidad no pertenece a la venta indicada.")
        if body.iddevolucion is not None:
            dev = db.execute(
                select(Devolucion.iddevolucion).where(
                    Devolucion.iddevolucion == body.iddevolucion, Devolucion.idventa == venta.idventa
                )
            ).scalar_one_or_none()
            if dev is None:
                raise HTTPException(status_code=404, detail="La devolución no pertenece a la venta indicada.")

        # Compare normalized identifiers; the detail never echoes the stored values.
        diferencias = []
        if normalize_identifier(body.numeroserie) != normalize_identifier(unidad.numeroserie):
            diferencias.append("número de serie")
        esperados = {normalize_identifier(v) for v in (unidad.imei1, unidad.imei2) if v}
        if esperados and normalize_identifier(body.imei) not in esperados:
            diferencias.append("IMEI" if body.imei and body.imei.strip() else "IMEI (no ingresado)")

        coincide = not diferencias
        detalle = (
            "Los identificadores coinciden con los registrados en la venta original."
            if coincide else
            "No coinciden con el dispositivo vendido: " + ", ".join(diferencias) + "."
        )

        idalerta = None
        if not coincide:
            alerta = Alerta(
                idtenant=tenant_id, idunidad=unidad.idunidad, tipoalerta="fraude_devolucion",
                gravedad="alta", estado="pendiente", fechadeteccion=get_bolivia_now(),
                descripcion=(
                    f"Posible fraude en devolución de la venta {codigo_venta(venta.idventa)}: "
                    f"el dispositivo devuelto no coincide ({', '.join(diferencias)})."
                ),
            )
            db.add(alerta)
            db.flush()
            idalerta = alerta.idalerta

        registro = VerificacionDevolucion(
            idtenant=tenant_id, idventa=venta.idventa, idunidad=unidad.idunidad,
            iddevolucion=body.iddevolucion,
            numeroserieingresado=body.numeroserie.strip(),
            imeiingresado=(body.imei.strip() if body.imei and body.imei.strip() else None),
            coincide=coincide, detalle=detalle, idalerta=idalerta, idusuario=user.idusuario,
            fechaverificacion=get_bolivia_now(),
        )
        db.add(registro)
        db.flush()
        db.add(Bitacora(
            idusuariotenant=get_idusuariotenant(db, user),
            accion="VERIFICACION_DEVOLUCION_OK" if coincide else "VERIFICACION_DEVOLUCION_FALLIDA",
            entidad="VerificacionDevolucion", identidad=registro.idverificacion,
            ip=get_client_ip(request), fechahora=get_bolivia_now(),
        ))
        db.commit()
        return VerificacionResponse(
            idverificacion=registro.idverificacion, coincide=coincide,
            puede_continuar=coincide, detalle=detalle, idalerta=idalerta,
        )

    @staticmethod
    def history(db: Session, user: User, idventa: int) -> List[VerificacionHistorialItem]:
        tenant_id = resolve_tenant_id(db, user)
        venta = db.execute(
            select(Venta.idventa).where(Venta.idventa == idventa, Venta.idtenant == tenant_id)
        ).scalar_one_or_none()
        if venta is None:
            raise HTTPException(status_code=404, detail=f"Venta {idventa} no encontrada.")
        rows = db.execute(
            select(VerificacionDevolucion, UnidadProducto.numeroserie)
            .join(UnidadProducto, UnidadProducto.idunidad == VerificacionDevolucion.idunidad)
            .where(
                VerificacionDevolucion.idventa == idventa,
                VerificacionDevolucion.idtenant == tenant_id,
            )
            .order_by(VerificacionDevolucion.idverificacion.desc())
        ).all()
        return [
            VerificacionHistorialItem(
                idverificacion=v.idverificacion, idventa=v.idventa, idunidad=v.idunidad,
                numeroserie=serie, iddevolucion=v.iddevolucion,
                numeroserieingresado=v.numeroserieingresado, imeiingresado=v.imeiingresado,
                coincide=v.coincide, detalle=v.detalle, idalerta=v.idalerta,
                fechaverificacion=v.fechaverificacion,
            )
            for v, serie in rows
        ]


@router.get("/sales", response_model=VentaBusquedaResponse)
def search_sale_route(
    q: str = Query(..., min_length=1, max_length=60),
    db: Session = Depends(get_db),
    current_user: User = Depends(requires_verificacion),
):
    return VerificationController.search_sale(db, current_user, q)


@router.get("/sales/{idventa}/verifications", response_model=List[VerificacionHistorialItem])
def verification_history_route(
    idventa: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(requires_verificacion),
):
    return VerificationController.history(db, current_user, idventa)


@router.post("", response_model=VerificacionResponse)
def verify_route(
    body: VerificarDevolucionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requires_verificacion),
):
    return VerificationController.verify(db, current_user, request, body)
