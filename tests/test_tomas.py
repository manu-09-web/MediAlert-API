import uuid
from datetime import datetime, timedelta

from tests.conftest import API, auth
from tests.test_recetas import iniciar


def evento(toma_id, tipo, cuando: datetime, evento_id=None):
    return {"id": evento_id or str(uuid.uuid4()), "tomaId": toma_id, "tipo": tipo, "ocurridoEn": cuando.isoformat()}


def enviar(client, paciente, *eventos):
    r = client.post(f"{API}/patient/dose-events", json={"eventos": list(eventos)}, headers=auth(paciente["accessToken"]))
    assert r.status_code == 200, r.text
    return r.json()["resultados"]


def preparar(client, receta, paciente, reloj_falso):
    tomas = iniciar(client, paciente, receta["id"], reloj_falso.actual).json()["tomas"]
    return tomas


def test_tomar_omitir_y_reenvio_sin_duplicar(client, receta, vinculados, reloj_falso):
    paciente = vinculados[1]
    tomas = preparar(client, receta, paciente, reloj_falso)
    reloj_falso.avanzar(minutes=3)
    tomar = evento(tomas[0]["id"], "TOMAR", reloj_falso.actual)
    [r] = enviar(client, paciente, tomar)
    assert r["resultado"] == "APLICADO" and r["toma"]["estado"] == "TOMADA"
    assert datetime.fromisoformat(r["toma"]["tomadaEn"]) == reloj_falso.actual

    [repetido] = enviar(client, paciente, tomar)
    assert repetido["resultado"] == "DUPLICADO"

    reloj_falso.avanzar(hours=8)
    [omitir] = enviar(client, paciente, evento(tomas[1]["id"], "OMITIR", reloj_falso.actual))
    assert omitir["toma"]["estado"] == "OMITIDA" and omitir["toma"]["tomadaEn"] is None

    [otra_vez] = enviar(client, paciente, evento(tomas[1]["id"], "TOMAR", reloj_falso.actual))
    assert otra_vez["resultado"] == "RECHAZADO" and otra_vez["motivo"] == "TOMA_YA_RESPONDIDA"


def test_posponer_hasta_tres_veces(client, receta, vinculados, reloj_falso):
    paciente = vinculados[1]
    toma = preparar(client, receta, paciente, reloj_falso)[0]
    for vez in range(1, 4):
        [r] = enviar(client, paciente, evento(toma["id"], "POSPONER", reloj_falso.actual))
        assert r["resultado"] == "APLICADO" and r["toma"]["posposiciones"] == vez
        assert datetime.fromisoformat(r["toma"]["pospuestaHasta"]) == reloj_falso.actual + timedelta(minutes=15)
        reloj_falso.avanzar(minutes=15)
    [cuarta] = enviar(client, paciente, evento(toma["id"], "POSPONER", reloj_falso.actual))
    assert cuarta["motivo"] == "LIMITE_POSPOSICIONES"


def test_rechaza_fuera_de_tolerancia_futuro_y_toma_ajena(client, receta, vinculados, reloj_falso):
    paciente = vinculados[1]
    tomas = preparar(client, receta, paciente, reloj_falso)
    lejos = evento(tomas[3]["id"], "TOMAR", reloj_falso.actual)
    futuro = evento(tomas[0]["id"], "TOMAR", reloj_falso.actual + timedelta(hours=1))
    ajena = evento("no-existe", "TOMAR", reloj_falso.actual)
    motivos = [r["motivo"] for r in enviar(client, paciente, lejos, futuro, ajena)]
    assert motivos == ["FUERA_DE_TOLERANCIA", "FECHA_FUTURA", "TOMA_NO_ENCONTRADA"]


def test_tomas_perdidas_alertan_una_vez_y_se_corrigen_sin_internet(
    client, receta, vinculados, reloj_falso, revisar, avisos
):
    medico, paciente = vinculados
    tomas = preparar(client, receta, paciente, reloj_falso)
    momento_primera = reloj_falso.actual

    # Pasan 3 tomas sin respuesta y la tolerancia de la tercera
    reloj_falso.avanzar(hours=16, minutes=121)
    assert revisar() == {"perdidas": 3, "alertas": 1, "finalizadas": 0}
    assert avisos.tipos()[-1] == "ALERTA_CUMPLIMIENTO"
    assert revisar() == {"perdidas": 0, "alertas": 0, "finalizadas": 0}

    alertas = client.get(f"{API}/doctor/alerts?sinLeer=true", headers=auth(medico["accessToken"])).json()
    assert len(alertas) == 1 and alertas[0]["perdidas"] == 3 and alertas[0]["medicamento"].startswith("Ibuprofeno")
    assert alertas[0]["intervaloHoras"] == 8
    pacientes = client.get(f"{API}/doctor/patients", headers=auth(medico["accessToken"])).json()
    assert pacientes[0]["perdidasSeguidas"] == 3 and pacientes[0]["alertasSinLeer"] == 1
    assert pacientes[0]["cumplimiento"] == 0

    # La primera toma se había confirmado sin internet a tiempo: llega tarde y corrige la pérdida
    [r] = enviar(client, paciente, evento(tomas[0]["id"], "TOMAR", momento_primera + timedelta(minutes=5)))
    assert r["resultado"] == "APLICADO" and r["toma"]["estado"] == "TOMADA"

    leida = client.post(f"{API}/doctor/alerts/{alertas[0]['id']}/read", headers=auth(medico["accessToken"]))
    assert leida.status_code == 200 and leida.json()["leidaEn"]
    assert client.get(f"{API}/doctor/alerts?sinLeer=true", headers=auth(medico["accessToken"])).json() == []


def test_cumplimiento_y_finalizacion(client, vinculados, reloj_falso, revisar):
    medico, paciente = vinculados
    receta = client.post(
        f"{API}/doctor/patients/{paciente['usuario']['id']}/prescriptions",
        json={"medicamento": "Azitromicina", "dosis": "500 mg", "intervaloHoras": 24, "duracionDias": 10, "metodoFirma": "CREDENCIAL_DISPOSITIVO"},
        headers=auth(medico["accessToken"]),
    ).json()
    tomas = iniciar(client, paciente, receta["id"], reloj_falso.actual).json()["tomas"]
    inicio = reloj_falso.actual
    # 8 tomadas y 1 omitida; la décima queda sin respuesta
    for i, toma in enumerate(tomas[:9]):
        reloj_falso.actual = inicio + timedelta(days=i, minutes=2)
        enviar(client, paciente, evento(toma["id"], "TOMAR" if i < 8 else "OMITIR", reloj_falso.actual))
    reloj_falso.actual = inicio + timedelta(days=9, hours=3)
    assert revisar() == {"perdidas": 1, "alertas": 0, "finalizadas": 1}

    resumen = client.get(f"{API}/patient/summary", headers=auth(paciente["accessToken"])).json()
    assert resumen == {"porcentaje": 80, "tomadas": 8, "omitidas": 1, "perdidas": 1, "resueltas": 10}
    historial = client.get(f"{API}/patient/prescriptions?estado=historial", headers=auth(paciente["accessToken"]))
    [terminada] = historial.json()
    assert terminada["estado"] == "FINALIZADA" and terminada["cumplimiento"] == 80

    ficha = client.get(f"{API}/doctor/patients/{paciente['usuario']['id']}", headers=auth(medico["accessToken"]))
    assert ficha.json()["cumplimiento"]["porcentaje"] == 80 and ficha.json()["recetas"] == []


def test_tomas_del_dia_y_sincronizacion(client, receta, vinculados, reloj_falso):
    paciente = vinculados[1]
    inicio = reloj_falso.actual
    tomas = preparar(client, receta, paciente, reloj_falso)

    dia = client.get(
        f"{API}/patient/doses",
        params={"desde": inicio.isoformat(), "hasta": (inicio + timedelta(days=1)).isoformat()},
        headers=auth(paciente["accessToken"]),
    )
    assert [t["id"] for t in dia.json()] == [t["id"] for t in tomas[:3]]
    assert dia.json()[0]["medicamento"] == "Ibuprofeno"

    reloj_falso.avanzar(minutes=1)
    completo = client.get(f"{API}/patient/sync", headers=auth(paciente["accessToken"])).json()
    assert len(completo["recetas"]) == 1 and len(completo["tomas"]) == 15

    reloj_falso.avanzar(minutes=10)
    enviar(client, paciente, evento(tomas[0]["id"], "TOMAR", reloj_falso.actual))
    cambios = client.get(
        f"{API}/patient/sync", params={"desde": completo["horaServidor"]}, headers=auth(paciente["accessToken"])
    ).json()
    assert [t["id"] for t in cambios["tomas"]] == [tomas[0]["id"]]
    assert cambios["recetas"][0]["conteo"]["tomadas"] == 1
