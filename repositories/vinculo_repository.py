from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from models import CodigoVinculacion, Usuario, Vinculo


class VinculoRepository:
    def __init__(self, db: Session):
        self.db = db

    def buscar(self, medico_id: str, paciente_id: str) -> Vinculo | None:
        return self.db.get(Vinculo, (medico_id, paciente_id))

    def agregar(self, vinculo: Vinculo) -> Vinculo:
        self.db.add(vinculo)
        self.db.flush()
        return vinculo

    def eliminar(self, vinculo: Vinculo) -> None:
        self.db.delete(vinculo)
        self.db.flush()

    def de_medico(self, medico_id: str) -> list[Vinculo]:
        consulta = (
            select(Vinculo)
            .join(Usuario, Usuario.id == Vinculo.paciente_id)
            .where(Vinculo.medico_id == medico_id)
            .order_by(Usuario.nombre)
        )
        return list(self.db.scalars(consulta))

    def de_paciente(self, paciente_id: str) -> list[Vinculo]:
        consulta = select(Vinculo).where(Vinculo.paciente_id == paciente_id).order_by(Vinculo.vinculado_en)
        return list(self.db.scalars(consulta))

    def codigo_vigente(self, codigo: str, ahora: datetime) -> CodigoVinculacion | None:
        return self.db.scalar(
            select(CodigoVinculacion).where(
                CodigoVinculacion.codigo == codigo,
                CodigoVinculacion.usado_en.is_(None),
                CodigoVinculacion.expira_en > ahora,
            )
        )

    def agregar_codigo(self, codigo: CodigoVinculacion) -> CodigoVinculacion:
        self.db.add(codigo)
        self.db.flush()
        return codigo

    def invalidar_codigos(self, medico_id: str, ahora: datetime) -> None:
        self.db.execute(
            update(CodigoVinculacion)
            .where(
                CodigoVinculacion.medico_id == medico_id,
                CodigoVinculacion.usado_en.is_(None),
                CodigoVinculacion.expira_en > ahora,
            )
            .values(expira_en=ahora)
        )
