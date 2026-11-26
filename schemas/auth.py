import re

from pydantic import field_validator

from models import Rol
from schemas.base import Esquema

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _email(v: str) -> str:
    v = v.strip().lower()
    if not v:
        raise ValueError("Escribe tu correo")
    if len(v) > 120 or not EMAIL.match(v):
        raise ValueError("Correo no válido")
    return v


class RegistroEntrada(Esquema):
    nombre: str
    email: str
    password: str

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v or len(v) > 80:
            raise ValueError("Escribe tu nombre completo (máximo 80 caracteres)")
        return v

    @field_validator("email")
    @classmethod
    def validar_email(cls, v: str) -> str:
        return _email(v)

    @field_validator("password")
    @classmethod
    def validar_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("La contraseña debe tener al menos 8 caracteres")
        if len(v.encode()) > 72:
            raise ValueError("La contraseña es demasiado larga")
        return v


class LoginEntrada(Esquema):
    email: str
    password: str
    rol: Rol | None = None

    @field_validator("email")
    @classmethod
    def validar_email(cls, v: str) -> str:
        return _email(v)

    @field_validator("password")
    @classmethod
    def validar_password(cls, v: str) -> str:
        if not v:
            raise ValueError("Escribe tu contraseña")
        return v


class RefreshEntrada(Esquema):
    refresh_token: str


class LogoutEntrada(Esquema):
    refresh_token: str | None = None
    installation_id: str | None = None


class UsuarioSalida(Esquema):
    id: str
    nombre: str
    email: str
    rol: Rol


class AuthRespuesta(Esquema):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expira_en_segundos: int
    usuario: UsuarioSalida


class DispositivoEntrada(Esquema):
    fcm_token: str

    @field_validator("fcm_token")
    @classmethod
    def validar_token(cls, v: str) -> str:
        v = v.strip()
        if not v or len(v) > 512:
            raise ValueError("Token de Firebase no válido")
        return v
