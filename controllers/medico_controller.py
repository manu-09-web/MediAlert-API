from fastapi import APIRouter, Depends, Query, status

from core.dependencies import medico_actual, receta_service, seguimiento_service, vinculacion_service
from models import Usuario
from schemas.receta import FiltroRecetas, RecetaDetalle, RecetaEntrada, RecetaSalida
from schemas.seguimiento import AlertaSalida, PacienteDetalle, PacienteResumen
from schemas.vinculacion import CodigoSalida
from services.receta_service import RecetaService
from services.seguimiento_service import SeguimientoService
from services.vinculacion_service import VinculacionService

router = APIRouter(prefix="/doctor", tags=["Médico"])


@router.post("/link-codes", response_model=CodigoSalida, status_code=status.HTTP_201_CREATED)
def generar_codigo(medico: Usuario = Depends(medico_actual), service: VinculacionService = Depends(vinculacion_service)):
    """Genera un código MED-0000 de un solo uso. El código anterior deja de servir."""
    return service.generar_codigo(medico)


@router.get("/patients", response_model=list[PacienteResumen])
def pacientes(medico: Usuario = Depends(medico_actual), service: SeguimientoService = Depends(seguimiento_service)):
    return service.pacientes(medico)


@router.get("/patients/{paciente_id}", response_model=PacienteDetalle)
def paciente(
    paciente_id: str,
    medico: Usuario = Depends(medico_actual),
    service: SeguimientoService = Depends(seguimiento_service),
):
    return service.paciente(medico, paciente_id)


@router.post(
    "/patients/{paciente_id}/prescriptions", response_model=RecetaSalida, status_code=status.HTTP_201_CREATED
)
def crear_receta(
    paciente_id: str,
    datos: RecetaEntrada,
    medico: Usuario = Depends(medico_actual),
    service: RecetaService = Depends(receta_service),
):
    return service.crear(medico, paciente_id, datos)


@router.get("/patients/{paciente_id}/prescriptions", response_model=list[RecetaSalida])
def recetas_del_paciente(
    paciente_id: str,
    estado: FiltroRecetas = Query("activas"),
    medico: Usuario = Depends(medico_actual),
    service: RecetaService = Depends(receta_service),
):
    return service.listar(medico, paciente_id, estado)


@router.get("/prescriptions/{receta_id}", response_model=RecetaDetalle)
def detalle_receta(
    receta_id: str,
    medico: Usuario = Depends(medico_actual),
    service: RecetaService = Depends(receta_service),
):
    return service.detalle(medico, receta_id)


@router.post("/prescriptions/{receta_id}/cancel", response_model=RecetaSalida)
def cancelar_receta(
    receta_id: str,
    medico: Usuario = Depends(medico_actual),
    service: RecetaService = Depends(receta_service),
):
    return service.cancelar(medico, receta_id)


@router.get("/alerts", response_model=list[AlertaSalida])
def alertas(
    sin_leer: bool = Query(False, alias="sinLeer"),
    medico: Usuario = Depends(medico_actual),
    service: SeguimientoService = Depends(seguimiento_service),
):
    return service.alertas_de(medico, sin_leer)


@router.post("/alerts/{alerta_id}/read", response_model=AlertaSalida)
def marcar_alerta_leida(
    alerta_id: str,
    medico: Usuario = Depends(medico_actual),
    service: SeguimientoService = Depends(seguimiento_service),
):
    return service.marcar_leida(medico, alerta_id)
