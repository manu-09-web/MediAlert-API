from datetime import timedelta

from sqlalchemy.orm import Session

from core import reloj
from core.config import settings
from core.errors import ApiError
from core.security import (
    cifrar_password,
    crear_access_token,
    hash_token,
    no_autenticado,
    nuevo_refresh_token,
    password_correcta,
)
from models import Rol, SesionRefresh, Usuario
from repositories.usuario_repository import DispositivoRepository, SesionRepository, UsuarioRepository
from schemas.auth import (
    AuthRespuesta,
    DispositivoEntrada,
    LoginEntrada,
    LogoutEntrada,
    RefreshEntrada,
    RegistroEntrada,
    PerfilEntrada,
    PreferenciasEntrada,
    UsuarioSalida,
)

NOMBRE_ROL = {Rol.MEDICO: "médico", Rol.PACIENTE: "paciente"}


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.usuarios = UsuarioRepository(db)
        self.sesiones = SesionRepository(db)
        self.dispositivos = DispositivoRepository(db)

    def registrar(self, datos: RegistroEntrada) -> AuthRespuesta:
        if self.usuarios.buscar_por_email(datos.email):
            raise ApiError(409, "EMAIL_EN_USO", "Ese correo ya está registrado")
        # El registro público solo crea pacientes. Los médicos se precargan con el seed.
        usuario = self.usuarios.agregar(
            Usuario(
                nombre=datos.nombre,
                email=datos.email,
                password_hash=cifrar_password(datos.password),
                rol=Rol.PACIENTE,
            )
        )
        return self._nueva_sesion(usuario)

    def iniciar_sesion(self, datos: LoginEntrada) -> AuthRespuesta:
        usuario = self.usuarios.buscar_por_email(datos.email)
        if usuario is None or not password_correcta(datos.password, usuario.password_hash):
            raise ApiError(401, "CREDENCIALES_INVALIDAS", "Correo o contraseña incorrectos")
        if datos.rol and datos.rol != usuario.rol:
            raise ApiError(
                403,
                "ROL_INCORRECTO",
                f"Esta cuenta es de {NOMBRE_ROL[Rol(usuario.rol)]}; elige esa opción para entrar",
            )
        return self._nueva_sesion(usuario)

    def renovar(self, datos: RefreshEntrada) -> AuthRespuesta:
        ahora = reloj.ahora()
        sesion = self.sesiones.buscar_vigente(hash_token(datos.refresh_token), ahora)
        if sesion is None:
            raise no_autenticado()
        usuario = self.usuarios.buscar_por_id(sesion.usuario_id)
        if usuario is None:
            raise no_autenticado()
        # Rotación: el token usado deja de servir
        sesion.revocada_en = ahora
        return self._nueva_sesion(usuario)

    def cerrar_sesion(self, usuario: Usuario, datos: LogoutEntrada) -> None:
        if datos.refresh_token:
            sesion = self.sesiones.buscar_vigente(hash_token(datos.refresh_token), reloj.ahora())
            if sesion and sesion.usuario_id == usuario.id:
                sesion.revocada_en = reloj.ahora()
        if datos.installation_id:
            self.dispositivos.eliminar(datos.installation_id, usuario.id)
        self.db.commit()

    def registrar_dispositivo(self, usuario: Usuario, installation_id: str, datos: DispositivoEntrada) -> None:
        self.dispositivos.guardar(installation_id, usuario.id, datos.fcm_token, reloj.ahora())
        self.db.commit()

    def eliminar_dispositivo(self, usuario: Usuario, installation_id: str) -> None:
        self.dispositivos.eliminar(installation_id, usuario.id)
        self.db.commit()

    def _nueva_sesion(self, usuario: Usuario) -> AuthRespuesta:
        refresh = nuevo_refresh_token()
        self.sesiones.agregar(
            SesionRefresh(
                usuario_id=usuario.id,
                token_hash=hash_token(refresh),
                expira_en=reloj.ahora() + timedelta(days=settings.refresh_dias),
            )
        )
        self.db.commit()
        return AuthRespuesta(
            access_token=crear_access_token(usuario.id, usuario.rol),
            refresh_token=refresh,
            expira_en_segundos=settings.access_minutos * 60,
            usuario=UsuarioSalida.model_validate(usuario),
        )

    def cambiar_preferencias(self, usuario: Usuario, datos: PreferenciasEntrada) -> UsuarioSalida:
        for campo, valor in datos.model_dump(exclude_none=True).items():
            setattr(usuario, campo, valor)
        self.db.commit()
        return UsuarioSalida.model_validate(usuario)

    def actualizar_perfil(self, usuario: Usuario, datos: PerfilEntrada) -> UsuarioSalida:
        cambios = datos.model_dump(exclude_unset=True, exclude_none=True)
        if "nombre" in cambios:
            usuario.nombre = cambios["nombre"]
        if "telefono" in cambios:
            usuario.telefono = cambios["telefono"] or None
        self.db.commit()
        return UsuarioSalida.model_validate(usuario)
