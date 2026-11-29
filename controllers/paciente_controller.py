from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import AwareDatetime

from core.dependencies import consulta_service, paciente_actual, tratamiento_service, vinculacion_service
from models import Usuario
from schemas.consulta import ConsultaEntrada, ConsultaSalida
from schemas.receta import (
    EventosEntrada,
    EventosRespuesta,
    FiltroRecetas,
    IniciarEntrada,
    RecetaDetalle,
    RecetaSalida,
    SyncRespuesta,
    TomaSalida,
)
from schemas.seguimiento import Cumplimiento
from schemas.vinculacion import CanjearEntrada, MedicoVinculadoSalida
from services.consulta_service import ConsultaService
from services.tratamiento_service import TratamientoService
from services.vinculacion_service import VinculacionService

router = APIRouter(prefix="/patient", tags=["Paciente"])


@router.post("/link-codes/redeem", response_model=MedicoVinculadoSalida, status_code=status.HTTP_201_CREATED)
def canjear_codigo(
    datos: CanjearEntrada,
    paciente: Usuario = Depends(paciente_actual),
    service: VinculacionService = Depends(vinculacion_service),
):
    return service.canjear(paciente, datos)


@router.get("/doctors", response_model=list[MedicoVinculadoSalida])
def medicos(paciente: Usuario = Depends(paciente_actual), service: VinculacionService = Depends(vinculacion_service)):
    return service.medicos_de(paciente)


@router.delete("/doctors/{medico_id}", status_code=status.HTTP_204_NO_CONTENT)
def desvincular_medico(
    medico_id: str,
    paciente: Usuario = Depends(paciente_actual),
    service: VinculacionService = Depends(vinculacion_service),
):
    """Quita al médico de Mis médicos. Responde 409 si aún hay tratamientos activos con él."""
    service.desvincular(medico_id, paciente.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/doctors/{medico_id}/consultations", response_model=ConsultaSalida, status_code=status.HTTP_201_CREATED
)
def enviar_consulta(
    medico_id: str,
    datos: ConsultaEntrada,
    paciente: Usuario = Depends(paciente_actual),
    service: ConsultaService = Depends(consulta_service),
):
    """Contactar médico: envía una consulta rápida y avisa al médico por push."""
    return service.enviar(paciente, medico_id, datos)


@router.get("/prescriptions", response_model=list[RecetaSalida])
def recetas(
    estado: FiltroRecetas = Query("activas"),
    paciente: Usuario = Depends(paciente_actual),
    service: TratamientoService = Depends(tratamiento_service),
):
    return service.listar(paciente, estado)


@router.get("/prescriptions/{receta_id}", response_model=RecetaDetalle)
def detalle_receta(
    receta_id: str,
    paciente: Usuario = Depends(paciente_actual),
    service: TratamientoService = Depends(tratamiento_service),
):
    return service.detalle(paciente, receta_id)


@router.post("/prescriptions/{receta_id}/start", response_model=RecetaDetalle)
def iniciar_tratamiento(
    receta_id: str,
    datos: IniciarEntrada,
    paciente: Usuario = Depends(paciente_actual),
    service: TratamientoService = Depends(tratamiento_service),
):
    """Genera todas las tomas. Repetir la petición devuelve las mismas tomas."""
    return service.iniciar(paciente, receta_id, datos)


@router.get("/doses", response_model=list[TomaSalida])
def tomas(
    desde: AwareDatetime,
    hasta: AwareDatetime,
    paciente: Usuario = Depends(paciente_actual),
    service: TratamientoService = Depends(tratamiento_service),
):
    """Tomas entre dos fechas (por ejemplo, el inicio y el fin del día local del paciente)."""
    return service.tomas_en_rango(paciente, desde, hasta)


@router.get("/summary", response_model=Cumplimiento)
def resumen(paciente: Usuario = Depends(paciente_actual), service: TratamientoService = Depends(tratamiento_service)):
    return service.resumen(paciente)


@router.get("/sync", response_model=SyncRespuesta)
def sincronizar(
    desde: AwareDatetime | None = None,
    paciente: Usuario = Depends(paciente_actual),
    service: TratamientoService = Depends(tratamiento_service),
):
    """Sin `desde` devuelve todo. Después, envía la `horaServidor` de la respuesta anterior."""
    return service.sincronizar(paciente, desde)


@router.post("/dose-events", response_model=EventosRespuesta)
def registrar_respuestas(
    datos: EventosEntrada,
    paciente: Usuario = Depends(paciente_actual),
    service: TratamientoService = Depends(tratamiento_service),
):
    """Recibe respuestas en lote. Reenviar el mismo `id` no duplica la respuesta."""
    return service.registrar_eventos(paciente, datos)
