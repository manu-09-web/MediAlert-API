from tests.conftest import API, auth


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
