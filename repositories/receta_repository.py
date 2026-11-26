from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Alerta, EstadoToma, EventoToma, Receta, Toma


class RecetaRepository:
    def __init__(self, db: Session):
        self.db = db

    def agregar(self, receta: Receta) -> Receta:
        self.db.add(receta)
        self.db.flush()
        return receta

    def de_medico(self, receta_id: str, medico_id: str) -> Receta | None:
        return self.db.scalar(select(Receta).where(Receta.id == receta_id, Receta.medico_id == medico_id))

    def de_paciente(self, receta_id: str, paciente_id: str) -> Receta | None:
        return self.db.scalar(select(Receta).where(Receta.id == receta_id, Receta.paciente_id == paciente_id))

    def listar(
        self,
        paciente_id: str,
        estados: Iterable[str],
        medico_id: str | None = None,
        limite: int | None = None,
    ) -> list[Receta]:
        consulta = select(Receta).where(Receta.paciente_id == paciente_id, Receta.estado.in_(list(estados)))
        if medico_id:
            consulta = consulta.where(Receta.medico_id == medico_id)
        consulta = consulta.order_by(Receta.actualizada_en.desc())
        if limite:
            consulta = consulta.limit(limite)
        return list(self.db.scalars(consulta))

    def cambios_paciente(self, paciente_id: str, desde: datetime | None) -> list[Receta]:
        consulta = select(Receta).where(Receta.paciente_id == paciente_id)
        if desde:
            consulta = consulta.where(Receta.actualizada_en >= desde)
        return list(self.db.scalars(consulta.order_by(Receta.actualizada_en)))


class TomaRepository:
    def __init__(self, db: Session):
        self.db = db

    def agregar_todas(self, tomas: list[Toma]) -> None:
        self.db.add_all(tomas)
        self.db.flush()

    def de_paciente(self, toma_id: str, paciente_id: str) -> Toma | None:
        return self.db.scalar(
            select(Toma).join(Receta).where(Toma.id == toma_id, Receta.paciente_id == paciente_id)
        )

    def rango_paciente(self, paciente_id: str, desde: datetime, hasta: datetime) -> list[Toma]:
        consulta = (
            select(Toma)
            .join(Receta)
            .where(
                Receta.paciente_id == paciente_id,
                Toma.programada_en >= desde,
                Toma.programada_en < hasta,
                Toma.estado != EstadoToma.CANCELADA,
            )
            .order_by(Toma.programada_en)
        )
        return list(self.db.scalars(consulta))

    def cambios_paciente(self, paciente_id: str, desde: datetime | None) -> list[Toma]:
        consulta = select(Toma).join(Receta).where(Receta.paciente_id == paciente_id)
        if desde:
            consulta = consulta.where(Toma.actualizada_en >= desde)
        return list(self.db.scalars(consulta.order_by(Toma.programada_en)))

    def vencidas(self, limite: datetime) -> list[Toma]:
        consulta = select(Toma).where(Toma.estado == EstadoToma.PENDIENTE, Toma.programada_en <= limite)
        return list(self.db.scalars(consulta.order_by(Toma.programada_en)))

    def evento_existe(self, evento_id: str) -> bool:
        return self.db.get(EventoToma, evento_id) is not None

    def agregar_evento(self, evento: EventoToma) -> None:
        self.db.add(evento)
        self.db.flush()


class AlertaRepository:
    def __init__(self, db: Session):
        self.db = db

    def agregar(self, alerta: Alerta) -> Alerta:
        self.db.add(alerta)
        self.db.flush()
        return alerta

    def existe_para_toma(self, toma_id: str) -> bool:
        return self.db.scalar(select(Alerta.id).where(Alerta.ultima_toma_id == toma_id)) is not None

    def de_medico(self, medico_id: str, solo_sin_leer: bool) -> list[Alerta]:
        consulta = select(Alerta).where(Alerta.medico_id == medico_id)
        if solo_sin_leer:
            consulta = consulta.where(Alerta.leida_en.is_(None))
        return list(self.db.scalars(consulta.order_by(Alerta.creada_en.desc())))

    def buscar(self, alerta_id: str, medico_id: str) -> Alerta | None:
        return self.db.scalar(select(Alerta).where(Alerta.id == alerta_id, Alerta.medico_id == medico_id))
