from datetime import datetime

from schemas.base import Esquema, PersonaResumen
from schemas.receta import RecetaSalida


class Cumplimiento(Esquema):
    porcentaje: int | None
    tomadas: int
    omitidas: int
    perdidas: int
    resueltas: int


class PacienteResumen(Esquema):
    id: str
    nombre: str
    email: str
    vinculado_en: datetime
    recetas_activas: int
    medicamento_principal: str | None
    cumplimiento: int | None
    perdidas_seguidas: int
    tomas_pospuestas: int
    alertas_sin_leer: int
    consultas_sin_leer: int


class PacienteDetalle(Esquema):
    id: str
    nombre: str
    email: str
    vinculado_en: datetime
    cumplimiento: Cumplimiento
    recetas: list[RecetaSalida]


class AlertaSalida(Esquema):
    id: str
    paciente: PersonaResumen
    receta_id: str
    medicamento: str
    intervalo_horas: int
    perdidas: int
    creada_en: datetime
    leida_en: datetime | None
