"""Acciones del paciente: recetas, inicio de tratamiento, tomas, respuestas y sincronización."""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from core import reloj
from core.config import settings
from core.errors import ApiError, conflicto, no_encontrado
from models import (
    EstadoReceta,
    EstadoToma,
    EventoToma,
    Receta,
    ResultadoEvento,
    TipoEvento,
    Toma,
    Usuario,
)
from repositories.receta_repository import AlertaRepository, RecetaRepository, TomaRepository
from schemas.receta import (
    EventoEntrada,
    EventosEntrada,
    EventosRespuesta,
    FiltroRecetas,
    IniciarEntrada,
    RecetaDetalle,
    RecetaSalida,
    ResultadoEventoSalida,
    SyncRespuesta,
    TomaSalida,
)
from schemas.seguimiento import Cumplimiento
from services import reglas
from services.mapeos import receta_detalle, receta_salida, toma_salida
from services.notificaciones import AvisoService, TipoAviso
from services.receta_service import ESTADOS_FILTRO

MAX_DIAS_CONSULTA = 31
TOLERANCIA_RELOJ = timedelta(minutes=5)


class TratamientoService:
    def __init__(self, db: Session, avisos: AvisoService):
        self.db = db
        self.recetas = RecetaRepository(db)
        self.tomas = TomaRepository(db)
        self.alertas = AlertaRepository(db)
        self.avisos = avisos

    # Recetas

    def listar(self, paciente: Usuario, filtro: FiltroRecetas) -> list[RecetaSalida]:
        return [receta_salida(r) for r in self.recetas.listar(paciente.id, ESTADOS_FILTRO[filtro])]

    def detalle(self, paciente: Usuario, receta_id: str) -> RecetaDetalle:
        return receta_detalle(self._receta(paciente, receta_id))

    def iniciar(self, paciente: Usuario, receta_id: str, datos: IniciarEntrada) -> RecetaDetalle:
        receta = self._receta(paciente, receta_id)
        if receta.estado == EstadoReceta.EN_CURSO:
            return receta_detalle(receta)  # Repetir la petición no duplica tomas
        if receta.estado != EstadoReceta.POR_INICIAR:
            raise conflicto("RECETA_NO_INICIABLE", "Esta receta ya terminó o fue cancelada")

        ahora = reloj.ahora()
        primera = datos.primera_toma.astimezone(ahora.tzinfo).replace(microsecond=0)
        limite = ahora + timedelta(hours=settings.ventana_primera_toma_horas)
        if primera < ahora - TOLERANCIA_RELOJ or primera > limite:
            raise ApiError(
                422,
                "PRIMERA_TOMA_FUERA_DE_RANGO",
                f"La primera toma debe ser entre ahora y las próximas {settings.ventana_primera_toma_horas} horas",
            )

        intervalo = timedelta(hours=receta.intervalo_horas)
        total = reglas.total_tomas(receta.duracion_dias, receta.intervalo_horas)
        for k in range(total):
            receta.tomas.append(Toma(programada_en=primera + k * intervalo))
        receta.estado = EstadoReceta.EN_CURSO
        receta.iniciada_en = ahora
        receta.primera_toma = primera
        receta.finaliza_en = primera + (total - 1) * intervalo
        self.db.commit()
        return receta_detalle(receta)

    # Tomas

    def tomas_en_rango(self, paciente: Usuario, desde: datetime, hasta: datetime) -> list[TomaSalida]:
        if hasta <= desde:
            raise ApiError(422, "RANGO_INVALIDO", "La fecha final debe ser posterior a la inicial")
        if hasta - desde > timedelta(days=MAX_DIAS_CONSULTA):
            raise ApiError(422, "RANGO_INVALIDO", f"Consulta como máximo {MAX_DIAS_CONSULTA} días")
        return [toma_salida(t) for t in self.tomas.rango_paciente(paciente.id, desde, hasta)]

    def resumen(self, paciente: Usuario) -> Cumplimiento:
        recetas = self.recetas.listar(paciente.id, ESTADOS_FILTRO["todas"])
        return cumplimiento_de(recetas)

    def sincronizar(self, paciente: Usuario, desde: datetime | None) -> SyncRespuesta:
        hora_servidor = reloj.ahora()
        recetas = self.recetas.cambios_paciente(paciente.id, desde)
        tomas = self.tomas.cambios_paciente(paciente.id, desde)
        return SyncRespuesta(
            hora_servidor=hora_servidor,
            recetas=[receta_salida(r) for r in recetas],
            tomas=[toma_salida(t) for t in tomas],
        )

    # Respuestas a recordatorios

    def registrar_eventos(self, paciente: Usuario, datos: EventosEntrada) -> EventosRespuesta:
        ahora = reloj.ahora()
        procesados: list[tuple[str, ResultadoEvento, str | None, Toma | None]] = []
        afectadas: dict[str, Receta] = {}
        vistos: set[str] = set()

        for evento in datos.eventos:
            if evento.id in vistos or self.tomas.evento_existe(evento.id):
                procesados.append((evento.id, ResultadoEvento.DUPLICADO, None, None))
                continue
            vistos.add(evento.id)

            toma = self.tomas.de_paciente(evento.toma_id, paciente.id)
            motivo = "TOMA_NO_ENCONTRADA" if toma is None else self._aplicar(toma, evento, ahora)
            resultado = ResultadoEvento.RECHAZADO if motivo else ResultadoEvento.APLICADO
            self.tomas.agregar_evento(
                EventoToma(
                    id=evento.id,
                    toma_id=toma.id if toma else None,
                    paciente_id=paciente.id,
                    tipo=evento.tipo,
                    ocurrido_en=evento.ocurrido_en,
                    resultado=resultado,
                    motivo=motivo,
                )
            )
            if toma and not motivo:
                afectadas[toma.receta_id] = toma.receta
            procesados.append((evento.id, resultado, motivo, toma))

        nuevas_alertas = self._cerrar_cambios(afectadas.values(), ahora)
        self.db.commit()
        for alerta in nuevas_alertas:
            self.avisos.avisar(alerta.medico_id, TipoAviso.ALERTA_CUMPLIMIENTO, alerta.id)

        return EventosRespuesta(
            resultados=[
                ResultadoEventoSalida(
                    id=evento_id,
                    resultado=resultado,
                    motivo=motivo,
                    toma=toma_salida(toma) if toma else None,
                )
                for evento_id, resultado, motivo, toma in procesados
            ]
        )

    def _aplicar(self, toma: Toma, evento: EventoEntrada, ahora: datetime) -> str | None:
        """Aplica la respuesta y devuelve el motivo si se rechaza."""
        ocurrido = evento.ocurrido_en.astimezone(ahora.tzinfo).replace(microsecond=0)
        tolerancia = timedelta(minutes=settings.tolerancia_minutos)

        if ocurrido > ahora + TOLERANCIA_RELOJ:
            return "FECHA_FUTURA"
        if toma.estado == EstadoToma.CANCELADA:
            return "RECETA_CANCELADA"
        if ocurrido < toma.programada_en - tolerancia or ocurrido > toma.programada_en + tolerancia:
            return "FUERA_DE_TOLERANCIA"

        if evento.tipo == TipoEvento.POSPONER:
            if toma.estado != EstadoToma.PENDIENTE:
                return "TOMA_NO_PENDIENTE"
            if toma.posposiciones >= settings.max_posposiciones:
                return "LIMITE_POSPOSICIONES"
            toma.posposiciones += 1
            toma.pospuesta_hasta = ocurrido + timedelta(minutes=settings.posponer_minutos)
            return None

        # TOMAR u OMITIR. Una toma marcada como perdida se corrige si la respuesta
        # se hizo sin internet dentro de la tolerancia.
        if toma.estado in (EstadoToma.TOMADA, EstadoToma.OMITIDA):
            return "TOMA_YA_RESPONDIDA"
        toma.estado = EstadoToma.TOMADA if evento.tipo == TipoEvento.TOMAR else EstadoToma.OMITIDA
        toma.tomada_en = ocurrido if evento.tipo == TipoEvento.TOMAR else None
        toma.respondida_en = ocurrido
        toma.pospuesta_hasta = None
        return None

    def _cerrar_cambios(self, recetas, ahora: datetime):
        nuevas = []
        for receta in recetas:
            receta.actualizada_en = ahora
            alerta = reglas.actualizar_racha(receta)
            if alerta and not self.alertas.existe_para_toma(alerta.ultima_toma_id):
                nuevas.append(self.alertas.agregar(alerta))
            reglas.finalizar_si_corresponde(receta, ahora)
        return nuevas

    def _receta(self, paciente: Usuario, receta_id: str) -> Receta:
        receta = self.recetas.de_paciente(receta_id, paciente.id)
        if receta is None:
            raise no_encontrado("RECETA_NO_ENCONTRADA", "La receta no existe")
        return receta


def cumplimiento_de(recetas: list[Receta]) -> Cumplimiento:
    tomadas = omitidas = perdidas = 0
    for receta in recetas:
        conteo = reglas.contar(receta.tomas)
        tomadas += conteo[EstadoToma.TOMADA]
        omitidas += conteo[EstadoToma.OMITIDA]
        perdidas += conteo[EstadoToma.PERDIDA]
    return Cumplimiento(
        porcentaje=reglas.porcentaje(tomadas, omitidas, perdidas),
        tomadas=tomadas,
        omitidas=omitidas,
        perdidas=perdidas,
        resueltas=tomadas + omitidas + perdidas,
    )
