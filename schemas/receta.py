from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, Field, field_validator

from core.config import settings
from models import EstadoReceta, EstadoToma, MetodoFirma, ResultadoEvento, TipoEvento
from schemas.base import Esquema, PersonaResumen


def _texto(v: str, campo: str, maximo: int) -> str:
    v = " ".join(v.split())
    if not v:
        raise ValueError(f"Escribe {campo}")
    if len(v) > maximo:
        raise ValueError(f"Máximo {maximo} caracteres")
    return v


class RecetaEntrada(Esquema):
    medicamento: str
    dosis: str
    intervalo_horas: int
    duracion_dias: int
    indicaciones: str | None = None
    # La app pide la huella (o el PIN/patrón como respaldo) antes de enviar la receta
    metodo_firma: MetodoFirma

    @field_validator("medicamento")
    @classmethod
    def validar_medicamento(cls, v: str) -> str:
        return _texto(v, "el medicamento", 120)

    @field_validator("dosis")
    @classmethod
    def validar_dosis(cls, v: str) -> str:
        return _texto(v, "la dosis por toma", 120)

    @field_validator("intervalo_horas")
    @classmethod
    def validar_intervalo(cls, v: int) -> int:
        if v not in settings.intervalos_horas:
            permitidos = ", ".join(str(h) for h in settings.intervalos_horas)
            raise ValueError(f"Elige un intervalo permitido: {permitidos} horas")
        return v

    @field_validator("duracion_dias")
    @classmethod
    def validar_duracion(cls, v: int) -> int:
        if v < 1 or v > settings.max_duracion_dias:
            raise ValueError(f"La duración debe ser de 1 a {settings.max_duracion_dias} días")
        return v

    @field_validator("indicaciones")
    @classmethod
    def validar_indicaciones(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return _texto(v, "las indicaciones", 500)


class IniciarEntrada(Esquema):
    primera_toma: AwareDatetime


class ConteoTomas(Esquema):
    total: int
    tomadas: int
    omitidas: int
    perdidas: int
    pendientes: int
    canceladas: int


class TomaSalida(Esquema):
    id: str
    receta_id: str
    medicamento: str
    dosis: str
    indicaciones: str | None
    programada_en: datetime
    estado: EstadoToma
    tomada_en: datetime | None
    respondida_en: datetime | None
    posposiciones: int
    max_posposiciones: int
    pospuesta_hasta: datetime | None
    # Si no hay respuesta antes de esta hora, la toma se marca como PERDIDA
    limite_respuesta: datetime
    actualizada_en: datetime


class RecetaSalida(Esquema):
    id: str
    medicamento: str
    dosis: str
    intervalo_horas: int
    duracion_dias: int
    indicaciones: str | None
    estado: EstadoReceta
    medico: PersonaResumen
    paciente: PersonaResumen
    conteo: ConteoTomas
    cumplimiento: int | None
    metodo_firma: MetodoFirma
    firmada_en: datetime
    creada_en: datetime
    iniciada_en: datetime | None
    primera_toma: datetime | None
    finaliza_en: datetime | None
    finalizada_en: datetime | None
    cancelada_en: datetime | None
    actualizada_en: datetime


class RecetaDetalle(RecetaSalida):
    tomas: list[TomaSalida]


class EventoEntrada(Esquema):
    id: str = Field(min_length=36, max_length=36)
    toma_id: str = Field(min_length=1, max_length=36)
    tipo: TipoEvento
    ocurrido_en: AwareDatetime


class EventosEntrada(Esquema):
    eventos: list[EventoEntrada] = Field(min_length=1, max_length=200)


class ResultadoEventoSalida(Esquema):
    id: str
    resultado: ResultadoEvento
    motivo: str | None = None
    toma: TomaSalida | None = None


class EventosRespuesta(Esquema):
    resultados: list[ResultadoEventoSalida]


class SyncRespuesta(Esquema):
    hora_servidor: datetime
    recetas: list[RecetaSalida]
    tomas: list[TomaSalida]


FiltroRecetas = Literal["activas", "historial", "todas"]
