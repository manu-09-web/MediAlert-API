from sqlalchemy.orm import Session

from core.config import settings
from models import MensajeContacto, Usuario
from repositories.contacto_repository import ContactoRepository
from schemas.contacto import ContactoEntrada, ContactoInfo, ContactoSalida


class ContactoService:
    def __init__(self, db: Session):
        self.db = db
        self.mensajes = ContactoRepository(db)

    def enviar(self, datos: ContactoEntrada, usuario: Usuario | None) -> ContactoSalida:
        mensaje = self.mensajes.agregar(
            MensajeContacto(
                usuario_id=usuario.id if usuario else None,
                nombre=datos.nombre,
                email=datos.email,
                telefono=datos.telefono,
                asunto=datos.asunto,
                mensaje=datos.mensaje,
            )
        )
        self.db.commit()
        return ContactoSalida(id=mensaje.id, recibido_en=mensaje.creado_en)

    @staticmethod
    def informacion() -> ContactoInfo:
        return ContactoInfo(
            email=settings.contacto_email,
            telefono=settings.contacto_telefono,
            whatsapp=settings.contacto_whatsapp,
        )
