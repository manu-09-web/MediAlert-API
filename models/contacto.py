from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from core import reloj
from core.database import Base, FechaUTC


class MensajeContacto(Base):
    """Mensaje enviado desde la pantalla Contáctame."""

    __tablename__ = "mensajes_contacto"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    usuario_id: Mapped[str | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"), index=True)
    nombre: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(120))
    telefono: Mapped[str | None] = mapped_column(String(20))
    asunto: Mapped[str] = mapped_column(String(120))
    mensaje: Mapped[str] = mapped_column(String(2000))
    creado_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora())


class IntentoVinculacion(Base):
    """Registro de cada canje de código para limitar intentos fallidos."""

    __tablename__ = "intentos_vinculacion"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    paciente_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    exitoso: Mapped[bool] = mapped_column(default=False)
    creado_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora(), index=True)
