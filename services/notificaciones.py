"""Avisos push. NotificadorFactory elige Firebase o la consola según la configuración."""

import json
import logging
from abc import ABC, abstractmethod
from enum import StrEnum
from functools import lru_cache

from sqlalchemy.orm import Session

from core.config import settings
from repositories.usuario_repository import DispositivoRepository, UsuarioRepository

log = logging.getLogger("medialert.avisos")


class TipoAviso(StrEnum):
    RECETA_NUEVA = "RECETA_NUEVA"
    RECETA_CANCELADA = "RECETA_CANCELADA"
    PACIENTE_VINCULADO = "PACIENTE_VINCULADO"
    ALERTA_CUMPLIMIENTO = "ALERTA_CUMPLIMIENTO"
    CONSULTA_NUEVA = "CONSULTA_NUEVA"


# Textos genéricos: nunca incluyen nombres de medicamentos (privacidad en pantalla de bloqueo)
TEXTOS = {
    TipoAviso.RECETA_NUEVA: ("Nueva receta", "Tu médico te envió una receta nueva"),
    TipoAviso.RECETA_CANCELADA: ("Receta cancelada", "Tu médico canceló una de tus recetas"),
    TipoAviso.PACIENTE_VINCULADO: ("Nuevo paciente", "Un paciente se vinculó contigo"),
    TipoAviso.ALERTA_CUMPLIMIENTO: ("Alerta de seguimiento", "Un paciente perdió varias tomas seguidas"),
    TipoAviso.CONSULTA_NUEVA: ("Nueva consulta", "Un paciente te envió una consulta"),
}

# Preferencia de Mi perfil que permite cada aviso. Los avisos del paciente siempre se envían
PREFERENCIA = {
    TipoAviso.PACIENTE_VINCULADO: "avisar_vinculos",
    TipoAviso.ALERTA_CUMPLIMIENTO: "avisar_alertas",
    TipoAviso.CONSULTA_NUEVA: "avisar_consultas",
}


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

    def __init__(self, credencial: str | dict):
        """`credencial` es la ruta al JSON de la cuenta de servicio o su contenido ya leído."""
        import firebase_admin
        from firebase_admin import credentials

        try:
            self.app = firebase_admin.get_app("medialert")
        except ValueError:
            self.app = firebase_admin.initialize_app(credentials.Certificate(credencial), name="medialert")

    def enviar(self, tokens: list[str], tipo: TipoAviso, entidad_id: str) -> list[str]:
        from firebase_admin import messaging

        titulo, cuerpo = TEXTOS[tipo]
        mensaje = messaging.MulticastMessage(
            tokens=tokens,
            data={"tipo": str(tipo), "entidadId": entidad_id, "titulo": titulo, "cuerpo": cuerpo},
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
    def crear(ruta: str | None = None, contenido_json: str | None = None) -> Notificador:
        if contenido_json:
            log.info("Avisos push: Firebase (credencial desde variable de entorno)")
            return FirebaseNotificador(json.loads(contenido_json))
        if ruta:
            log.info("Avisos push: Firebase (credencial desde %s)", ruta)
            return FirebaseNotificador(ruta)
        log.warning("Avisos push: solo consola, falta la credencial de Firebase")
        return ConsolaNotificador()


@lru_cache
def obtener_notificador() -> Notificador:
    return NotificadorFactory.crear(settings.firebase_credenciales, settings.firebase_credenciales_json)


class AvisoService:
    def __init__(self, db: Session, notificador: Notificador):
        self.db = db
        self.dispositivos = DispositivoRepository(db)
        self.usuarios = UsuarioRepository(db)
        self.notificador = notificador

    def avisar(self, usuario_id: str, tipo: TipoAviso, entidad_id: str) -> None:
        """Un aviso fallido nunca debe romper la operación que lo originó."""
        try:
            preferencia = PREFERENCIA.get(tipo)
            if preferencia:
                usuario = self.usuarios.buscar_por_id(usuario_id)
                if usuario is None or not getattr(usuario, preferencia):
                    return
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
