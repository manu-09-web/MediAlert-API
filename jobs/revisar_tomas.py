"""Marca tomas perdidas y envía alertas. Uso manual o con cron: python -m jobs.revisar_tomas"""

import logging

from core.database import SessionLocal
from services.notificaciones import AvisoService, obtener_notificador
from services.revision_service import RevisionService

log = logging.getLogger("medialert.revision")


def ejecutar_revision() -> dict[str, int]:
    db = SessionLocal()
    try:
        resultado = RevisionService(db, AvisoService(db, obtener_notificador())).ejecutar()
        if any(resultado.values()):
            log.info("Revisión de tomas: %s", resultado)
        return resultado
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from core.database import Base, engine

    Base.metadata.create_all(engine)
    print(ejecutar_revision())
