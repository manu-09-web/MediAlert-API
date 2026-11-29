# MediAlert API

API REST de **MediAlert**, la app Android para que el médico recete, el paciente reciba recordatorios de cada toma y el médico dé seguimiento al cumplimiento.

Hecha con **FastAPI + SQLAlchemy**. En desarrollo usa **SQLite** y en producción usa **PostgreSQL** en el mismo servidor EC2 de AWS, cambiando solo `DATABASE_URL`.

- **URL de la API:** `https://medialert-api.duckdns.org/api/v1/`
- **Documentación Swagger:** https://medialert-api.duckdns.org/docs
- **Despliegue en AWS:** ver [DEPLOY.md](DEPLOY.md)
- **Diagrama de la base de datos:** [docs/medialert.dbml](docs/medialert.dbml), para pegar en dbdiagram.io

## Estructura

```text
core/          Configuración, base de datos, seguridad, errores y dependencias
models/        Tablas (usuarios, vínculos, recetas, tomas, eventos y alertas)
schemas/       Entrada y salida de la API (JSON en camelCase)
repositories/  Consultas a la base de datos
services/      Reglas de negocio y avisos push
controllers/   Rutas de la API por rol
jobs/          Revisión de tomas perdidas
scripts/       Carga de médicos precargados
tests/         Pruebas automáticas
```

Patrones usados: **Repository** (repositories), **Factory** (`NotificadorFactory` elige Firebase o consola) e **inyección de dependencias** con `Depends` de FastAPI.

## Cómo correrla

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
copy medicos.example.json medicos.json
python -m scripts.seed_medicos
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

1. En `.env`, cambia `JWT_SECRET` por una clave de al menos 32 caracteres.
2. En `medicos.json`, pon la contraseña de cada médico. Ese archivo no se sube a git.
3. La documentación interactiva queda en `http://localhost:8000/docs`.
4. Desde el emulador de Android, la URL base es `http://10.0.2.2:8000/api/v1/`.

Pruebas:

```bash
pytest
```

## Convenciones para la app

- Base: `/api/v1`. Las rutas privadas usan `Authorization: Bearer <accessToken>`.
- JSON en **camelCase**. Las fechas van en ISO 8601 con zona horaria y la API responde en UTC (`2026-11-26T14:00:00Z`).
- Los IDs son UUID en texto.
- Todos los errores tienen esta forma:

```json
{ "codigo": "CODIGO_INVALIDO", "mensaje": "El código no es válido o ya expiró", "detalles": null }
```

Con `422 VALIDACION`, `detalles` trae `[{ "campo": "intervaloHoras", "mensaje": "..." }]` para mostrarlo bajo cada campo.

## Endpoints

| Método | Ruta | Rol | Pantalla de Figma | Qué hace |
| --- | --- | --- | --- | --- |
| POST | `/auth/register` | Público | Crear cuenta | Crea una cuenta de **paciente** |
| POST | `/auth/login` | Público | Iniciar sesión | `rol` opcional (`MEDICO` o `PACIENTE`); si no coincide responde `403 ROL_INCORRECTO` |
| POST | `/auth/refresh` | Público | — | Renueva la sesión; el refresh token anterior deja de servir |
| POST | `/auth/logout` | Autenticado | Cerrar sesión | Revoca la sesión y quita el dispositivo |
| GET | `/users/me` | Autenticado | Mi perfil | Perfil, rol, `telefono` y `preferencias` (`/me` funciona como alias) |
| PATCH | `/users/me` | Autenticado | Mi perfil | Cambia `nombre` o `telefono`; el correo y el rol no cambian |
| PATCH | `/users/me/preferences` | Autenticado | Mi perfil | Cambia solo los interruptores enviados |
| GET | `/contact` | Público | Contáctanos | Correo, teléfono y WhatsApp de MediAlert para abrir con Intents |
| POST | `/contact` | Público | Contáctanos | Envía el formulario; si hay sesión, lo asocia al usuario |
| PUT | `/me/devices/{installationId}` | Autenticado | Permisos | Registra el token de Firebase (`fcmToken`) |
| DELETE | `/me/devices/{installationId}` | Autenticado | — | Quita el dispositivo |
| POST | `/doctor/link-codes` | Médico | Vincular paciente | Genera `MED-0000`, válido 15 minutos y de un solo uso |
| GET | `/doctor/patients` | Médico | Panel médico | Pacientes con cumplimiento, tomas perdidas seguidas y alertas |
| GET | `/doctor/patients/{id}` | Médico | Detalle paciente | Cumplimiento y recetas activas |
| DELETE | `/doctor/patients/{id}` | Médico | — | Desvincula al paciente; `409 TRATAMIENTOS_ACTIVOS` si tiene recetas activas |
| POST | `/doctor/patients/{id}/prescriptions` | Médico | Crear receta | Emite la receta y avisa al paciente |
| GET | `/doctor/patients/{id}/prescriptions?estado=activas\|historial\|todas` | Médico | Detalle paciente | Recetas del paciente |
| GET | `/doctor/prescriptions/{id}` | Médico | — | Receta con todas sus tomas |
| POST | `/doctor/prescriptions/{id}/cancel` | Médico | Detalle paciente | Cancela la receta y sus tomas pendientes |
| GET | `/doctor/alerts?sinLeer=true` | Médico | Panel médico | Alertas por tomas perdidas |
| POST | `/doctor/alerts/{id}/read` | Médico | Alertas | Marca una alerta como leída |
| GET | `/doctor/consultations?sinLeer=true` | Médico | — | Consultas de sus pacientes, de la más nueva a la más vieja |
| POST | `/doctor/consultations/{id}/read` | Médico | — | Marca una consulta como leída |
| POST | `/patient/link-codes/redeem` | Paciente | Vincular médico | Canjea el código; acepta `MED-8492` o solo `8492`. Tras 5 fallos en 15 minutos responde `429 DEMASIADOS_INTENTOS` |
| GET | `/patient/doctors` | Paciente | Mis médicos, Contactar médico | Médicos vinculados con `telefono` y `tratamientosActivos` |
| DELETE | `/patient/doctors/{id}` | Paciente | — | Desvincula al médico; `409 TRATAMIENTOS_ACTIVOS` si hay recetas activas con él |
| POST | `/patient/doctors/{id}/consultations` | Paciente | Contactar médico | Envía `motivo`, `mensaje` y `recetaId` opcional; avisa al médico. Más de 5 por hora responde `429 DEMASIADAS_CONSULTAS` |
| GET | `/patient/prescriptions?estado=activas\|historial\|todas` | Paciente | Mis recetas, Historial | Recetas con su conteo de tomas |
| GET | `/patient/prescriptions/{id}` | Paciente | Iniciar tratamiento | Receta con sus tomas |
| POST | `/patient/prescriptions/{id}/start` | Paciente | Iniciar tratamiento | Genera las tomas a partir de `primeraToma` |
| GET | `/patient/doses?desde=&hasta=` | Paciente | Hoy, Registro de tomas | Tomas en un rango (máximo 31 días) |
| GET | `/patient/summary` | Paciente | Historial | Cumplimiento general |
| GET | `/patient/sync?desde=` | Paciente | — | Cambios para guardar en Room |
| POST | `/patient/dose-events` | Paciente | Notificación, Hoy | Respuestas Tomar, Posponer y Omitir |

Para las tomas de hoy, envía como `desde` y `hasta` el inicio y el fin del día **local** del paciente, convertidos a UTC.

### Ejemplos

Crear receta (`POST /doctor/patients/{id}/prescriptions`):

```json
{
  "medicamento": "Ibuprofeno",
  "dosis": "400 mg (1 tableta)",
  "intervaloHoras": 8,
  "duracionDias": 5,
  "indicaciones": "Tomar después de los alimentos con agua.",
  "metodoFirma": "HUELLA"
}
```

`metodoFirma` es `HUELLA` o `CREDENCIAL_DISPOSITIVO` (PIN o patrón). La app lo envía después de que `BiometricPrompt` confirma la identidad; la receta guarda `metodoFirma` y `firmadaEn`.

Cada toma trae `limiteRespuesta` (hora en que se marcará como perdida) y `maxPosposiciones`, para la pantalla de recordatorio: “Pospuesta 1 de 3 veces”.

Iniciar tratamiento (`POST /patient/prescriptions/{id}/start`):

```json
{ "primeraToma": "2026-11-26T14:00:00Z" }
```

Responder recordatorios (`POST /patient/dose-events`). El `id` de cada evento lo genera la app con `UUID.randomUUID()`:

```json
{
  "eventos": [
    { "id": "6f1c7a52-3f7e-4b43-9c11-0a3f2f5f7f10", "tomaId": "…", "tipo": "TOMAR", "ocurridoEn": "2026-11-26T14:03:12Z" }
  ]
}
```

Cada evento regresa `APLICADO`, `DUPLICADO` o `RECHAZADO` con su `motivo`: `TOMA_NO_ENCONTRADA`, `FECHA_FUTURA`, `RECETA_CANCELADA`, `FUERA_DE_TOLERANCIA`, `TOMA_NO_PENDIENTE`, `LIMITE_POSPOSICIONES` o `TOMA_YA_RESPONDIDA`.

### CRUD por proceso de negocio

| Proceso | Crear | Leer | Actualizar | Eliminar |
| --- | --- | --- | --- | --- |
| Cuentas | `POST /auth/register` | `GET /users/me` | `PATCH /users/me`, `PATCH /users/me/preferences` | `POST /auth/logout` (sesión), `DELETE /me/devices/{id}` |
| 1. Vinculación médico–paciente | `POST /doctor/link-codes`, `POST /patient/link-codes/redeem` | `GET /doctor/patients`, `GET /patient/doctors` | — | `DELETE /doctor/patients/{id}`, `DELETE /patient/doctors/{id}` |
| 2. Recetas | `POST /doctor/patients/{id}/prescriptions` | `GET …/prescriptions`, `GET …/prescriptions/{id}` | `POST /patient/prescriptions/{id}/start` | `POST /doctor/prescriptions/{id}/cancel` (baja lógica) |
| 3. Tomas y seguimiento | Las genera `start` | `GET /patient/doses`, `GET /patient/sync`, `GET /doctor/alerts` | `POST /patient/dose-events`, `POST /doctor/alerts/{id}/read` | — (el historial médico no se borra) |
| Contacto | `POST /contact`, `POST /patient/doctors/{id}/consultations` | `GET /contact`, `GET /doctor/consultations` | `POST /doctor/consultations/{id}/read` | — |

Las recetas emitidas no se editan ni se borran: por seguridad del paciente se **cancelan** y se emite otra, y quedan en el historial.

## Contáctame

La app tiene dos pantallas de contacto y ambas cumplen “formulario a la API + Intents”:

- **Contactar médico** (paciente): con `email` y `telefono` de `GET /patient/doctors` abre el correo (`mailto:`), la llamada (`tel:`) y WhatsApp (`https://wa.me/<número>`). “Enviar consulta rápida” usa `POST /patient/doctors/{id}/consultations` y avisa al médico por push.
- **Contáctanos** (desde Mi perfil, para ambos roles): `GET /contact` da el correo, teléfono y WhatsApp de MediAlert, y `POST /contact` guarda el formulario.

## Estados

| Receta | Pantalla | | Toma | Significado |
| --- | --- | --- | --- | --- |
| `POR_INICIAR` | Mis recetas | | `PENDIENTE` | Aún no se responde |
| `EN_CURSO` | Mis recetas | | `TOMADA` | El paciente la tomó (`tomadaEn` = hora real) |
| `FINALIZADA` | Historial | | `OMITIDA` | El paciente decidió no tomarla |
| `CANCELADA` | Historial | | `PERDIDA` | Pasaron 2 horas sin respuesta |
| | | | `CANCELADA` | El médico canceló la receta |

Cumplimiento = tomadas / (tomadas + omitidas + perdidas) × 100. Es `null` mientras no haya tomas resueltas.

## Flujo sin conexión para la app

1. Al iniciar sesión, llama `GET /patient/sync` sin `desde` y guarda todo en Room.
2. Guarda `horaServidor` y úsalo como `desde` en la siguiente sincronización.
3. Guarda los registros con *upsert* por `id`: la API puede volver a enviar cambios del mismo segundo.
4. Programa con AlarmManager las tomas `PENDIENTE` de las próximas 48 horas y quita las alarmas de las tomas `CANCELADA`.
5. Cuando el paciente responda, guarda el evento en Room y envíalo con WorkManager. Si falla, reenvía el mismo `id`.

## Avisos push

Si `FIREBASE_CREDENCIALES` está vacío, los avisos solo se escriben en la consola. Con la ruta al JSON de la cuenta de servicio, se envían por Firebase como **mensajes de datos** de alta prioridad, sin nombres de medicamentos:

```json
{ "tipo": "RECETA_NUEVA", "entidadId": "<id de la receta>", "titulo": "Nueva receta", "cuerpo": "Tu médico te envió una receta nueva" }
```

La app arma la notificación con `titulo` y `cuerpo`, y usa `tipo` y `entidadId` para abrir la pantalla correcta al tocarla.

| `tipo` | Destino | La app debería |
| --- | --- | --- |
| `RECETA_NUEVA` | Paciente | Mostrar “Tienes una receta nueva” y sincronizar |
| `RECETA_CANCELADA` | Paciente | Sincronizar, quitar alarmas y avisar |
| `PACIENTE_VINCULADO` | Médico | Actualizar la lista de pacientes |
| `ALERTA_CUMPLIMIENTO` | Médico | Mostrar la alerta y abrir la ficha del paciente |
| `CONSULTA_NUEVA` | Médico | Abrir la consulta del paciente |

Los avisos del médico respetan sus preferencias: `avisarVinculos`, `avisarAlertas` y `avisarConsultas`. Si están apagadas, la alerta o la consulta se guarda igual, pero no se envía el push.

## Reglas configurables

| Variable | Valor | Regla |
| --- | --- | --- |
| `TOLERANCIA_MINUTOS` | 120 | Tiempo para responder antes de marcar la toma como perdida |
| `POSPONER_MINUTOS` | 15 | Minutos que se pospone un recordatorio |
| `MAX_POSPOSICIONES` | 3 | Veces que se puede posponer una toma |
| `INTERVALOS_HORAS` | `[4,6,8,12,24]` | Intervalos permitidos |
| `CODIGO_MINUTOS` | 15 | Vigencia del código de vinculación |
| `MAX_INTENTOS_CODIGO` | 5 | Códigos incorrectos permitidos en la ventana de intentos |
| `VENTANA_INTENTOS_MINUTOS` | 15 | Ventana en la que se cuentan los intentos fallidos |
| `VENTANA_PRIMERA_TOMA_HORAS` | 24 | Hasta cuándo se puede programar la primera toma |
| `TOMAS_PARA_ALERTA` | 3 | Tomas perdidas seguidas que generan alerta |
| `MAX_CONSULTAS_HORA` | 5 | Consultas que un paciente puede enviar por hora |

La revisión de tomas perdidas corre dentro de la API cada `REVISION_SEGUNDOS`. Si se despliega con varios procesos, pon `REVISION_AUTOMATICA=false` y ejecuta `python -m jobs.revisar_tomas` con cron.

## Producción

El despliegue usa una instancia EC2 con Docker: la API, PostgreSQL y Caddy para HTTPS. Los pasos están en [DEPLOY.md](DEPLOY.md).

El teléfono del médico se carga con `telefono` en `medicos.json`.

Las tablas se crean al arrancar la API. Si después se cambian columnas de una tabla existente, habrá que migrarla a mano o agregar Alembic.
