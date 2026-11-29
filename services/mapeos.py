"""Convierte modelos de la base de datos en las respuestas de la API."""

from datetime import timedelta

from core.config import settings
from models import Consulta, EstadoToma, Receta, Toma, Vinculo
from schemas.base import PersonaResumen
from schemas.consulta import ConsultaSalida, PacienteContacto
from schemas.receta import ConteoTomas, RecetaDetalle, RecetaSalida, TomaSalida
from schemas.vinculacion import MedicoVinculadoSalida, TratamientoResumen
from services import reglas


def toma_salida(toma: Toma) -> TomaSalida:
    receta = toma.receta
    return TomaSalida(
        id=toma.id,
        receta_id=receta.id,
        medicamento=receta.medicamento,
        dosis=receta.dosis,
        indicaciones=receta.indicaciones,
        programada_en=toma.programada_en,
        estado=toma.estado,
        tomada_en=toma.tomada_en,
        respondida_en=toma.respondida_en,
        posposiciones=toma.posposiciones,
        max_posposiciones=settings.max_posposiciones,
        pospuesta_hasta=toma.pospuesta_hasta,
        limite_respuesta=toma.programada_en + timedelta(minutes=settings.tolerancia_minutos),
        actualizada_en=toma.actualizada_en,
    )


def _conteo(receta: Receta) -> ConteoTomas:
    conteo = reglas.contar(receta.tomas)
    total = len(receta.tomas) or reglas.total_tomas(receta.duracion_dias, receta.intervalo_horas)
    return ConteoTomas(
        total=total,
        tomadas=conteo[EstadoToma.TOMADA],
        omitidas=conteo[EstadoToma.OMITIDA],
        perdidas=conteo[EstadoToma.PERDIDA],
        pendientes=conteo[EstadoToma.PENDIENTE] if receta.tomas else total,
        canceladas=conteo[EstadoToma.CANCELADA],
    )


def _datos_receta(receta: Receta) -> dict:
    conteo = _conteo(receta)
    return dict(
        id=receta.id,
        medicamento=receta.medicamento,
        dosis=receta.dosis,
        intervalo_horas=receta.intervalo_horas,
        duracion_dias=receta.duracion_dias,
        indicaciones=receta.indicaciones,
        estado=receta.estado,
        medico=PersonaResumen(id=receta.medico.id, nombre=receta.medico.nombre),
        paciente=PersonaResumen(id=receta.paciente.id, nombre=receta.paciente.nombre),
        conteo=conteo,
        cumplimiento=reglas.porcentaje(conteo.tomadas, conteo.omitidas, conteo.perdidas),
        metodo_firma=receta.metodo_firma,
        firmada_en=receta.firmada_en,
        creada_en=receta.creada_en,
        iniciada_en=receta.iniciada_en,
        primera_toma=receta.primera_toma,
        finaliza_en=receta.finaliza_en,
        finalizada_en=receta.finalizada_en,
        cancelada_en=receta.cancelada_en,
        actualizada_en=receta.actualizada_en,
    )


def receta_salida(receta: Receta) -> RecetaSalida:
    return RecetaSalida(**_datos_receta(receta))


def receta_detalle(receta: Receta) -> RecetaDetalle:
    return RecetaDetalle(**_datos_receta(receta), tomas=[toma_salida(t) for t in receta.tomas])


def medico_vinculado(vinculo: Vinculo, activas: list[Receta] | None = None) -> MedicoVinculadoSalida:
    return MedicoVinculadoSalida(
        id=vinculo.medico.id,
        nombre=vinculo.medico.nombre,
        email=vinculo.medico.email,
        telefono=vinculo.medico.telefono,
        vinculado_en=vinculo.vinculado_en,
        tratamientos_activos=[
            TratamientoResumen(id=r.id, medicamento=r.medicamento, dosis=r.dosis, estado=r.estado)
            for r in activas or []
        ],
    )


def consulta_salida(consulta: Consulta, receta: Receta | None = None) -> ConsultaSalida:
    paciente = consulta.paciente
    return ConsultaSalida(
        id=consulta.id,
        paciente=PacienteContacto(id=paciente.id, nombre=paciente.nombre, email=paciente.email),
        medico_id=consulta.medico_id,
        receta_id=consulta.receta_id,
        medicamento=f"{receta.medicamento} {receta.dosis}" if receta else None,
        motivo=consulta.motivo,
        mensaje=consulta.mensaje,
        creada_en=consulta.creada_en,
        leida_en=consulta.leida_en,
    )
