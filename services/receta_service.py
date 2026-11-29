"""Acciones del médico sobre recetas."""

from sqlalchemy.orm import Session

from core import reloj
from core.errors import conflicto, no_encontrado
from models import ACTIVAS, HISTORIAL, EstadoReceta, EstadoToma, Receta, Usuario
from repositories.receta_repository import RecetaRepository
from repositories.vinculo_repository import VinculoRepository
from schemas.receta import FiltroRecetas, RecetaDetalle, RecetaEntrada, RecetaSalida
from services.mapeos import receta_detalle, receta_salida
from services.notificaciones import AvisoService, TipoAviso

ESTADOS_FILTRO = {"activas": ACTIVAS, "historial": HISTORIAL, "todas": ACTIVAS + HISTORIAL}


class RecetaService:
    def __init__(self, db: Session, avisos: AvisoService):
        self.db = db
        self.recetas = RecetaRepository(db)
        self.vinculos = VinculoRepository(db)
        self.avisos = avisos

    def crear(self, medico: Usuario, paciente_id: str, datos: RecetaEntrada) -> RecetaSalida:
        self._validar_vinculo(medico, paciente_id)
        receta = self.recetas.agregar(
            Receta(
                medico_id=medico.id,
                paciente_id=paciente_id,
                medicamento=datos.medicamento,
                dosis=datos.dosis,
                intervalo_horas=datos.intervalo_horas,
                duracion_dias=datos.duracion_dias,
                indicaciones=datos.indicaciones,
                estado=EstadoReceta.POR_INICIAR,
                metodo_firma=datos.metodo_firma,
                firmada_en=reloj.ahora(),
            )
        )
        self.db.commit()
        self.avisos.avisar(paciente_id, TipoAviso.RECETA_NUEVA, receta.id)
        return receta_salida(receta)

    def listar(self, medico: Usuario, paciente_id: str, filtro: FiltroRecetas) -> list[RecetaSalida]:
        self._validar_vinculo(medico, paciente_id)
        recetas = self.recetas.listar(paciente_id, ESTADOS_FILTRO[filtro], medico_id=medico.id)
        return [receta_salida(r) for r in recetas]

    def detalle(self, medico: Usuario, receta_id: str) -> RecetaDetalle:
        return receta_detalle(self._receta(medico, receta_id))

    def cancelar(self, medico: Usuario, receta_id: str) -> RecetaSalida:
        receta = self._receta(medico, receta_id)
        if receta.estado not in ACTIVAS:
            raise conflicto("RECETA_NO_CANCELABLE", "Solo se pueden cancelar recetas por iniciar o en curso")
        ahora = reloj.ahora()
        receta.estado = EstadoReceta.CANCELADA
        receta.cancelada_en = ahora
        for toma in receta.tomas:
            if toma.estado == EstadoToma.PENDIENTE:
                toma.estado = EstadoToma.CANCELADA
        self.db.commit()
        self.avisos.avisar(receta.paciente_id, TipoAviso.RECETA_CANCELADA, receta.id)
        return receta_salida(receta)

    def _receta(self, medico: Usuario, receta_id: str) -> Receta:
        receta = self.recetas.de_medico(receta_id, medico.id)
        if receta is None:
            raise no_encontrado("RECETA_NO_ENCONTRADA", "La receta no existe")
        return receta

    def _validar_vinculo(self, medico: Usuario, paciente_id: str) -> None:
        if self.vinculos.buscar(medico.id, paciente_id) is None:
            raise no_encontrado("PACIENTE_NO_ENCONTRADO", "El paciente no está vinculado contigo")
