from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8-sig", extra="ignore")

    # Base de datos: SQLite para desarrollo, PostgreSQL en AWS
    database_url: str = "sqlite:///./medialert.db"

    # Sesión
    jwt_secret: str
    access_minutos: int = 60
    refresh_dias: int = 30

    # Reglas de negocio
    tolerancia_minutos: int = 120
    posponer_minutos: int = 15
    max_posposiciones: int = 3
    max_consultas_hora: int = 5
    intervalos_horas: list[int] = [4, 6, 8, 12, 24]
    max_duracion_dias: int = 90
    codigo_minutos: int = 15
    max_intentos_codigo: int = 5
    ventana_intentos_minutos: int = 15
    ventana_primera_toma_horas: int = 24
    tomas_para_alerta: int = 3

    # Revisión automática de tomas vencidas
    revision_automatica: bool = True
    revision_segundos: int = 300

    # Cuenta de servicio de Firebase: ruta al JSON o su contenido. Vacío = avisos en consola
    firebase_credenciales: str | None = None
    firebase_credenciales_json: str | None = None

    # Datos que muestra la pantalla Contáctame (correo, teléfono y WhatsApp)
    contacto_email: str = "contacto@medialert.app"
    contacto_telefono: str = "+529610000000"
    contacto_whatsapp: str = "+529610000000"

    @field_validator("jwt_secret")
    @classmethod
    def validar_secreto(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("JWT_SECRET debe tener al menos 32 caracteres")
        return v


settings = Settings()
