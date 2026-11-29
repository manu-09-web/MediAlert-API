import os

os.environ["JWT_SECRET"] = "clave-de-pruebas-con-al-menos-32-caracteres"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["REVISION_AUTOMATICA"] = "false"
os.environ["FIREBASE_CREDENCIALES"] = ""

from datetime import datetime, timedelta, timezone  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import models  # noqa: E402,F401
from core import reloj  # noqa: E402
from core.database import Base, SessionLocal, engine  # noqa: E402
from core.dependencies import aviso_service  # noqa: E402
from core.security import cifrar_password  # noqa: E402
from main import app  # noqa: E402
from models import Rol, Usuario  # noqa: E402
from services.notificaciones import AvisoService, Notificador  # noqa: E402
from services.revision_service import RevisionService  # noqa: E402

API = "/api/v1"


class RelojFalso:
    def __init__(self):
        self.actual = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    def __call__(self) -> datetime:
        return self.actual

    def avanzar(self, **tiempo) -> datetime:
        self.actual += timedelta(**tiempo)
        return self.actual


class NotificadorFalso(Notificador):
    def __init__(self):
        self.enviados = []

    def enviar(self, tokens, tipo, entidad_id):
        self.enviados.append((tuple(tokens), str(tipo), entidad_id))
        return []

    def tipos(self):
        return [tipo for _, tipo, _ in self.enviados]


@pytest.fixture
def reloj_falso(monkeypatch):
    falso = RelojFalso()
    monkeypatch.setattr(reloj, "ahora", falso)
    return falso


@pytest.fixture
def avisos():
    return NotificadorFalso()


@pytest.fixture
def client(reloj_falso, avisos):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    def aviso_falso():
        db = SessionLocal()
        try:
            yield AvisoService(db, avisos)
        finally:
            db.close()

    app.dependency_overrides[aviso_service] = aviso_falso
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


@pytest.fixture
def revisar(avisos):
    def ejecutar():
        db = SessionLocal()
        try:
            return RevisionService(db, AvisoService(db, avisos)).ejecutar()
        finally:
            db.close()

    return ejecutar


def crear_medico(nombre="Dr. Carlos Méndez", email="dr.mendez@medialert.test", password="secreta123"):
    db = SessionLocal()
    try:
        db.add(Usuario(nombre=nombre, email=email, password_hash=cifrar_password(password), rol=Rol.MEDICO))
        db.commit()
    finally:
        db.close()


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def medico(client):
    crear_medico()
    r = client.post(f"{API}/auth/login", json={"email": "dr.mendez@medialert.test", "password": "secreta123"})
    assert r.status_code == 200, r.text
    datos = r.json()
    client.put(f"{API}/me/devices/celular-medico", json={"fcmToken": "token-medico"}, headers=auth(datos["accessToken"]))
    return datos


@pytest.fixture
def paciente(client):
    r = client.post(
        f"{API}/auth/register",
        json={"nombre": "Ana María López", "email": "ana@correo.com", "password": "secreta123"},
    )
    assert r.status_code == 201, r.text
    datos = r.json()
    client.put(f"{API}/me/devices/celular-ana", json={"fcmToken": "token-ana"}, headers=auth(datos["accessToken"]))
    return datos


@pytest.fixture
def vinculados(client, medico, paciente):
    codigo = client.post(f"{API}/doctor/link-codes", headers=auth(medico["accessToken"])).json()["codigo"]
    r = client.post(f"{API}/patient/link-codes/redeem", json={"codigo": codigo}, headers=auth(paciente["accessToken"]))
    assert r.status_code == 201, r.text
    return medico, paciente


@pytest.fixture
def receta(client, vinculados):
    medico, paciente = vinculados
    r = client.post(
        f"{API}/doctor/patients/{paciente['usuario']['id']}/prescriptions",
        json={
            "medicamento": "Ibuprofeno",
            "dosis": "400 mg (1 tableta)",
            "intervaloHoras": 8,
            "duracionDias": 5,
            "metodoFirma": "HUELLA",
            "indicaciones": "Tomar después de los alimentos con agua.",
        },
        headers=auth(medico["accessToken"]),
    )
    assert r.status_code == 201, r.text
    return r.json()
