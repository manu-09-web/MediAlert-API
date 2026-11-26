import uuid
from datetime import datetime, timezone


def ahora() -> datetime:
    """Hora actual en UTC. Las pruebas la reemplazan para simular el paso del tiempo."""
    return datetime.now(timezone.utc).replace(microsecond=0)


def nuevo_id() -> str:
    return str(uuid.uuid4())
