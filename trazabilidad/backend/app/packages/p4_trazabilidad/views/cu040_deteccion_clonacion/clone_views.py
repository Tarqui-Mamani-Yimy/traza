from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ScanResponse(BaseModel):
    unidades_analizadas: int
    revisiones_creadas: int


class ResolveReviewRequest(BaseModel):
    resultado: Literal["clon_confirmado", "descartado"]
    observacion: str = Field(..., min_length=3, max_length=1000)


class ReviewSummary(BaseModel):
    idrevision: int
    idunidad: int
    numeroserie: Optional[str] = None
    tipoidentificador: str
    valoridentificador: str
    coincidencias_misma_empresa: int
    coincidencias_otras_empresas: int
    registros_blockchain: int
    idalerta: Optional[int] = None
    estado: str
    fechadeteccion: datetime
    fecharesolucion: Optional[datetime] = None


class AlertInfo(BaseModel):
    idalerta: int
    gravedad: str
    descripcion: str
    estado: str


class UnitInfo(BaseModel):
    idunidad: int
    numeroserie: str
    imei1: Optional[str] = None
    imei2: Optional[str] = None
    eid: Optional[str] = None
    estado: Optional[str] = None
    idvariante: int
    variante: Optional[str] = None


class MatchInfo(BaseModel):
    idunidad: int
    numeroserie: str
    estado: Optional[str] = None


class BlockchainRecordInfo(BaseModel):
    idunidad: Optional[int] = None
    txhash: Optional[str] = None
    payloadhash: str
    estado: Optional[str] = None
    network: Optional[str] = None
    fechaenvio: Optional[datetime] = None


class ReviewDetail(BaseModel):
    idrevision: int
    estado: str
    tipoidentificador: str
    valoridentificador: str
    estadoanteriorunidad: Optional[str] = None
    observacion: Optional[str] = None
    idusuarioresolutor: Optional[int] = None
    fechadeteccion: datetime
    fecharesolucion: Optional[datetime] = None
    alerta: Optional[AlertInfo] = None
    unidad: UnitInfo
    coincidencias_misma_empresa: List[MatchInfo]
    coincidencias_otras_empresas: int
    registros_blockchain: List[BlockchainRecordInfo]
