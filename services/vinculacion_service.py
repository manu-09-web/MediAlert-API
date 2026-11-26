import secrets
from datetime import timedelta

from sqlalchemy.orm import Session

from core import reloj
from core.config import settings
from core.errors import ApiError, conflicto
from models import CodigoVinculacion, Usuario, Vinculo
from repositories.vinculo_repository import VinculoRepository
from schemas.vinculacion import CanjearEntrada, CodigoSalida, MedicoVinculadoSalida
from services.mapeos import medico_vinculado
from services.notificaciones import AvisoService, TipoAviso


class VinculacionService:
    def __init__(self, db: Session, avisos: AvisoService):
        self.db = db
        self.vinculos = VinculoRepository(db)
        self.avisos = avisos

    def generar_codigo(self, medico: Usuario) -> CodigoSalida:
        ahora = reloj.ahora()
        # Al generar uno nuevo, el código anterior deja de servir
        self.vinculos.invalidar_codigos(medico.id, ahora)
        for _ in range(30):
            codigo = f"MED-{secrets.randbelow(10_000):04d}"
            if self.vinculos.codigo_vigente(codigo, ahora) is None:
                break
        else:
            raise ApiError(503, "CODIGOS_AGOTADOS", "No se pudo generar un código, intenta de nuevo")
        registro = self.vinculos.agregar_codigo(
            CodigoVinculacion(
                codigo=codigo,
                medico_id=medico.id,
                expira_en=ahora + timedelta(minutes=settings.codigo_minutos),
            )
        )
        self.db.commit()
        return CodigoSalida(
            codigo=registro.codigo,
            expira_en=registro.expira_en,
            vigencia_segundos=settings.codigo_minutos * 60,
        )

    def canjear(self, paciente: Usuario, datos: CanjearEntrada) -> MedicoVinculadoSalida:
        ahora = reloj.ahora()
        codigo = self.vinculos.codigo_vigente(datos.codigo, ahora)
        if codigo is None:
            raise ApiError(400, "CODIGO_INVALIDO", "El código no es válido o ya expiró")
        if self.vinculos.buscar(codigo.medico_id, paciente.id):
            raise conflicto("YA_VINCULADO", "Ya estás vinculado con este médico")
        codigo.usado_por = paciente.id
        codigo.usado_en = ahora
        vinculo = self.vinculos.agregar(Vinculo(medico_id=codigo.medico_id, paciente_id=paciente.id))
        self.db.commit()
        self.avisos.avisar(codigo.medico_id, TipoAviso.PACIENTE_VINCULADO, paciente.id)
        return medico_vinculado(vinculo)

    def medicos_de(self, paciente: Usuario) -> list[MedicoVinculadoSalida]:
        return [medico_vinculado(v) for v in self.vinculos.de_paciente(paciente.id)]
