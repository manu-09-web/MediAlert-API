from datetime import datetime, timedelta

from tests.conftest import API, auth


def iniciar(client, paciente, receta_id, primera: datetime):
    return client.post(
        f"{API}/patient/prescriptions/{receta_id}/start",
        json={"primeraToma": primera.isoformat()},
        headers=auth(paciente["accessToken"]),
    )


def test_crear_receta_avisa_al_paciente(client, receta, avisos):
    assert receta["estado"] == "POR_INICIAR"
    assert receta["conteo"]["total"] == 15 and receta["conteo"]["pendientes"] == 15
    assert receta["medico"]["nombre"] == "Dr. Carlos Méndez"
    assert receta["cumplimiento"] is None
    assert avisos.tipos()[-1] == "RECETA_NUEVA"


def test_crear_receta_valida_datos_y_vinculo(client, medico, vinculados):
    paciente = vinculados[1]
    url = f"{API}/doctor/patients/{paciente['usuario']['id']}/prescriptions"
    malo = client.post(
        url,
        json={"medicamento": " ", "dosis": "1 tableta", "intervaloHoras": 5, "duracionDias": 0},
        headers=auth(medico["accessToken"]),
    )
    assert malo.status_code == 422
    assert {d["campo"] for d in malo.json()["detalles"]} == {"medicamento", "intervaloHoras", "duracionDias", "metodoFirma"}

    ajeno = client.post(
        f"{API}/doctor/patients/no-existe/prescriptions",
        json={"medicamento": "X", "dosis": "1", "intervaloHoras": 8, "duracionDias": 1, "metodoFirma": "HUELLA"},
        headers=auth(medico["accessToken"]),
    )
    assert ajeno.status_code == 404 and ajeno.json()["codigo"] == "PACIENTE_NO_ENCONTRADO"


def test_iniciar_tratamiento_genera_tomas(client, receta, vinculados, reloj_falso):
    paciente = vinculados[1]
    primera = reloj_falso.actual + timedelta(hours=2)
    r = iniciar(client, paciente, receta["id"], primera)
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["estado"] == "EN_CURSO"
    assert len(datos["tomas"]) == 15
    horas = [datetime.fromisoformat(t["programadaEn"]) for t in datos["tomas"]]
    assert horas[0] == primera and horas[1] - horas[0] == timedelta(hours=8)
    assert datetime.fromisoformat(datos["finalizaEn"]) == primera + timedelta(hours=8 * 14)

    # Repetir la petición no duplica tomas
    repetido = iniciar(client, paciente, receta["id"], primera + timedelta(hours=1))
    assert repetido.status_code == 200 and len(repetido.json()["tomas"]) == 15


def test_primera_toma_fuera_de_rango(client, receta, vinculados, reloj_falso):
    paciente = vinculados[1]
    tarde = iniciar(client, paciente, receta["id"], reloj_falso.actual + timedelta(hours=25))
    assert tarde.status_code == 422 and tarde.json()["codigo"] == "PRIMERA_TOMA_FUERA_DE_RANGO"
    sin_zona = client.post(
        f"{API}/patient/prescriptions/{receta['id']}/start",
        json={"primeraToma": "2026-11-25T08:00:00"},
        headers=auth(paciente["accessToken"]),
    )
    assert sin_zona.status_code == 422


def test_cancelar_receta(client, receta, vinculados, reloj_falso, avisos):
    medico, paciente = vinculados
    iniciar(client, paciente, receta["id"], reloj_falso.actual)
    r = client.post(f"{API}/doctor/prescriptions/{receta['id']}/cancel", headers=auth(medico["accessToken"]))
    assert r.status_code == 200
    assert r.json()["estado"] == "CANCELADA" and r.json()["conteo"]["canceladas"] == 15
    assert avisos.tipos()[-1] == "RECETA_CANCELADA"

    otra_vez = client.post(f"{API}/doctor/prescriptions/{receta['id']}/cancel", headers=auth(medico["accessToken"]))
    assert otra_vez.status_code == 409

    historial = client.get(f"{API}/patient/prescriptions?estado=historial", headers=auth(paciente["accessToken"]))
    assert [x["estado"] for x in historial.json()] == ["CANCELADA"]
    activas = client.get(f"{API}/patient/prescriptions", headers=auth(paciente["accessToken"]))
    assert activas.json() == []


def test_paciente_no_ve_recetas_ajenas(client, receta):
    otro = client.post(
        f"{API}/auth/register", json={"nombre": "Otro", "email": "otro@correo.com", "password": "secreta123"}
    ).json()
    r = client.get(f"{API}/patient/prescriptions/{receta['id']}", headers=auth(otro["accessToken"]))
    assert r.status_code == 404
