from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core import reloj
from core.database import Base, FechaUTC
from models.usuario import Usuario


class EstadoReceta(StrEnum):
    POR_INICIAR = "POR_INICIAR"
    EN_CURSO = "EN_CURSO"
    FINALIZADA = "FINALIZADA"
    CANCELADA = "CANCELADA"


ACTIVAS = (EstadoReceta.POR_INICIAR, EstadoReceta.EN_CURSO)
HISTORIAL = (EstadoReceta.FINALIZADA, EstadoReceta.CANCELADA)


class EstadoToma(StrEnum):
    PENDIENTE = "PENDIENTE"
    TOMADA = "TOMADA"
    OMITIDA = "OMITIDA"
    PERDIDA = "PERDIDA"
    CANCELADA = "CANCELADA"


RESUELTAS = (EstadoToma.TOMADA, EstadoToma.OMITIDA, EstadoToma.PERDIDA)


class MetodoFirma(StrEnum):
    HUELLA = "HUELLA"
    CREDENCIAL_DISPOSITIVO = "CREDENCIAL_DISPOSITIVO"  # PIN o patrón del celular


class TipoEvento(StrEnum):
    TOMAR = "TOMAR"
    POSPONER = "POSPONER"
    OMITIR = "OMITIR"


class ResultadoEvento(StrEnum):
    APLICADO = "APLICADO"
    DUPLICADO = "DUPLICADO"
    RECHAZADO = "RECHAZADO"


class Receta(Base):
    __tablename__ = "recetas"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    medico_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id"), index=True)
    paciente_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id"), index=True)
    medicamento: Mapped[str] = mapped_column(String(120))
    dosis: Mapped[str] = mapped_column(String(120))
    intervalo_horas: Mapped[int] = mapped_column(Integer)
    duracion_dias: Mapped[int] = mapped_column(Integer)
    indicaciones: Mapped[str | None] = mapped_column(String(500))
    estado: Mapped[str] = mapped_column(String(15), default=EstadoReceta.POR_INICIAR)
    # Cómo confirmó el médico su identidad al emitir la receta
    metodo_firma: Mapped[str] = mapped_column(String(25))
    firmada_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora())
    creada_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora())
    iniciada_en: Mapped[datetime | None] = mapped_column(FechaUTC)
    primera_toma: Mapped[datetime | None] = mapped_column(FechaUTC)
    finaliza_en: Mapped[datetime | None] = mapped_column(FechaUTC)
    finalizada_en: Mapped[datetime | None] = mapped_column(FechaUTC)
    cancelada_en: Mapped[datetime | None] = mapped_column(FechaUTC)
    racha_alertada: Mapped[bool] = mapped_column(default=False)
    actualizada_en: Mapped[datetime] = mapped_column(
        FechaUTC, default=lambda: reloj.ahora(), onupdate=lambda: reloj.ahora(), index=True
    )

    medico: Mapped[Usuario] = relationship(foreign_keys=[medico_id], lazy="joined")
    paciente: Mapped[Usuario] = relationship(foreign_keys=[paciente_id], lazy="joined")
    tomas: Mapped[list["Toma"]] = relationship(
        back_populates="receta", order_by="Toma.programada_en", lazy="selectin", cascade="all, delete-orphan"
    )


class Toma(Base):
    __tablename__ = "tomas"
    __table_args__ = (
        UniqueConstraint("receta_id", "programada_en", name="uq_toma_receta_hora"),
        Index("ix_tomas_estado_programada", "estado", "programada_en"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    receta_id: Mapped[str] = mapped_column(ForeignKey("recetas.id", ondelete="CASCADE"), index=True)
    programada_en: Mapped[datetime] = mapped_column(FechaUTC)
    estado: Mapped[str] = mapped_column(String(10), default=EstadoToma.PENDIENTE)
    tomada_en: Mapped[datetime | None] = mapped_column(FechaUTC)
    respondida_en: Mapped[datetime | None] = mapped_column(FechaUTC)
    posposiciones: Mapped[int] = mapped_column(Integer, default=0)
    pospuesta_hasta: Mapped[datetime | None] = mapped_column(FechaUTC)
    actualizada_en: Mapped[datetime] = mapped_column(
        FechaUTC, default=lambda: reloj.ahora(), onupdate=lambda: reloj.ahora(), index=True
    )

    receta: Mapped[Receta] = relationship(back_populates="tomas", lazy="joined")


class EventoToma(Base):
    """Respuesta enviada por el celular. Su id lo genera la app para evitar duplicados."""

    __tablename__ = "eventos_toma"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    toma_id: Mapped[str | None] = mapped_column(ForeignKey("tomas.id", ondelete="SET NULL"), index=True)
    paciente_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    tipo: Mapped[str] = mapped_column(String(10))
    ocurrido_en: Mapped[datetime] = mapped_column(FechaUTC)
    recibido_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora())
    resultado: Mapped[str] = mapped_column(String(10))
    motivo: Mapped[str | None] = mapped_column(String(40))


class Alerta(Base):
    """Aviso al médico por tomas perdidas seguidas. Una por racha."""

    __tablename__ = "alertas"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    medico_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    paciente_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    receta_id: Mapped[str] = mapped_column(ForeignKey("recetas.id", ondelete="CASCADE"))
    ultima_toma_id: Mapped[str] = mapped_column(ForeignKey("tomas.id", ondelete="CASCADE"), unique=True)
    perdidas: Mapped[int] = mapped_column(Integer)
    creada_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora())
    leida_en: Mapped[datetime | None] = mapped_column(FechaUTC)

    paciente: Mapped[Usuario] = relationship(foreign_keys=[paciente_id], lazy="joined")
    receta: Mapped[Receta] = relationship(lazy="joined")
