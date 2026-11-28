import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

import models  # noqa: F401  (registra las tablas)
from controllers import auth_controller, contacto_controller, medico_controller, paciente_controller
from core.config import settings
from core.database import Base, engine
from core.errors import registrar_errores
from jobs.revisar_tomas import ejecutar_revision

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("medialert")


async def revisar_periodicamente():
    while True:
        try:
            await asyncio.to_thread(ejecutar_revision)
        except Exception:
            log.exception("Falló la revisión automática de tomas")
        await asyncio.sleep(settings.revision_segundos)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    tarea = asyncio.create_task(revisar_periodicamente()) if settings.revision_automatica else None
    yield
    if tarea:
        tarea.cancel()


app = FastAPI(
    title="MediAlert API",
    version="1.0.0",
    description="Prescripción médica, recordatorios de tomas y seguimiento del cumplimiento.",
    lifespan=lifespan,
)
registrar_errores(app)

for router in (
    auth_controller.router,
    contacto_controller.router,
    medico_controller.router,
    paciente_controller.router,
):
    app.include_router(router, prefix="/api/v1")


@app.get("/health", tags=["Estado"])
def salud():
    return {"estado": "ok"}
