from fastapi import APIRouter, Depends, Path, Response, status

from core.dependencies import auth_service, usuario_actual
from models import Usuario
from schemas.auth import (
    AuthRespuesta,
    DispositivoEntrada,
    LoginEntrada,
    LogoutEntrada,
    PerfilEntrada,
    PreferenciasEntrada,
    RefreshEntrada,
    RegistroEntrada,
    UsuarioSalida,
)
from services.auth_service import AuthService

router = APIRouter(tags=["Autenticación"])

ID_INSTALACION = Path(min_length=1, max_length=100)


@router.post("/auth/register", response_model=AuthRespuesta, status_code=status.HTTP_201_CREATED)
def registrar(datos: RegistroEntrada, service: AuthService = Depends(auth_service)):
    """Crea una cuenta de paciente. Las cuentas de médico se precargan."""
    return service.registrar(datos)


@router.post("/auth/login", response_model=AuthRespuesta)
def iniciar_sesion(datos: LoginEntrada, service: AuthService = Depends(auth_service)):
    """`rol` es opcional: si se envía y no coincide con la cuenta, responde 403."""
    return service.iniciar_sesion(datos)


@router.post("/auth/refresh", response_model=AuthRespuesta)
def renovar(datos: RefreshEntrada, service: AuthService = Depends(auth_service)):
    return service.renovar(datos)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def cerrar_sesion(
    datos: LogoutEntrada,
    usuario: Usuario = Depends(usuario_actual),
    service: AuthService = Depends(auth_service),
):
    service.cerrar_sesion(usuario, datos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/users/me", response_model=UsuarioSalida)
@router.get("/me", response_model=UsuarioSalida, include_in_schema=False)
def perfil(usuario: Usuario = Depends(usuario_actual)):
    """Perfil y rol del usuario de la sesión. `/me` queda como alias."""
    return UsuarioSalida.model_validate(usuario)


@router.patch("/users/me", response_model=UsuarioSalida)
def actualizar_perfil(
    datos: PerfilEntrada,
    usuario: Usuario = Depends(usuario_actual),
    service: AuthService = Depends(auth_service),
):
    """Cambia el nombre o el teléfono. El correo y el rol no se cambian."""
    return service.actualizar_perfil(usuario, datos)


@router.patch("/users/me/preferences", response_model=UsuarioSalida)
def cambiar_preferencias(
    datos: PreferenciasEntrada,
    usuario: Usuario = Depends(usuario_actual),
    service: AuthService = Depends(auth_service),
):
    """Interruptores de Mi perfil. Solo cambia los campos enviados."""
    return service.cambiar_preferencias(usuario, datos)


@router.put("/me/devices/{installation_id}", status_code=status.HTTP_204_NO_CONTENT)
def registrar_dispositivo(
    datos: DispositivoEntrada,
    installation_id: str = ID_INSTALACION,
    usuario: Usuario = Depends(usuario_actual),
    service: AuthService = Depends(auth_service),
):
    service.registrar_dispositivo(usuario, installation_id, datos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/me/devices/{installation_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_dispositivo(
    installation_id: str = ID_INSTALACION,
    usuario: Usuario = Depends(usuario_actual),
    service: AuthService = Depends(auth_service),
):
    service.eliminar_dispositivo(usuario, installation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
