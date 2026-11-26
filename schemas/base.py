from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class Esquema(BaseModel):
    """Base de todos los esquemas: JSON en camelCase para la app de Kotlin."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class PersonaResumen(Esquema):
    id: str
    nombre: str
