from tests.conftest import API, auth, crear_medico


def test_registro_crea_paciente_y_devuelve_sesion(client):
    r = client.post(
        f"{API}/auth/register",
        json={"nombre": "  Ana   María López ", "email": "ANA@correo.com", "password": "secreta123", "rol": "MEDICO"},
    )
    assert r.status_code == 201
    datos = r.json()
    assert datos["usuario"]["rol"] == "PACIENTE"
    assert datos["usuario"]["nombre"] == "Ana María López"
    assert datos["usuario"]["email"] == "ana@correo.com"
    assert datos["tokenType"] == "Bearer" and datos["refreshToken"] and datos["expiraEnSegundos"] == 3600


def test_registro_rechaza_correo_repetido_y_datos_invalidos(client, paciente):
    repetido = client.post(
        f"{API}/auth/register", json={"nombre": "Otra", "email": "ana@correo.com", "password": "secreta123"}
    )
    assert repetido.status_code == 409 and repetido.json()["codigo"] == "EMAIL_EN_USO"

    invalido = client.post(f"{API}/auth/register", json={"nombre": "", "email": "no-es-correo", "password": "123"})
    assert invalido.status_code == 422
    campos = {d["campo"] for d in invalido.json()["detalles"]}
    assert campos == {"nombre", "email", "password"}


def test_login_valida_credenciales_y_rol(client):
    crear_medico()
    malo = client.post(f"{API}/auth/login", json={"email": "dr.mendez@medialert.test", "password": "incorrecta"})
    assert malo.status_code == 401 and malo.json()["codigo"] == "CREDENCIALES_INVALIDAS"

    rol = client.post(
        f"{API}/auth/login",
        json={"email": "dr.mendez@medialert.test", "password": "secreta123", "rol": "PACIENTE"},
    )
    assert rol.status_code == 403 and rol.json()["codigo"] == "ROL_INCORRECTO"

    bueno = client.post(
        f"{API}/auth/login",
        json={"email": "dr.mendez@medialert.test", "password": "secreta123", "rol": "MEDICO"},
    )
    assert bueno.status_code == 200 and bueno.json()["usuario"]["rol"] == "MEDICO"


def test_refresh_rota_el_token_y_logout_lo_revoca(client, paciente):
    nuevo = client.post(f"{API}/auth/refresh", json={"refreshToken": paciente["refreshToken"]})
    assert nuevo.status_code == 200
    reusado = client.post(f"{API}/auth/refresh", json={"refreshToken": paciente["refreshToken"]})
    assert reusado.status_code == 401

    sesion = nuevo.json()
    salida = client.post(
        f"{API}/auth/logout",
        json={"refreshToken": sesion["refreshToken"], "installationId": "celular-ana"},
        headers=auth(sesion["accessToken"]),
    )
    assert salida.status_code == 204
    assert client.post(f"{API}/auth/refresh", json={"refreshToken": sesion["refreshToken"]}).status_code == 401


def test_rutas_protegidas_por_rol(client, medico, paciente):
    assert client.get(f"{API}/me").status_code == 401
    assert client.get(f"{API}/doctor/patients", headers=auth(paciente["accessToken"])).json()["codigo"] == "SIN_PERMISO"
    assert client.get(f"{API}/patient/prescriptions", headers=auth(medico["accessToken"])).status_code == 403
    assert client.get(f"{API}/me", headers=auth(medico["accessToken"])).json()["rol"] == "MEDICO"
