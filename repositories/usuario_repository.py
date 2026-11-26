from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from models import Dispositivo, SesionRefresh, Usuario


class UsuarioRepository:
    def __init__(self, db: Session):
        self.db = db

    def buscar_por_id(self, usuario_id: str) -> Usuario | None:
        return self.db.get(Usuario, usuario_id)

    def buscar_por_email(self, email: str) -> Usuario | None:
        return self.db.scalar(select(Usuario).where(Usuario.email == email))

    def agregar(self, usuario: Usuario) -> Usuario:
        self.db.add(usuario)
        self.db.flush()
        return usuario


class SesionRepository:
    def __init__(self, db: Session):
        self.db = db

    def agregar(self, sesion: SesionRefresh) -> SesionRefresh:
        self.db.add(sesion)
        self.db.flush()
        return sesion

    def buscar_vigente(self, token_hash: str, ahora: datetime) -> SesionRefresh | None:
        return self.db.scalar(
            select(SesionRefresh).where(
                SesionRefresh.token_hash == token_hash,
                SesionRefresh.revocada_en.is_(None),
                SesionRefresh.expira_en > ahora,
            )
        )


class DispositivoRepository:
    def __init__(self, db: Session):
        self.db = db

    def guardar(self, installation_id: str, usuario_id: str, fcm_token: str, ahora: datetime) -> Dispositivo:
        dispositivo = self.db.get(Dispositivo, installation_id)
        if dispositivo is None:
            dispositivo = Dispositivo(installation_id=installation_id)
            self.db.add(dispositivo)
        # Si el celular cambia de usuario, el token pasa al nuevo usuario
        dispositivo.usuario_id = usuario_id
        dispositivo.fcm_token = fcm_token
        dispositivo.actualizado_en = ahora
        self.db.flush()
        return dispositivo

    def eliminar(self, installation_id: str, usuario_id: str) -> None:
        self.db.execute(
            delete(Dispositivo).where(
                Dispositivo.installation_id == installation_id, Dispositivo.usuario_id == usuario_id
            )
        )

    def tokens_de(self, usuario_id: str) -> list[str]:
        return list(self.db.scalars(select(Dispositivo.fcm_token).where(Dispositivo.usuario_id == usuario_id)))

    def eliminar_tokens(self, tokens: list[str]) -> None:
        if tokens:
            self.db.execute(delete(Dispositivo).where(Dispositivo.fcm_token.in_(tokens)))
