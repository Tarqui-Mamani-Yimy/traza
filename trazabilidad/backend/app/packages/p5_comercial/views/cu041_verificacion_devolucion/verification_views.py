"""CU-041 - Schemas for anti-fraud return verification."""
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class UnidadVendidaResponse(BaseModel):
    idunidad: int
    numeroserie: str
    imei1: Optional[str] = None
    imei2: Optional[str] = None
    eid: Optional[str] = None
    uuidpublico: str
    variante: Optional[str] = None
    estado: Optional[str] = None


class VentaBusquedaResponse(BaseModel):
    idventa: int
    codigo: str
    numerofactura: Optional[str] = None
    fechaventa: datetime
    estado: str
    total: Decimal
    clientenombre: Optional[str] = None
    unidades: List[UnidadVendidaResponse] = Field(default_factory=list)


class VerificarDevolucionRequest(BaseModel):
    idventa: int
    idunidad: int
    numeroserie: str = Field(..., min_length=1, max_length=100)
    imei: Optional[str] = Field(None, max_length=50)
    iddevolucion: Optional[int] = None


class VerificacionResponse(BaseModel):
    idverificacion: int
    coincide: bool
    puede_continuar: bool
    detalle: str
    idalerta: Optional[int] = None


class VerificacionHistorialItem(BaseModel):
    idverificacion: int
    idventa: int
    idunidad: int
    numeroserie: str
    iddevolucion: Optional[int] = None
    numeroserieingresado: str
    imeiingresado: Optional[str] = None
    coincide: bool
    detalle: Optional[str] = None
    idalerta: Optional[int] = None
    fechaverificacion: datetime
