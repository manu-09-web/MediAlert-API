from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import Consulta


class ConsultaRepository:
    def __init__(self, db: Session):
        self.db = db

    def agregar(self, consulta: Consulta) -> Consulta:
        self.db.add(consulta)
        self.db.flush()
        return consulta

    def buscar(self, consulta_id: str, medico_id: str) -> Consulta | None:
        return self.db.scalar(select(Consulta).where(Consulta.id == consulta_id, Consulta.medico_id == medico_id))

    def de_medico(self, medico_id: str, solo_sin_leer: bool = False) -> list[Consulta]:
        consulta = select(Consulta).where(Consulta.medico_id == medico_id)
        if solo_sin_leer:
            consulta = consulta.where(Consulta.leida_en.is_(None))
        return list(self.db.scalars(consulta.order_by(Consulta.creada_en.desc())))

    def enviadas_desde(self, paciente_id: str, desde: datetime) -> int:
        return self.db.scalar(
            select(func.count(Consulta.id)).where(Consulta.paciente_id == paciente_id, Consulta.creada_en >= desde)
        )
