from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

TIPOS_IDENTIFICADOR = ("numeroserie", "imei", "eid")
ESTADOS_REVISION = ("pendiente", "clon_confirmado", "descartado")


class RevisionClonacion(Base):
    """CU-040: review opened when a unit identifier is already registered on another unit."""

    __tablename__ = "revisionclonacion"

    idrevision: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idtenant: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.idtenant"), nullable=False)
    idunidad: Mapped[int] = mapped_column(
        Integer, ForeignKey("unidadproducto.idunidad", ondelete="CASCADE"), nullable=False
    )
    idalerta: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("alerta.idalerta", ondelete="SET NULL"), nullable=True
    )
    tipoidentificador: Mapped[str] = mapped_column(String(20), nullable=False)
    valoridentificador: Mapped[str] = mapped_column(String(100), nullable=False)
    coincidenciasmismaempresa: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    coincidenciasotrasempresas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    registrosblockchain: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estadoanteriorunidad: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    estado: Mapped[str] = mapped_column(String(20), nullable=False, default="pendiente")
    observacion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    idusuarioresolutor: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("usuario.idusuario"), nullable=True
    )
    fechadeteccion: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    fecharesolucion: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    unidad = relationship("UnidadProducto")
    alerta = relationship("Alerta")
