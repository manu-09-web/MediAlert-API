"""Avisos push. NotificadorFactory elige Firebase o la consola según la configuración."""

import logging
from abc import ABC, abstractmethod
from enum import StrEnum
from functools import lru_cache

from sqlalchemy.orm import Session

from core.config import settings
from repositories.usuario_repository import DispositivoRepository

log = logging.getLogger("medialert.avisos")


class TipoAviso(StrEnum):
    RECETA_NUEVA = "RECETA_NUEVA"
    RECETA_CANCELADA = "RECETA_CANCELADA"
    PACIENTE_VINCULADO = "PACIENTE_VINCULADO"
    ALERTA_CUMPLIMIENTO = "ALERTA_CUMPLIMIENTO"


class Notificador(ABC):
    @abstractmethod
    def enviar(self, tokens: list[str], tipo: TipoAviso, entidad_id: str) -> list[str]:
        """Envía el aviso y devuelve los tokens que ya no son válidos."""


class ConsolaNotificador(Notificador):
    """Para desarrollo: escribe el aviso en la consola en lugar de enviarlo."""

    def enviar(self, tokens: list[str], tipo: TipoAviso, entidad_id: str) -> list[str]:
        log.info("Aviso %s (%s) para %d dispositivo(s)", tipo, entidad_id, len(tokens))
        return []


class FirebaseNotificador(Notificador):
    """Envía mensajes de datos de alta prioridad. No incluye datos de salud, solo tipo e id."""

    def __init__(self, ruta_credenciales: str):
        import firebase_admin
        from firebase_admin import credentials

        try:
            self.app = firebase_admin.get_app("medialert")
        except ValueError:
            self.app = firebase_admin.initialize_app(credentials.Certificate(ruta_credenciales), name="medialert")

    def enviar(self, tokens: list[str], tipo: TipoAviso, entidad_id: str) -> list[str]:
        from firebase_admin import messaging

        mensaje = messaging.MulticastMessage(
            tokens=tokens,
            data={"tipo": str(tipo), "entidadId": entidad_id},
            android=messaging.AndroidConfig(priority="high"),
        )
        respuesta = messaging.send_each_for_multicast(mensaje, app=self.app)
        invalidos = (messaging.UnregisteredError, messaging.SenderIdMismatchError)
        return [
            tokens[i]
            for i, envio in enumerate(respuesta.responses)
            if not envio.success and isinstance(envio.exception, invalidos)
        ]


class NotificadorFactory:
    @staticmethod
    def crear(ruta_credenciales: str | None) -> Notificador:
        if ruta_credenciales:
            return FirebaseNotificador(ruta_credenciales)
        return ConsolaNotificador()


@lru_cache
def obtener_notificador() -> Notificador:
    return NotificadorFactory.crear(settings.firebase_credenciales)


class AvisoService:
    def __init__(self, db: Session, notificador: Notificador):
        self.db = db
        self.dispositivos = DispositivoRepository(db)
        self.notificador = notificador

    def avisar(self, usuario_id: str, tipo: TipoAviso, entidad_id: str) -> None:
        """Un aviso fallido nunca debe romper la operación que lo originó."""
        try:
            tokens = self.dispositivos.tokens_de(usuario_id)
            if not tokens:
                return
            invalidos = self.notificador.enviar(tokens, tipo, entidad_id)
            if invalidos:
                self.dispositivos.eliminar_tokens(invalidos)
                self.db.commit()
        except Exception:
            self.db.rollback()
            log.exception("No se pudo enviar el aviso %s a %s", tipo, usuario_id)
