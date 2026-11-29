"""Datos que piden las vistas finales de Figma: Contactar médico, preferencias, firma y recordatorio."""

from datetime import timedelta

from tests.conftest import API, auth


def test_contactar_medico_envia_consulta_y_avisa(client, receta, vinculados, avisos):
    medico, paciente = vinculados
    [doctor] = client.get(f"{API}/patient/doctors", headers=auth(paciente["accessToken"])).json()
    assert "telefono" in doctor

    datos = {"motivo": "Duda sobre horario de toma nocturna", "mensaje": "¿Puedo tomarla antes de cenar?", "recetaId": receta["id"]}
    r = client.post(f"{API}/patient/doctors/{doctor['id']}/consultations", json=datos, headers=auth(paciente["accessToken"]))
    assert r.status_code == 201, r.text
    consulta = r.json()
    assert consulta["medicamento"] == "Ibuprofeno 400 mg (1 tableta)"
    assert consulta["paciente"]["email"] == "ana@correo.com"
    assert "CONSULTA_NUEVA" in avisos.tipos()

    [pendiente] = client.get(f"{API}/doctor/consultations?sinLeer=true", headers=auth(medico["accessToken"])).json()
    assert pendiente["id"] == consulta["id"]
    [resumen] = client.get(f"{API}/doctor/patients", headers=auth(medico["accessToken"])).json()
    assert resumen["consultasSinLeer"] == 1

    leida = client.post(f"{API}/doctor/consultations/{consulta['id']}/read", headers=auth(medico["accessToken"]))
    assert leida.status_code == 200 and leida.json()["leidaEn"]
    assert client.get(f"{API}/doctor/consultations?sinLeer=true", headers=auth(medico["accessToken"])).json() == []


def test_consulta_solo_a_medicos_vinculados_y_con_limite(client, vinculados):
    medico, paciente = vinculados
    medico_id = medico["usuario"]["id"]
    url = f"{API}/patient/doctors/{medico_id}/consultations"
    datos = {"motivo": "Duda", "mensaje": "Mensaje de prueba para el médico"}

    ajeno = client.post(f"{API}/patient/doctors/otro/consultations", json=datos, headers=auth(paciente["accessToken"]))
    assert ajeno.status_code == 404 and ajeno.json()["codigo"] == "MEDICO_NO_ENCONTRADO"
    corto = client.post(url, json={"motivo": "a", "mensaje": "hola"}, headers=auth(paciente["accessToken"]))
    assert {d["campo"] for d in corto.json()["detalles"]} == {"motivo", "mensaje"}

    for _ in range(5):
        assert client.post(url, json=datos, headers=auth(paciente["accessToken"])).status_code == 201
    bloqueado = client.post(url, json=datos, headers=auth(paciente["accessToken"]))
    assert bloqueado.status_code == 429 and bloqueado.json()["codigo"] == "DEMASIADAS_CONSULTAS"


def test_preferencias_controlan_avisos_del_medico(client, medico, paciente, avisos):
    perfil = client.get(f"{API}/users/me", headers=auth(medico["accessToken"])).json()
    assert perfil["preferencias"] == {
        "avisarAlertas": True, "avisarVinculos": True, "avisarConsultas": True, "vibracion": True, "linterna": False,
    }
    r = client.patch(f"{API}/users/me/preferences", json={"avisarVinculos": False}, headers=auth(medico["accessToken"]))
    assert r.status_code == 200 and r.json()["preferencias"]["avisarVinculos"] is False
    assert r.json()["preferencias"]["avisarAlertas"] is True

    codigo = client.post(f"{API}/doctor/link-codes", headers=auth(medico["accessToken"])).json()["codigo"]
    client.post(f"{API}/patient/link-codes/redeem", json={"codigo": codigo}, headers=auth(paciente["accessToken"]))
    assert "PACIENTE_VINCULADO" not in avisos.tipos()
    # El vínculo se crea aunque no llegue el aviso
    assert len(client.get(f"{API}/doctor/patients", headers=auth(medico["accessToken"])).json()) == 1


def test_receta_guarda_firma_y_toma_trae_limite(client, receta, vinculados, reloj_falso):
    assert receta["metodoFirma"] == "HUELLA" and receta["firmadaEn"]
    paciente = vinculados[1]
    primera = (reloj_falso() + timedelta(hours=1)).isoformat()
    detalle = client.post(
        f"{API}/patient/prescriptions/{receta['id']}/start", json={"primeraToma": primera}, headers=auth(paciente["accessToken"])
    ).json()
    toma = detalle["tomas"][0]
    assert toma["maxPosposiciones"] == 3
    assert toma["limiteRespuesta"].startswith((reloj_falso() + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M"))

