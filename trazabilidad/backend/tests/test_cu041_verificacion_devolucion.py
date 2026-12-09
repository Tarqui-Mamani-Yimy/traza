"""CU-041 - Anti-fraud return verification (sale lookup, identifier comparison, approval gate)."""
from sqlalchemy import select

from app.packages.p4_trazabilidad.models.cu021_eventos_transporte.transport_event import Alerta
from app.packages.p5_comercial.models.cu041_verificacion_devolucion.return_verification import (
    VerificacionDevolucion,
)
from tests.test_sprint4_comercial_cu025_a_cu031 import _contexto, _venta_payload

BASE = "/api/v1/return-verification"


def _venta(client, db_session, tenant, headers, *, numerofactura=None, imei=True, n=2):
    var, cliente, unidades = _contexto(db_session, tenant, cantidad_unidades=n)
    if imei:
        for i, u in enumerate(unidades):
            u.imei1 = f"35{u.idunidad:013d}"
            u.imei2 = f"36{u.idunidad:013d}"
        db_session.commit()
    payload = _venta_payload(var, cliente, unidades)
    if numerofactura:
        payload["numerofactura"] = numerofactura
    resp = client.post("/api/v1/sales", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json(), unidades, cliente


def _verificar(client, headers, venta, unidad, serie=None, imei=None, iddev=None):
    body = {
        "idventa": venta["idventa"], "idunidad": unidad.idunidad,
        "numeroserie": serie if serie is not None else unidad.numeroserie,
    }
    if imei is not None:
        body["imei"] = imei
    if iddev:
        body["iddevolucion"] = iddev
    return client.post(f"{BASE}", json=body, headers=headers)


def _devolucion(client, headers, venta, unidad):
    resp = client.post("/api/v1/returns", json={
        "idventa": venta["idventa"], "motivo": "defecto_fabrica",
        "idunidades": [unidad.idunidad],
    }, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["iddevolucion"]


def test_venta_expone_codigo_y_numerofactura_y_rechaza_duplicado(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    venta, unidades, cliente = _venta(client, db_session, t1, auth_headers, numerofactura="F-0001")
    assert venta["numerofactura"] == "F-0001"
    assert venta["codigo"] == f"V-{venta['idventa']:06d}"

    var, cliente2, unidades2 = _contexto(db_session, t1)
    payload = _venta_payload(var, cliente2, unidades2)
    payload["numerofactura"] = "F-0001"
    dup = client.post("/api/v1/sales", json=payload, headers=auth_headers)
    assert dup.status_code == 409, dup.text


def test_buscar_por_codigo_y_por_numero(client, db_session, setup_test_data, auth_headers):
    venta, unidades, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers)
    for q in (venta["codigo"], venta["codigo"].lower(), str(venta["idventa"])):
        resp = client.get(f"{BASE}/sales", params={"q": q}, headers=auth_headers)
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["idventa"] == venta["idventa"]
        assert data["codigo"] == venta["codigo"]
        assert len(data["unidades"]) == 2
        u = next(x for x in data["unidades"] if x["idunidad"] == unidades[0].idunidad)
        assert u["numeroserie"] == unidades[0].numeroserie
        assert u["imei1"] == unidades[0].imei1


def test_buscar_por_numerofactura(client, db_session, setup_test_data, auth_headers):
    venta, _, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers, numerofactura="FAC-77")
    resp = client.get(f"{BASE}/sales", params={"q": "  fac-77 "}, headers=auth_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["idventa"] == venta["idventa"]
    assert resp.json()["numerofactura"] == "FAC-77"


def test_buscar_no_encontrada_y_otro_tenant(client, db_session, setup_test_data, auth_headers):
    assert client.get(f"{BASE}/sales", params={"q": "V-999999"}, headers=auth_headers).status_code == 404
    from decimal import Decimal
    from app.packages.p5_comercial.models.cu025_ventas.venta import Venta
    t2 = setup_test_data["tenant2"]
    _, cliente, _ = _contexto(db_session, t2)
    ajena = Venta(idtenant=t2.idtenant, idcliente=cliente.idactor, total=Decimal("10.00"),
                  estado="pendiente", numerofactura="AJENA-1")
    db_session.add(ajena)
    db_session.commit()
    assert client.get(f"{BASE}/sales", params={"q": str(ajena.idventa)}, headers=auth_headers).status_code == 404
    assert client.get(f"{BASE}/sales", params={"q": "AJENA-1"}, headers=auth_headers).status_code == 404


def test_verificacion_coincide(client, db_session, setup_test_data, auth_headers):
    venta, unidades, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers)
    u = unidades[0]
    resp = _verificar(client, auth_headers, venta, u, serie=f" {u.numeroserie.lower()} ", imei=u.imei2)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["coincide"] is True and data["puede_continuar"] is True
    assert data["idalerta"] is None
    db_session.expire_all()
    rec = db_session.get(VerificacionDevolucion, data["idverificacion"])
    assert rec.coincide is True and rec.idventa == venta["idventa"] and rec.idunidad == u.idunidad
    alertas = db_session.execute(
        select(Alerta).where(Alerta.idunidad == u.idunidad, Alerta.tipoalerta == "fraude_devolucion")
    ).scalars().all()
    assert alertas == []


def test_verificacion_serie_distinta_genera_alerta(client, db_session, setup_test_data, auth_headers):
    venta, unidades, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers)
    u = unidades[0]
    resp = _verificar(client, auth_headers, venta, u, serie="OTRA-SERIE", imei=u.imei1)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["coincide"] is False and data["puede_continuar"] is False
    assert data["idalerta"] is not None
    assert "serie" in data["detalle"].lower()
    assert u.numeroserie not in data["detalle"]
    db_session.expire_all()
    alerta = db_session.get(Alerta, data["idalerta"])
    assert alerta.tipoalerta == "fraude_devolucion"
    assert alerta.gravedad == "alta" and alerta.estado == "pendiente"
    assert alerta.idunidad == u.idunidad and alerta.idtenant == setup_test_data["tenant1"].idtenant
    rec = db_session.get(VerificacionDevolucion, data["idverificacion"])
    assert rec.coincide is False and rec.idalerta == alerta.idalerta


def test_verificacion_imei_distinto_o_faltante(client, db_session, setup_test_data, auth_headers):
    venta, unidades, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers)
    u = unidades[0]
    mal = _verificar(client, auth_headers, venta, u, imei="000000000000000").json()
    assert mal["coincide"] is False and "imei" in mal["detalle"].lower()
    falta = _verificar(client, auth_headers, venta, u).json()
    assert falta["coincide"] is False and falta["idalerta"] is not None


def test_verificacion_unidad_sin_imei_ignora_imei(client, db_session, setup_test_data, auth_headers):
    venta, unidades, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers, imei=False)
    resp = _verificar(client, auth_headers, venta, unidades[0], imei="123")
    assert resp.json()["coincide"] is True


def test_verificacion_unidad_ajena_a_la_venta(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    venta, unidades, _ = _venta(client, db_session, t1, auth_headers, n=1)
    _, _, otras = _contexto(db_session, t1, cantidad_unidades=1)
    resp = _verificar(client, auth_headers, venta, otras[0])
    assert resp.status_code in (404, 422)
    t2 = setup_test_data["tenant2"]
    _, _, ajenas = _contexto(db_session, t2, cantidad_unidades=1)
    assert _verificar(client, auth_headers, venta, ajenas[0]).status_code in (404, 422)


def test_aprobacion_bloqueada_sin_verificacion_y_tras_fallida(client, db_session, setup_test_data, auth_headers):
    venta, unidades, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers)
    u = unidades[0]
    iddev = _devolucion(client, auth_headers, venta, u)

    sin = client.patch(f"/api/v1/returns/{iddev}/estado", json={"estado": "aprobada"}, headers=auth_headers)
    assert sin.status_code == 409, sin.text
    assert "Aprobación bloqueada" in sin.json()["detail"]
    db_session.expire_all()
    db_session.refresh(u)
    assert str(u.estado) == "vendido"

    assert _verificar(client, auth_headers, venta, u, serie="X", imei=u.imei1).json()["coincide"] is False
    tras = client.patch(f"/api/v1/returns/{iddev}/estado", json={"estado": "procesada"}, headers=auth_headers)
    assert tras.status_code == 409, tras.text

    assert _verificar(client, auth_headers, venta, u, imei=u.imei1, iddev=iddev).json()["coincide"] is True
    ok = client.patch(f"/api/v1/returns/{iddev}/estado", json={"estado": "aprobada"}, headers=auth_headers)
    assert ok.status_code == 200, ok.text
    db_session.expire_all()
    db_session.refresh(u)
    assert str(u.estado) == "devuelto"


def test_ultima_verificacion_manda(client, db_session, setup_test_data, auth_headers):
    venta, unidades, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers)
    u = unidades[0]
    iddev = _devolucion(client, auth_headers, venta, u)
    assert _verificar(client, auth_headers, venta, u, imei=u.imei1).json()["coincide"] is True
    assert _verificar(client, auth_headers, venta, u, serie="MAL", imei=u.imei1).json()["coincide"] is False
    r = client.patch(f"/api/v1/returns/{iddev}/estado", json={"estado": "aprobada"}, headers=auth_headers)
    assert r.status_code == 409


def test_rechazada_no_requiere_verificacion(client, db_session, setup_test_data, auth_headers):
    venta, unidades, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers)
    iddev = _devolucion(client, auth_headers, venta, unidades[0])
    r = client.patch(f"/api/v1/returns/{iddev}/estado", json={"estado": "rechazada"}, headers=auth_headers)
    assert r.status_code == 200, r.text


def test_historial_de_verificaciones(client, db_session, setup_test_data, auth_headers):
    venta, unidades, _ = _venta(client, db_session, setup_test_data["tenant1"], auth_headers)
    u = unidades[0]
    _verificar(client, auth_headers, venta, u, serie="MAL")
    _verificar(client, auth_headers, venta, u, imei=u.imei1)
    resp = client.get(f"{BASE}/sales/{venta['idventa']}/verifications", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    items = resp.json()
    assert [i["coincide"] for i in items] == [True, False]  # newest first
    assert items[0]["numeroserie"] == u.numeroserie


def test_verificacion_requiere_rol(client, db_session, setup_test_data):
    login = client.post("/api/v1/auth/login", json={
        "tenant_slug": "empresa-test-2", "email": "user2@test.com", "password": "OtroPassword@456",
    })
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get(f"{BASE}/sales", params={"q": "1"}, headers=headers).status_code == 403
    assert client.post(BASE, json={"idventa": 1, "idunidad": 1, "numeroserie": "x"},
                       headers=headers).status_code == 403
