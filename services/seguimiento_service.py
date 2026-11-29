"""Seguimiento del médico: pacientes, cumplimiento y alertas."""

from collections import Counter

from sqlalchemy.orm import Session

from core import reloj
from core.errors import no_encontrado
from models import ACTIVAS, EstadoReceta, EstadoToma, Usuario
from repositories.consulta_repository import ConsultaRepository
from repositories.receta_repository import AlertaRepository, RecetaRepository
from repositories.vinculo_repository import VinculoRepository
from schemas.base import PersonaResumen
from schemas.seguimiento import AlertaSalida, PacienteDetalle, PacienteResumen
from services import reglas
from services.mapeos import receta_salida
from services.receta_service import ESTADOS_FILTRO
from services.tratamiento_service import cumplimiento_de


class SeguimientoService:
    def __init__(self, db: Session):
        self.db = db
        self.vinculos = VinculoRepository(db)
        self.recetas = RecetaRepository(db)
        self.alertas = AlertaRepository(db)
        self.consultas = ConsultaRepository(db)

    def pacientes(self, medico: Usuario) -> list[PacienteResumen]:
        sin_leer = Counter(a.paciente_id for a in self.alertas.de_medico(medico.id, solo_sin_leer=True))
        consultas = Counter(c.paciente_id for c in self.consultas.de_medico(medico.id, solo_sin_leer=True))
        resumenes = []
        for vinculo in self.vinculos.de_medico(medico.id):
            paciente = vinculo.paciente
            recetas = self.recetas.listar(paciente.id, ESTADOS_FILTRO["todas"], medico_id=medico.id)
            activas = sorted((r for r in recetas if r.estado in ACTIVAS), key=lambda r: r.creada_en, reverse=True)
            en_curso = [r for r in activas if r.estado == EstadoReceta.EN_CURSO]
            resumenes.append(
                PacienteResumen(
                    id=paciente.id,
                    nombre=paciente.nombre,
                    email=paciente.email,
                    vinculado_en=vinculo.vinculado_en,
                    recetas_activas=len(activas),
                    medicamento_principal=f"{activas[0].medicamento} {activas[0].dosis}" if activas else None,
                    cumplimiento=cumplimiento_de(recetas).porcentaje,
                    perdidas_seguidas=max((reglas.perdidas_seguidas(r) for r in en_curso), default=0),
                    tomas_pospuestas=sum(
                        1
                        for r in en_curso
                        for t in r.tomas
                        if t.estado == EstadoToma.PENDIENTE and t.posposiciones > 0
                    ),
                    alertas_sin_leer=sin_leer[paciente.id],
                    consultas_sin_leer=consultas[paciente.id],
                )
            )
        # Primero quienes necesitan atención
        return sorted(resumenes, key=lambda p: (-p.perdidas_seguidas, -p.alertas_sin_leer, p.nombre))

    def paciente(self, medico: Usuario, paciente_id: str) -> PacienteDetalle:
        vinculo = self.vinculos.buscar(medico.id, paciente_id)
        if vinculo is None:
            raise no_encontrado("PACIENTE_NO_ENCONTRADO", "El paciente no está vinculado contigo")
        recetas = self.recetas.listar(paciente_id, ESTADOS_FILTRO["todas"], medico_id=medico.id)
        activas = [r for r in recetas if r.estado in ACTIVAS]
        return PacienteDetalle(
            id=vinculo.paciente.id,
            nombre=vinculo.paciente.nombre,
            email=vinculo.paciente.email,
            vinculado_en=vinculo.vinculado_en,
            cumplimiento=cumplimiento_de(recetas),
            recetas=[receta_salida(r) for r in activas],
        )

    def alertas_de(self, medico: Usuario, solo_sin_leer: bool) -> list[AlertaSalida]:
        return [self._alerta_salida(a) for a in self.alertas.de_medico(medico.id, solo_sin_leer)]

    def marcar_leida(self, medico: Usuario, alerta_id: str) -> AlertaSalida:
        alerta = self.alertas.buscar(alerta_id, medico.id)
        if alerta is None:
            raise no_encontrado("ALERTA_NO_ENCONTRADA", "La alerta no existe")
        if alerta.leida_en is None:
            alerta.leida_en = reloj.ahora()
            self.db.commit()
        return self._alerta_salida(alerta)

    @staticmethod
    def _alerta_salida(alerta) -> AlertaSalida:
        return AlertaSalida(
            id=alerta.id,
            paciente=PersonaResumen(id=alerta.paciente.id, nombre=alerta.paciente.nombre),
            receta_id=alerta.receta_id,
            medicamento=f"{alerta.receta.medicamento} {alerta.receta.dosis}",
            intervalo_horas=alerta.receta.intervalo_horas,
            perdidas=alerta.perdidas,
            creada_en=alerta.creada_en,
            leida_en=alerta.leida_en,
        )
