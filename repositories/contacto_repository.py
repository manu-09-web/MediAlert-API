from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import IntentoVinculacion, MensajeContacto


class ContactoRepository:
    def __init__(self, db: Session):
        self.db = db

    def agregar(self, mensaje: MensajeContacto) -> MensajeContacto:
        self.db.add(mensaje)
        self.db.flush()
        return mensaje


class IntentoRepository:
    def __init__(self, db: Session):
        self.db = db

    def registrar(self, paciente_id: str, exitoso: bool) -> None:
        self.db.add(IntentoVinculacion(paciente_id=paciente_id, exitoso=exitoso))
        self.db.flush()

    def fallidos_desde(self, paciente_id: str, desde: datetime) -> int:
        return self.db.scalar(
            select(func.count(IntentoVinculacion.id)).where(
                IntentoVinculacion.paciente_id == paciente_id,
                IntentoVinculacion.exitoso.is_(False),
                IntentoVinculacion.creado_en >= desde,
            )
        )
