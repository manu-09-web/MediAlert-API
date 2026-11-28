from fastapi import APIRouter, Depends, status

from core.dependencies import contacto_service, usuario_opcional
from models import Usuario
from schemas.contacto import ContactoEntrada, ContactoInfo, ContactoSalida
from services.contacto_service import ContactoService

router = APIRouter(prefix="/contact", tags=["Contáctame"])


@router.get("", response_model=ContactoInfo)
def informacion_contacto(service: ContactoService = Depends(contacto_service)):
    """Correo, teléfono y WhatsApp para abrir con Intents desde la app."""
    return service.informacion()


@router.post("", response_model=ContactoSalida, status_code=status.HTTP_201_CREATED)
def enviar_mensaje(
    datos: ContactoEntrada,
    usuario: Usuario | None = Depends(usuario_opcional),
    service: ContactoService = Depends(contacto_service),
):
    """Guarda el formulario de Contáctame. Funciona con o sin sesión iniciada."""
    return service.enviar(datos, usuario)
