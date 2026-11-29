from datetime import datetime

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core import reloj
from core.database import Base, FechaUTC
from models.usuario import Usuario


class Consulta(Base):
    """Consulta rápida que el paciente envía a uno de sus médicos desde Contactar médico."""

    __tablename__ = "consultas"
    __table_args__ = (Index("ix_consultas_medico_leida", "medico_id", "leida_en"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=reloj.nuevo_id)
    paciente_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    medico_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    receta_id: Mapped[str | None] = mapped_column(ForeignKey("recetas.id", ondelete="SET NULL"))
    motivo: Mapped[str] = mapped_column(String(120))
    mensaje: Mapped[str] = mapped_column(String(1000))
    creada_en: Mapped[datetime] = mapped_column(FechaUTC, default=lambda: reloj.ahora(), index=True)
    leida_en: Mapped[datetime | None] = mapped_column(FechaUTC)

    paciente: Mapped[Usuario] = relationship(foreign_keys=[paciente_id], lazy="joined")
    medico: Mapped[Usuario] = relationship(foreign_keys=[medico_id], lazy="joined")
