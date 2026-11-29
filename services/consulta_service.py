"""Contactar médico: el paciente envía una consulta rápida y el médico la lee en su app."""

from datetime import timedelta

from sqlalchemy.orm import Session

from core import reloj
from core.config import settings
from core.errors import ApiError, no_encontrado
from models import Consulta, Receta, Usuario
from repositories.consulta_repository import ConsultaRepository
from repositories.vinculo_repository import VinculoRepository
from schemas.consulta import ConsultaEntrada, ConsultaSalida
from services.mapeos import consulta_salida
from services.notificaciones import AvisoService, TipoAviso


class ConsultaService:
    def __init__(self, db: Session, avisos: AvisoService):
        self.db = db
        self.consultas = ConsultaRepository(db)
        self.vinculos = VinculoRepository(db)
        self.avisos = avisos

    def enviar(self, paciente: Usuario, medico_id: str, datos: ConsultaEntrada) -> ConsultaSalida:
        if self.vinculos.buscar(medico_id, paciente.id) is None:
            raise no_encontrado("MEDICO_NO_ENCONTRADO", "No estás vinculado con este médico")
        receta = self._receta(datos.receta_id, medico_id, paciente.id)

        hace_una_hora = reloj.ahora() - timedelta(hours=1)
        if self.consultas.enviadas_desde(paciente.id, hace_una_hora) >= settings.max_consultas_hora:
            raise ApiError(429, "DEMASIADAS_CONSULTAS", "Enviaste varias consultas seguidas, espera un momento")

        consulta = self.consultas.agregar(
            Consulta(
                paciente_id=paciente.id,
                medico_id=medico_id,
                receta_id=receta.id if receta else None,
                motivo=datos.motivo,
                mensaje=datos.mensaje,
            )
        )
        self.db.commit()
        self.avisos.avisar(medico_id, TipoAviso.CONSULTA_NUEVA, consulta.id)
        return consulta_salida(consulta, receta)

    def de_medico(self, medico: Usuario, solo_sin_leer: bool) -> list[ConsultaSalida]:
        return [self._salida(c) for c in self.consultas.de_medico(medico.id, solo_sin_leer)]

    def marcar_leida(self, medico: Usuario, consulta_id: str) -> ConsultaSalida:
        consulta = self.consultas.buscar(consulta_id, medico.id)
        if consulta is None:
            raise no_encontrado("CONSULTA_NO_ENCONTRADA", "La consulta no existe")
        if consulta.leida_en is None:
            consulta.leida_en = reloj.ahora()
            self.db.commit()
        return self._salida(consulta)

    def _receta(self, receta_id: str | None, medico_id: str, paciente_id: str) -> Receta | None:
        if receta_id is None:
            return None
        receta = self.db.get(Receta, receta_id)
        if receta is None or receta.medico_id != medico_id or receta.paciente_id != paciente_id:
            raise no_encontrado("RECETA_NO_ENCONTRADA", "La receta no existe")
        return receta

    def _salida(self, consulta: Consulta) -> ConsultaSalida:
        receta = self.db.get(Receta, consulta.receta_id) if consulta.receta_id else None
        return consulta_salida(consulta, receta)
