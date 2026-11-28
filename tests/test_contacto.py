from tests.conftest import API, auth


def test_contacto_sin_sesion_y_con_sesion(client, paciente):
    info = client.get(f"{API}/contact")
    assert info.status_code == 200 and set(info.json()) == {"email", "telefono", "whatsapp"}

    datos = {"nombre": "Ana", "email": "ana@correo.com", "telefono": "961 123 4567", "asunto": "Duda", "mensaje": "¿Cómo vinculo a mi médico?"}
    anonimo = client.post(f"{API}/contact", json=datos)
    assert anonimo.status_code == 201 and anonimo.json()["id"] and anonimo.json()["recibidoEn"]

    con_sesion = client.post(f"{API}/contact", json=datos, headers=auth(paciente["accessToken"]))
    assert con_sesion.status_code == 201


def test_contacto_valida_campos(client):
    r = client.post(f"{API}/contact", json={"nombre": "", "email": "x", "telefono": "12", "asunto": "a", "mensaje": "corto"})
    assert r.status_code == 422
    assert {d["campo"] for d in r.json()["detalles"]} == {"nombre", "email", "telefono", "asunto", "mensaje"}


def test_users_me(client, paciente):
    r = client.get(f"{API}/users/me", headers=auth(paciente["accessToken"]))
    assert r.status_code == 200 and r.json()["rol"] == "PACIENTE"
    assert client.get(f"{API}/users/me").status_code == 401


def test_mis_medicos_con_tratamientos_activos(client, receta, vinculados):
    paciente = vinculados[1]
    [medico] = client.get(f"{API}/patient/doctors", headers=auth(paciente["accessToken"])).json()
    assert medico["nombre"] == "Dr. Carlos Méndez"
    assert [(t["medicamento"], t["estado"]) for t in medico["tratamientosActivos"]] == [("Ibuprofeno", "POR_INICIAR")]


def test_limite_de_intentos_al_canjear(client, medico, paciente, reloj_falso):
    for _ in range(5):
        r = client.post(f"{API}/patient/link-codes/redeem", json={"codigo": "MED-0000"}, headers=auth(paciente["accessToken"]))
        assert r.json()["codigo"] in ("CODIGO_INVALIDO", "YA_VINCULADO")
    bloqueado = client.post(
        f"{API}/patient/link-codes/redeem", json={"codigo": "MED-0000"}, headers=auth(paciente["accessToken"])
    )
    assert bloqueado.status_code == 429 and bloqueado.json()["codigo"] == "DEMASIADOS_INTENTOS"

    reloj_falso.avanzar(minutes=16)
    codigo = client.post(f"{API}/doctor/link-codes", headers=auth(medico["accessToken"])).json()["codigo"]
    r = client.post(f"{API}/patient/link-codes/redeem", json={"codigo": codigo}, headers=auth(paciente["accessToken"]))
    assert r.status_code == 201
