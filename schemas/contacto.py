import re
from datetime import datetime

from pydantic import field_validator

from schemas.auth import _email
from schemas.base import Esquema

TELEFONO = re.compile(r"^\+?[0-9]{8,15}$")


class ContactoEntrada(Esquema):
    nombre: str
    email: str
    telefono: str | None = None
    asunto: str
    mensaje: str

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v or len(v) > 80:
            raise ValueError("Escribe tu nombre (máximo 80 caracteres)")
        return v

    @field_validator("email")
    @classmethod
    def validar_email(cls, v: str) -> str:
        return _email(v)

    @field_validator("telefono")
    @classmethod
    def validar_telefono(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        v = re.sub(r"[\s()-]", "", v)
        if not TELEFONO.match(v):
            raise ValueError("Teléfono no válido (8 a 15 dígitos)")
        return v

    @field_validator("asunto")
    @classmethod
    def validar_asunto(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3 or len(v) > 120:
            raise ValueError("El asunto debe tener de 3 a 120 caracteres")
        return v

    @field_validator("mensaje")
    @classmethod
    def validar_mensaje(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 10 or len(v) > 2000:
            raise ValueError("El mensaje debe tener de 10 a 2000 caracteres")
        return v


class ContactoSalida(Esquema):
    id: str
    recibido_en: datetime


class ContactoInfo(Esquema):
    email: str
    telefono: str
    whatsapp: str
