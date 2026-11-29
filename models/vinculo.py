from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core import reloj
from core.database import Base, FechaUTC
from models.usuario import Usuario


class Vinculo(Base):
    __tablename__ = "vinculos"

    medico_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True)
    paciente_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True)
    vinculado_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora())

    medico: Mapped[Usuario] = relationship(foreign_keys=[medico_id], lazy="joined")
    paciente: Mapped[Usuario] = relationship(foreign_keys=[paciente_id], lazy="joined")


class CodigoVinculacion(Base):
    __tablename__ = "codigos_vinculacion"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    codigo: Mapped[str] = mapped_column(String(12), index=True)
    medico_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    expira_en: Mapped[datetime] = mapped_column(FechaUTC)
    usado_por: Mapped[str | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"))
    usado_en: Mapped[datetime | None] = mapped_column(FechaUTC)


class IntentoVinculacion(Base):
    """Registro de cada canje de código para limitar intentos fallidos."""

    __tablename__ = "intentos_vinculacion"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    paciente_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    exitoso: Mapped[bool] = mapped_column(default=False)
    creado_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora(), index=True)
