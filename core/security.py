import hashlib
import secrets
from datetime import timedelta

import bcrypt
import jwt

from core import reloj
from core.config import settings
from core.errors import ApiError


def cifrar_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def password_correcta(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def crear_access_token(usuario_id: str, rol: str) -> str:
    vence = reloj.ahora() + timedelta(minutes=settings.access_minutos)
    payload = {"sub": usuario_id, "rol": rol, "tipo": "access", "exp": vence}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def no_autenticado() -> ApiError:
    return ApiError(401, "NO_AUTENTICADO", "Tu sesión expiró, inicia sesión de nuevo")


def leer_access_token(token: str) -> str:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        if payload.get("tipo") != "access":
            raise no_autenticado()
        return str(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise no_autenticado()


def nuevo_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
