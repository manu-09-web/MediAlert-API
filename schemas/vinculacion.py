from datetime import datetime

from pydantic import field_validator

from schemas.base import Esquema


class CodigoSalida(Esquema):
    codigo: str
    expira_en: datetime
    vigencia_segundos: int


class CanjearEntrada(Esquema):
    codigo: str

    @field_validator("codigo")
    @classmethod
    def normalizar(cls, v: str) -> str:
        v = v.strip().upper().replace(" ", "")
        if not v:
            raise ValueError("Escribe el código de vinculación")
        if not v.startswith("MED-"):
            v = f"MED-{v}"
        return v


class TratamientoResumen(Esquema):
    id: str
    medicamento: str
    dosis: str
    estado: str


class MedicoVinculadoSalida(Esquema):
    id: str
    nombre: str
    email: str
    telefono: str | None
    vinculado_en: datetime
    tratamientos_activos: list[TratamientoResumen] = []
