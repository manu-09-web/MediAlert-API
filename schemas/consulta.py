from datetime import datetime

from pydantic import field_validator

from schemas.base import Esquema


class PacienteContacto(Esquema):
    id: str
    nombre: str
    email: str


class ConsultaEntrada(Esquema):
    motivo: str
    mensaje: str
    # Opcional: receta sobre la que pregunta (debe ser de este médico)
    receta_id: str | None = None

    @field_validator("motivo")
    @classmethod
    def validar_motivo(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3 or len(v) > 120:
            raise ValueError("El motivo debe tener de 3 a 120 caracteres")
        return v

    @field_validator("mensaje")
    @classmethod
    def validar_mensaje(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 10 or len(v) > 1000:
            raise ValueError("El mensaje debe tener de 10 a 1000 caracteres")
        return v


class ConsultaSalida(Esquema):
    id: str
    paciente: PacienteContacto
    medico_id: str
    receta_id: str | None
    medicamento: str | None
    motivo: str
    mensaje: str
    creada_en: datetime
    leida_en: datetime | None
