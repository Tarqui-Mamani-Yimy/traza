"""CU-040 - Deteccion de clonacion de dispositivos (HU-1 antifraude)."""
import sys
import time
import uuid as uuid_lib
from pathlib import Path

import pytest
from sqlalchemy import func, select

sys.path.insert(0, str(Path(__file__).parent))

from test_tenants import _crear_usuario_con_rol  # noqa: E402

from app.models.cu006_productos_variantes.product import Producto
from app.models.cu006_productos_variantes.variant import VarianteProducto
from app.models.cu009_categorias.category import Categoria
from app.models.cu014_ubicaciones.location import Ubicacion
from app.models.cu015_unidades_producto.unit import UnidadProducto
from app.models.cu021_eventos_transporte.transport_event import (
    Alerta, EventoTrazabilidad, EventoUnidad,
)
from app.packages.p4_trazabilidad.models.cu040_deteccion_clonacion.clone_review import RevisionClonacion
from app.packages.p6_blockchain.models.cu033_blockchain.registro_blockchain import RegistroBlockchain


def _variante(db_session):
    suffix = int(time.time() * 1000) + uuid_lib.uuid4().int % 100000
    cat = Categoria(nombrecategoria=f"Cat CLN-{suffix}")
    db_session.add(cat)
    db_session.flush()
    prod = Producto(idcategoria=cat.idcategoria, nombre=f"iPhone CLN-{suffix}",
                    modelo="iPhone 15", paisorigen="EEUU")
    db_session.add(prod)
    db_session.flush()
    var = VarianteProducto(idproducto=prod.idproducto, sku=f"SKU-CLN-{suffix}",
                           color="Negro", capacidad="128GB")
    db_session.add(var)
    db_session.commit()
    return var


def _unidad(db_session, tenant, var, serie, **kw):
    u = UnidadProducto(idtenant=tenant.idtenant, idvariante=var.idvariante, numeroserie=serie,
                       uuidpublico=str(uuid_lib.uuid4()), estado=kw.pop("estado", "disponible"), **kw)
    db_session.add(u)
    db_session.commit()
    return u


def _crear_api(client, headers, var, serie, **extra):
    body = {"idvariante": var.idvariante, "numeroserie": serie, **extra}
    return client.post("/api/v1/units", json=body, headers=headers)


def _s():
    return uuid_lib.uuid4().hex[:10].upper()


def _alerta_de(db_session, idunidad):
    db_session.expire_all()
    return db_session.execute(
        select(Alerta).where(Alerta.idunidad == idunidad, Alerta.tipoalerta == "clonacion_dispositivo")
    ).scalars().all()


def _revisiones(db_session, idunidad):
    db_session.expire_all()
    return db_session.execute(
        select(RevisionClonacion).where(RevisionClonacion.idunidad == idunidad)
    ).scalars().all()


def test_crear_unidad_con_imei_duplicado_genera_alerta_y_revision(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    var = _variante(db_session)
    imei = "35" + uuid_lib.uuid4().int.__str__()[:13]
    _unidad(db_session, t1, var, f"ORIG-{_s()}", imei1=imei)

    resp = _crear_api(client, auth_headers, var, f"NEW-{_s()}", imei2=imei)
    assert resp.status_code == 201, resp.text
    unit_id = resp.json()["idunidad"]
    assert resp.json()["estado"] == "en_revision"

    alertas = _alerta_de(db_session, unit_id)
    assert len(alertas) == 1
    assert alertas[0].estado == "pendiente"
    assert alertas[0].gravedad == "alta"
    revs = _revisiones(db_session, unit_id)
    assert len(revs) == 1
    r = revs[0]
    assert (r.estado, r.tipoidentificador, r.valoridentificador) == ("pendiente", "imei", imei)
    assert r.coincidenciasmismaempresa == 1 and r.coincidenciasotrasempresas == 0
    assert r.estadoanteriorunidad == "disponible"
    assert r.idalerta == alertas[0].idalerta


def test_unidad_en_otro_tenant_se_cuenta_sin_exponer_datos(client, db_session, setup_test_data, auth_headers):
    t1, t2 = setup_test_data["tenant1"], setup_test_data["tenant2"]
    var = _variante(db_session)
    serie = f"XT-{_s()}"
    _unidad(db_session, t2, var, serie)

    resp = _crear_api(client, auth_headers, var, serie)
    assert resp.status_code == 201, resp.text
    unit_id = resp.json()["idunidad"]
    assert resp.json()["estado"] == "en_revision"
    rev = _revisiones(db_session, unit_id)[0]
    assert rev.coincidenciasotrasempresas == 1 and rev.coincidenciasmismaempresa == 0
    alerta = _alerta_de(db_session, unit_id)[0]
    assert "Empresa Test 2" not in alerta.descripcion
    assert str(t2.idtenant) not in alerta.descripcion.replace(serie, "")

    det = client.get(f"/api/v1/clone-detection/reviews/{rev.idrevision}", headers=auth_headers)
    assert det.status_code == 200, det.text
    body = det.json()
    assert body["coincidencias_otras_empresas"] == 1
    assert body["coincidencias_misma_empresa"] == []
    assert "Empresa Test 2" not in det.text


def test_identificadores_unicos_no_generan_revision(client, db_session, setup_test_data, auth_headers):
    var = _variante(db_session)
    resp = _crear_api(client, auth_headers, var, f"UNQ-{_s()}", imei1="35" + _s(), eid="89" + _s())
    assert resp.status_code == 201, resp.text
    assert resp.json()["estado"] == "disponible"
    assert _revisiones(db_session, resp.json()["idunidad"]) == []
    assert _alerta_de(db_session, resp.json()["idunidad"]) == []


def test_serie_duplicada_mismo_tenant_sigue_siendo_400(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    var = _variante(db_session)
    serie = f"DUP-{_s()}"
    _unidad(db_session, t1, var, serie)
    resp = _crear_api(client, auth_headers, var, serie)
    assert resp.status_code == 400
    assert "ya está registrado" in resp.json()["detail"]


def test_actualizar_identificador_duplicado_genera_revision(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    var = _variante(db_session)
    eid = "89" + _s()
    _unidad(db_session, t1, var, f"A-{_s()}", eid=eid)
    u2 = _unidad(db_session, t1, var, f"B-{_s()}")

    ok = client.put(f"/api/v1/units/{u2.idunidad}", json={"estado": "disponible"}, headers=auth_headers)
    assert ok.status_code == 200
    assert _revisiones(db_session, u2.idunidad) == []

    resp = client.put(f"/api/v1/units/{u2.idunidad}", json={"eid": eid}, headers=auth_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["estado"] == "en_revision"
    revs = _revisiones(db_session, u2.idunidad)
    assert len(revs) == 1 and revs[0].tipoidentificador == "eid"


def test_scan_encuentra_duplicados_preexistentes(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    var = _variante(db_session)
    imei = "35" + _s()
    a = _unidad(db_session, t1, var, f"S1-{_s()}", imei1=imei)
    b = _unidad(db_session, t1, var, f"S2-{_s()}", imei1=imei)

    resp = client.post("/api/v1/clone-detection/scan", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["revisiones_creadas"] == 2
    assert resp.json()["unidades_analizadas"] >= 2
    db_session.expire_all()
    assert db_session.get(UnidadProducto, a.idunidad).estado == "en_revision"
    assert db_session.get(UnidadProducto, b.idunidad).estado == "en_revision"

    # Second scan does not duplicate pending reviews.
    again = client.post("/api/v1/clone-detection/scan", headers=auth_headers)
    assert again.json()["revisiones_creadas"] == 0
    assert len(_revisiones(db_session, a.idunidad)) == 1

    lst = client.get("/api/v1/clone-detection/reviews?estado=pendiente", headers=auth_headers)
    assert lst.status_code == 200
    assert {x["idunidad"] for x in lst.json()} >= {a.idunidad, b.idunidad}


def test_check_unidad_individual_y_404_de_otro_tenant(client, db_session, setup_test_data, auth_headers):
    t1, t2 = setup_test_data["tenant1"], setup_test_data["tenant2"]
    var = _variante(db_session)
    serie = f"CHK-{_s()}"
    u1 = _unidad(db_session, t1, var, serie)
    _unidad(db_session, t2, var, serie)
    resp = client.post(f"/api/v1/clone-detection/units/{u1.idunidad}/check", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["revisiones_creadas"] == 1

    otra = _unidad(db_session, t2, var, f"OTRA-{_s()}")
    nf = client.post(f"/api/v1/clone-detection/units/{otra.idunidad}/check", headers=auth_headers)
    assert nf.status_code == 404


def test_detalle_incluye_registros_blockchain(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    u1 = setup_test_data["user1"]
    var = _variante(db_session)
    serie = f"BC-{_s()}"
    orig = _unidad(db_session, t1, var, serie + "-O", imei1=serie)
    ubic = Ubicacion(idtenant=t1.idtenant, nombre="Alm", tipo="almacen")
    db_session.add(ubic)
    db_session.flush()
    ev = EventoTrazabilidad(idtenant=t1.idtenant, tipoevento="recepcion_almacen",
                            idubicacion=ubic.idubicacion, idusuarioresponsable=u1.idusuario)
    db_session.add(ev)
    db_session.flush()
    db_session.add(EventoUnidad(idevento=ev.idevento, idunidad=orig.idunidad))
    db_session.add(RegistroBlockchain(idevento=ev.idevento, payloadhash="ab" * 32, txhash="0xTX1",
                                      network="sepolia", estado="confirmado"))
    db_session.commit()

    resp = _crear_api(client, auth_headers, var, serie + "-N", imei2=serie)
    assert resp.status_code == 201, resp.text
    rev = _revisiones(db_session, resp.json()["idunidad"])[0]
    assert rev.registrosblockchain == 1
    assert _alerta_de(db_session, resp.json()["idunidad"])[0].gravedad == "critica"

    det = client.get(f"/api/v1/clone-detection/reviews/{rev.idrevision}", headers=auth_headers).json()
    assert det["alerta"]["gravedad"] == "critica"
    assert det["unidad"]["numeroserie"] == serie + "-N"
    assert [c["idunidad"] for c in det["coincidencias_misma_empresa"]] == [orig.idunidad]
    assert [r["txhash"] for r in det["registros_blockchain"]] == ["0xTX1"]


def _nueva_revision(client, db_session, tenant, headers):
    var = _variante(db_session)
    imei = "35" + _s()
    _unidad(db_session, tenant, var, f"R1-{_s()}", imei1=imei)
    resp = _crear_api(client, headers, var, f"R2-{_s()}", imei1=imei)
    assert resp.status_code == 201, resp.text
    return resp.json()["idunidad"], _revisiones(db_session, resp.json()["idunidad"])[0].idrevision


def test_resolver_descartado_restaura_estado_y_resuelve_alerta(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    idu, idrev = _nueva_revision(client, db_session, t1, auth_headers)
    url = f"/api/v1/clone-detection/reviews/{idrev}"

    bad = client.patch(url, json={"resultado": "descartado", "observacion": "x"}, headers=auth_headers)
    assert bad.status_code == 422

    resp = client.patch(url, json={"resultado": "descartado", "observacion": "Verificado en caja"},
                        headers=auth_headers)
    assert resp.status_code == 200, resp.text
    db_session.expire_all()
    assert db_session.get(UnidadProducto, idu).estado == "disponible"
    rev = db_session.get(RevisionClonacion, idrev)
    assert rev.estado == "descartado" and rev.fecharesolucion is not None and rev.observacion
    alerta = db_session.get(Alerta, rev.idalerta)
    assert alerta.estado == "resuelta" and alerta.fecharesolucion is not None

    again = client.patch(url, json={"resultado": "clon_confirmado", "observacion": "otra vez"},
                         headers=auth_headers)
    assert again.status_code == 409


def test_resolver_clon_confirmado_retira_unidad(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    idu, idrev = _nueva_revision(client, db_session, t1, auth_headers)
    resp = client.patch(f"/api/v1/clone-detection/reviews/{idrev}",
                        json={"resultado": "clon_confirmado", "observacion": "Es un clon"},
                        headers=auth_headers)
    assert resp.status_code == 200, resp.text
    db_session.expire_all()
    assert db_session.get(UnidadProducto, idu).estado == "retirado"
    assert db_session.get(RevisionClonacion, idrev).estado == "clon_confirmado"


@pytest.mark.parametrize("resultado,estado_final", [("descartado", "disponible"), ("clon_confirmado", "retirado")])
def test_revision_resuelta_no_se_reabre_en_nuevos_chequeos(client, db_session, setup_test_data, auth_headers,
                                                         resultado, estado_final):
    # Regression (review R3-001): a resolved review is final for that identifier value.
    t1 = setup_test_data["tenant1"]
    idu, idrev = _nueva_revision(client, db_session, t1, auth_headers)
    resp = client.patch(f"/api/v1/clone-detection/reviews/{idrev}",
                        json={"resultado": resultado, "observacion": "Revisado por admin"},
                        headers=auth_headers)
    assert resp.status_code == 200, resp.text

    check = client.post(f"/api/v1/clone-detection/units/{idu}/check", headers=auth_headers)
    assert check.status_code == 200, check.text
    scan = client.post("/api/v1/clone-detection/scan", headers=auth_headers)
    assert scan.status_code == 200, scan.text

    db_session.expire_all()
    assert db_session.get(UnidadProducto, idu).estado == estado_final
    revs = _revisiones(db_session, idu)
    assert [r.idrevision for r in revs] == [idrev]
    assert db_session.execute(
        select(func.count()).select_from(Alerta).where(
            Alerta.idunidad == idu, Alerta.tipoalerta == "clonacion_dispositivo")
    ).scalar_one() == 1


def test_otro_tenant_recibe_404_en_detalle_y_resolucion(client, db_session, setup_test_data, auth_headers):
    t1, t2 = setup_test_data["tenant1"], setup_test_data["tenant2"]
    _, idrev = _nueva_revision(client, db_session, t1, auth_headers)
    h2 = _crear_usuario_con_rol(client, db_session, "adm_cln_t2@test.com", "AdministradorEmpresa", t2)
    assert client.get(f"/api/v1/clone-detection/reviews/{idrev}", headers=h2).status_code == 404
    assert client.patch(f"/api/v1/clone-detection/reviews/{idrev}",
                        json={"resultado": "descartado", "observacion": "abc"},
                        headers=h2).status_code == 404
    assert all(x["idrevision"] != idrev
               for x in client.get("/api/v1/clone-detection/reviews", headers=h2).json())


def test_rol_sin_permiso_recibe_403(client, db_session, setup_test_data, auth_headers):
    t1 = setup_test_data["tenant1"]
    _, idrev = _nueva_revision(client, db_session, t1, auth_headers)
    h = _crear_usuario_con_rol(client, db_session, "ventas_cln@test.com", "GestorVentasPostventa", t1)
    assert client.get("/api/v1/clone-detection/reviews", headers=h).status_code == 403
    assert client.post("/api/v1/clone-detection/scan", headers=h).status_code == 403
    assert client.patch(f"/api/v1/clone-detection/reviews/{idrev}",
                        json={"resultado": "descartado", "observacion": "abc"},
                        headers=h).status_code == 403
    # Read-only role can list but cannot resolve.
    ha = _crear_usuario_con_rol(client, db_session, "aud_cln@test.com", "Auditor", t1)
    assert client.get("/api/v1/clone-detection/reviews", headers=ha).status_code == 200
    assert client.patch(f"/api/v1/clone-detection/reviews/{idrev}",
                        json={"resultado": "descartado", "observacion": "abc"},
                        headers=ha).status_code == 403
