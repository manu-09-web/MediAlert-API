from tests.conftest import API, auth


def test_vincular_paciente_con_codigo(client, medico, paciente, avisos):
    codigo = client.post(f"{API}/doctor/link-codes", headers=auth(medico["accessToken"]))
    assert codigo.status_code == 201
    datos = codigo.json()
    assert datos["codigo"].startswith("MED-") and len(datos["codigo"]) == 8
    assert datos["vigenciaSegundos"] == 900

    # El paciente puede escribir solo los números
    numeros = datos["codigo"].removeprefix("MED-")
    r = client.post(f"{API}/patient/link-codes/redeem", json={"codigo": numeros}, headers=auth(paciente["accessToken"]))
    assert r.status_code == 201 and r.json()["nombre"] == "Dr. Carlos Méndez"
    assert avisos.tipos() == ["PACIENTE_VINCULADO"]

    medicos = client.get(f"{API}/patient/doctors", headers=auth(paciente["accessToken"])).json()
    assert [m["email"] for m in medicos] == ["dr.mendez@medialert.test"]
    pacientes = client.get(f"{API}/doctor/patients", headers=auth(medico["accessToken"])).json()
    assert [p["nombre"] for p in pacientes] == ["Ana María López"]


def test_codigo_usado_vencido_o_reemplazado(client, medico, paciente, reloj_falso):
    primero = client.post(f"{API}/doctor/link-codes", headers=auth(medico["accessToken"])).json()["codigo"]
    segundo = client.post(f"{API}/doctor/link-codes", headers=auth(medico["accessToken"])).json()["codigo"]
    anterior = client.post(
        f"{API}/patient/link-codes/redeem", json={"codigo": primero}, headers=auth(paciente["accessToken"])
    )
    if primero != segundo:
        assert anterior.json()["codigo"] == "CODIGO_INVALIDO"

    reloj_falso.avanzar(minutes=16)
    vencido = client.post(
        f"{API}/patient/link-codes/redeem", json={"codigo": segundo}, headers=auth(paciente["accessToken"])
    )
    assert vencido.status_code == 400 and vencido.json()["codigo"] == "CODIGO_INVALIDO"


def test_no_se_vincula_dos_veces(client, vinculados):
    medico, paciente = vinculados
    codigo = client.post(f"{API}/doctor/link-codes", headers=auth(medico["accessToken"])).json()["codigo"]
    r = client.post(f"{API}/patient/link-codes/redeem", json={"codigo": codigo}, headers=auth(paciente["accessToken"]))
    assert r.status_code == 409 and r.json()["codigo"] == "YA_VINCULADO"
