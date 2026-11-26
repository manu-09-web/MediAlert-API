"""Tarea periódica: marca tomas perdidas, finaliza recetas y alerta al médico."""

from datetime import timedelta

from sqlalchemy.orm import Session

from core import reloj
from core.config import settings
from models import EstadoToma, Receta
from repositories.receta_repository import AlertaRepository, TomaRepository
from services import reglas
from services.notificaciones import AvisoService, TipoAviso


class RevisionService:
    def __init__(self, db: Session, avisos: AvisoService):
        self.db = db
        self.tomas = TomaRepository(db)
        self.alertas = AlertaRepository(db)
        self.avisos = avisos

    def ejecutar(self) -> dict[str, int]:
        ahora = reloj.ahora()
        limite = ahora - timedelta(minutes=settings.tolerancia_minutos)
        recetas: dict[str, Receta] = {}
        vencidas = self.tomas.vencidas(limite)
        for toma in vencidas:
            toma.estado = EstadoToma.PERDIDA
            recetas[toma.receta_id] = toma.receta

        nuevas = []
        finalizadas = 0
        for receta in recetas.values():
            receta.actualizada_en = ahora
            alerta = reglas.actualizar_racha(receta)
            if alerta and not self.alertas.existe_para_toma(alerta.ultima_toma_id):
                nuevas.append(self.alertas.agregar(alerta))
            finalizadas += reglas.finalizar_si_corresponde(receta, ahora)
        self.db.commit()

        for alerta in nuevas:
            self.avisos.avisar(alerta.medico_id, TipoAviso.ALERTA_CUMPLIMIENTO, alerta.id)
        return {"perdidas": len(vencidas), "alertas": len(nuevas), "finalizadas": finalizadas}
