from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from core.database import get_db
from core.errors import ApiError
from core.security import leer_access_token, no_autenticado
from models import Rol, Usuario
from repositories.usuario_repository import UsuarioRepository
from services.auth_service import AuthService
from services.consulta_service import ConsultaService
from services.contacto_service import ContactoService
from services.notificaciones import AvisoService, obtener_notificador
from services.receta_service import RecetaService
from services.seguimiento_service import SeguimientoService
from services.tratamiento_service import TratamientoService
from services.vinculacion_service import VinculacionService

bearer = HTTPBearer(auto_error=False)


def aviso_service(db: Session = Depends(get_db)) -> AvisoService:
    return AvisoService(db, obtener_notificador())


def auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(db)


def vinculacion_service(db: Session = Depends(get_db), avisos: AvisoService = Depends(aviso_service)):
    return VinculacionService(db, avisos)


def receta_service(db: Session = Depends(get_db), avisos: AvisoService = Depends(aviso_service)):
    return RecetaService(db, avisos)


def tratamiento_service(db: Session = Depends(get_db), avisos: AvisoService = Depends(aviso_service)):
    return TratamientoService(db, avisos)


def seguimiento_service(db: Session = Depends(get_db)) -> SeguimientoService:
    return SeguimientoService(db)


def contacto_service(db: Session = Depends(get_db)) -> ContactoService:
    return ContactoService(db)


def consulta_service(db: Session = Depends(get_db), avisos: AvisoService = Depends(aviso_service)):
    return ConsultaService(db, avisos)


def usuario_opcional(
    credenciales: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Usuario | None:
    """Para rutas públicas que también aceptan sesión, como Contáctame."""
    if credenciales is None:
        return None
    return UsuarioRepository(db).buscar_por_id(leer_access_token(credenciales.credentials))


def usuario_actual(
    credenciales: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    if credenciales is None:
        raise no_autenticado()
    usuario = UsuarioRepository(db).buscar_por_id(leer_access_token(credenciales.credentials))
    if usuario is None:
        raise no_autenticado()
    return usuario


def _con_rol(rol: Rol):
    def verificar(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
        if usuario.rol != rol:
            raise ApiError(403, "SIN_PERMISO", "Tu cuenta no tiene acceso a esta función")
        return usuario

    return verificar


medico_actual = _con_rol(Rol.MEDICO)
paciente_actual = _con_rol(Rol.PACIENTE)
