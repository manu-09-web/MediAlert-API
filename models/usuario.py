from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from core import reloj
from core.database import Base, FechaUTC


class Rol(StrEnum):
    MEDICO = "MEDICO"
    PACIENTE = "PACIENTE"


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    nombre: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    rol: Mapped[str] = mapped_column(String(10))
    # Solo médicos: lo usa la pantalla Contactar médico para llamar o abrir WhatsApp
    telefono: Mapped[str | None] = mapped_column(String(20))
    # Preferencias de Mi perfil. Las del médico controlan qué avisos push recibe
    avisar_alertas: Mapped[bool] = mapped_column(default=True)
    avisar_vinculos: Mapped[bool] = mapped_column(default=True)
    avisar_consultas: Mapped[bool] = mapped_column(default=True)
    # Las del paciente las aplica el celular; se guardan para restaurarlas al reinstalar
    vibracion: Mapped[bool] = mapped_column(default=True)
    linterna: Mapped[bool] = mapped_column(default=False)
    creado_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora())


class SesionRefresh(Base):
    """Token de renovación. Solo se guarda su hash."""

    __tablename__ = "sesiones"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    usuario_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expira_en: Mapped[datetime] = mapped_column(FechaUTC)
    revocada_en: Mapped[datetime | None] = mapped_column(FechaUTC)
    creada_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora())


class Dispositivo(Base):
    """Celular que recibe avisos push de Firebase."""

    __tablename__ = "dispositivos"

    installation_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    usuario_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    fcm_token: Mapped[str] = mapped_column(String(512))
    actualizado_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora())
