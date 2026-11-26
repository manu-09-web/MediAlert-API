"""Reglas de negocio compartidas: conteos, cumplimiento, rachas y finalización."""

from datetime import datetime

from core.config import settings
from models import RESUELTAS, Alerta, EstadoReceta, EstadoToma, Receta, Toma


def total_tomas(duracion_dias: int, intervalo_horas: int) -> int:
    return duracion_dias * 24 // intervalo_horas


def contar(tomas: list[Toma]) -> dict[str, int]:
    conteo = {estado: 0 for estado in EstadoToma}
    for toma in tomas:
        conteo[EstadoToma(toma.estado)] += 1
    return conteo


def porcentaje(tomadas: int, omitidas: int, perdidas: int) -> int | None:
    resueltas = tomadas + omitidas + perdidas
    return None if resueltas == 0 else round(tomadas * 100 / resueltas)


def resueltas_recientes(receta: Receta) -> list[Toma]:
    tomas = [t for t in receta.tomas if t.estado in RESUELTAS]
    return sorted(tomas, key=lambda t: t.programada_en, reverse=True)


def perdidas_seguidas(receta: Receta) -> int:
    cantidad = 0
    for toma in resueltas_recientes(receta):
        if toma.estado != EstadoToma.PERDIDA:
            break
        cantidad += 1
    return cantidad


def actualizar_racha(receta: Receta) -> Alerta | None:
    """Crea una alerta cuando las últimas tomas resueltas están perdidas. Solo una por racha."""
    necesarias = settings.tomas_para_alerta
    ultimas = resueltas_recientes(receta)[:necesarias]
    en_racha = len(ultimas) == necesarias and all(t.estado == EstadoToma.PERDIDA for t in ultimas)
    alerta = None
    if en_racha and not receta.racha_alertada:
        alerta = Alerta(
            medico_id=receta.medico_id,
            paciente_id=receta.paciente_id,
            receta_id=receta.id,
            ultima_toma_id=ultimas[0].id,
            perdidas=necesarias,
        )
    receta.racha_alertada = en_racha
    return alerta


def finalizar_si_corresponde(receta: Receta, ahora: datetime) -> bool:
    if receta.estado != EstadoReceta.EN_CURSO:
        return False
    if any(t.estado == EstadoToma.PENDIENTE for t in receta.tomas):
        return False
    receta.estado = EstadoReceta.FINALIZADA
    receta.finalizada_en = ahora
    return True
