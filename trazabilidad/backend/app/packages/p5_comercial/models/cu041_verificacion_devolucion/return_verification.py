from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class VerificacionDevolucion(Base):
    """CU-041: result of comparing a returned device against the unit originally sold."""

    __tablename__ = "verificaciondevolucion"

    idverificacion: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idtenant: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.idtenant"), nullable=False)
    idventa: Mapped[int] = mapped_column(Integer, ForeignKey("venta.idventa"), nullable=False)
    idunidad: Mapped[int] = mapped_column(Integer, ForeignKey("unidadproducto.idunidad"), nullable=False)
    iddevolucion: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("devolucion.iddevolucion", ondelete="SET NULL"), nullable=True
    )
    numeroserieingresado: Mapped[str] = mapped_column(String(100), nullable=False)
    imeiingresado: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    coincide: Mapped[bool] = mapped_column(Boolean, nullable=False)
    detalle: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    idalerta: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("alerta.idalerta", ondelete="SET NULL"), nullable=True
    )
    idusuario: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("usuario.idusuario"), nullable=True)
    fechaverificacion: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    venta = relationship("Venta")
    unidad = relationship("UnidadProducto")
    alerta = relationship("Alerta")
