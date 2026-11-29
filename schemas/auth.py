import re

from pydantic import field_validator, model_validator

from models import Rol
from schemas.base import Esquema

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TELEFONO = re.compile(r"^\+?[0-9]{8,15}$")


def _email(v: str) -> str:
    v = v.strip().lower()
    if not v:
        raise ValueError("Escribe tu correo")
    if len(v) > 120 or not EMAIL.match(v):
        raise ValueError("Correo no válido")
    return v


def validar_telefono(v: str | None) -> str | None:
    """Quita espacios, guiones y paréntesis. Vacío = sin teléfono."""
    if v is None or not v.strip():
        return None
    v = re.sub(r"[\s()-]", "", v)
    if not TELEFONO.match(v):
        raise ValueError("Teléfono no válido (8 a 15 dígitos)")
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


class Preferencias(Esquema):
    """Interruptores de Mi perfil.

    Médico: `avisarAlertas` (3 tomas perdidas), `avisarVinculos` (nuevos pacientes) y
    `avisarConsultas` deciden si llega el aviso push; la alerta o consulta se guarda igual.
    Paciente: `vibracion` y `linterna` las aplica el celular al sonar una toma.
    """

    avisar_alertas: bool
    avisar_vinculos: bool
    avisar_consultas: bool
    vibracion: bool
    linterna: bool


class PerfilEntrada(Esquema):
    """Solo se cambian los campos enviados. `telefono` vacío lo borra."""

    nombre: str | None = None
    telefono: str | None = None

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, v: str | None) -> str | None:
        return None if v is None else RegistroEntrada.validar_nombre(v)

    @field_validator("telefono")
    @classmethod
    def validar_telefono(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return validar_telefono(v) or ""


class PreferenciasEntrada(Esquema):
    """Solo se cambian los campos enviados."""

    avisar_alertas: bool | None = None
    avisar_vinculos: bool | None = None
    avisar_consultas: bool | None = None
    vibracion: bool | None = None
    linterna: bool | None = None


class UsuarioSalida(Esquema):
    id: str
    nombre: str
    email: str
    rol: Rol
    telefono: str | None = None
    preferencias: Preferencias

    @model_validator(mode="before")
    @classmethod
    def desde_modelo(cls, valor):
        # Al convertir el modelo Usuario, agrupa sus columnas de preferencias
        if hasattr(valor, "password_hash"):
            return {
                "id": valor.id,
                "nombre": valor.nombre,
                "email": valor.email,
                "rol": valor.rol,
                "telefono": valor.telefono,
                "preferencias": Preferencias.model_validate(valor),
            }
        return valor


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

