"""Flujo editorial (RF-17), subidas y biblioteca con PostgreSQL real (S5)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, pool, text
from sqlalchemy.exc import DBAPIError

from crianzapp import create_app
from crianzapp.config import cargar_configuracion
from crianzapp.domain.authorization.modelo import Rol
from crianzapp.infrastructure.db import base_de_datos
from crianzapp.infrastructure.db.estudio import OperadorGrants

from .test_autorizacion import consentimiento
from .test_identidad import csrf, login, registrar

API = "/api/v1/editorial"
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"


def png(ancho=1, alto=1):
    import struct
    import zlib

    def trozo(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    ihdr = struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", ihdr) + trozo(b"IDAT", zlib.compress(b"\x00" * 4)) + trozo(b"IEND", b"")
    )


SCRIPT = "<script>alert('x')</script>"


class VisionFalsa:
    modelo = "vision-simulada"

    def describir(self, imagen, tipo_mime, instrucciones):
        assert imagen.startswith(b"\x89PNG")
        return "Una familia sentada a la mesa conversa con calma."


@pytest.fixture
def variables(url_postgres, tmp_path):
    import secrets

    return {
        "CRIANZAPP_ENTORNO": "pruebas",
        "SECRET_KEY": secrets.token_hex(32),
        "DATABASE_URL": url_postgres,
        "CRIANZAPP_ARCHIVOS_DIR": str(tmp_path / "archivos"),
    }


@pytest.fixture
def editorial(identidad_app, variables, url_postgres):
    """Web con visión simulada, admin y tres personas: autora, revisora y publicadora."""
    web, admin = identidad_app
    web = create_app(cargar_configuracion(variables), esquema=None, catalogo_programa=None, vision=VisionFalsa())
    motor = base_de_datos(web).motor

    @event.listens_for(motor, "connect")
    def como_app(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute("SET ROLE crianzapp_app")
        raw.commit()

    personas = {}
    for nombre, roles in {
        "autora": [Rol.CONTENT_EDITOR],
        "revisora": [Rol.CONTENT_REVIEWER],
        "publicadora": [Rol.CONTENT_PUBLISHER],
        "todo": [Rol.CONTENT_EDITOR, Rol.CONTENT_REVIEWER, Rol.CONTENT_PUBLISHER],
    }.items():
        client, email, _, _ = registrar(web, admin)
        assert login(client, email).status_code == 200
        cuenta = client.get("/api/v1/me").json["account_id"]
        for rol in roles:
            OperadorGrants(admin).asignar(cuenta, rol, None, None, None, datetime.now(UTC), None, "operations", uuid4())
        assert login(client, email).status_code == 200
        personas[nombre] = client
    yield web, admin, personas
    motor.dispose()


def enviar(client, metodo, ruta, datos=None, **kw):
    return getattr(client, metodo)(ruta, json=datos, headers={"X-CSRFToken": csrf(client)}, **kw)


def version_valida(**cambios):
    datos = {
        "titulo": "Respirar antes de responder",
        "descripcion": "Una pausa breve para regularte antes de corregir.",
        "minutos": 12,
        "bloques": [{"formato": "texto", "titulo": "La pausa", "parrafos": ["Cuenta hasta cinco antes de hablar."]}],
    }
    return {**datos, **cambios}


def crear(autora, slug="respirar"):
    respuesta = enviar(
        autora, "post", f"{API}/items", {"slug": slug, "principio": "empoderamiento", **version_valida()}
    )
    assert respuesta.status_code == 201, respuesta.json
    return respuesta.json["version"], respuesta.json["item"]


def mover(client, version, accion, nota=None):
    datos = {"accion": accion, **({"nota": nota} if nota else {})}
    return enviar(client, "post", f"{API}/versions/{version}/transitions", datos)


def publicar(personas, version):
    assert mover(personas["autora"], version, "enviar").status_code == 200
    assert mover(personas["revisora"], version, "aprobar").status_code == 200
    assert mover(personas["publicadora"], version, "publicar").status_code == 200


def cuidadora(web, admin):
    client, email, _, _ = registrar(web, admin)
    assert login(client, email).status_code == 200
    consentimiento(client, "service")
    return client


def test_flujo_completo_con_cambios_solicitados_y_nueva_version(editorial):
    web, admin, p = editorial
    lectora = cuidadora(web, admin)
    version, item = crear(p["autora"])
    assert lectora.get("/biblioteca/modulo/respirar").status_code == 404  # borrador invisible

    assert mover(p["autora"], version, "enviar").json == {"status": "en_revision"}
    assert mover(p["revisora"], version, "solicitar_cambios", "Falta un ejemplo concreto.").json == {
        "status": "borrador"
    }
    assert "Falta un ejemplo concreto." in p["autora"].get(f"/editorial/versiones/{version}").get_data(as_text=True)
    editado = version_valida(titulo="Respirar antes de responder, con ejemplo")
    assert enviar(p["autora"], "put", f"{API}/versions/{version}", editado).status_code == 204
    publicar(p, version)

    pagina = lectora.get("/biblioteca/modulo/respirar")
    assert pagina.status_code == 200 and "con ejemplo" in pagina.get_data(as_text=True)
    assert enviar(p["autora"], "put", f"{API}/versions/{version}", version_valida()).status_code == 409  # inmutable

    nueva = enviar(p["autora"], "post", f"{API}/items/{item}/versions")
    assert nueva.status_code == 201 and nueva.json["number"] == 2
    v2 = nueva.json["version"]
    assert enviar(p["autora"], "put", f"{API}/versions/{v2}", version_valida(titulo="Versión dos")).status_code == 204
    assert "con ejemplo" in lectora.get("/biblioteca/modulo/respirar").get_data(as_text=True)  # sigue la 1
    publicar(p, v2)

    assert "Versión dos" in lectora.get("/biblioteca/modulo/respirar").get_data(as_text=True)
    with admin.connect() as conn:
        estados = conn.execute(text("SELECT number, status FROM content_version ORDER BY number")).all()
        acciones = conn.execute(text("SELECT action FROM content_transition ORDER BY occurred_at")).scalars().all()
        auditoria = conn.execute(text("SELECT count(*) FROM audit_event WHERE action = 'content_transition'")).scalar()
    assert estados == [(1, "retirada"), (2, "publicada")]
    assert "retiro_por_nueva_version" in acciones and acciones.count("publicar") == 2
    assert auditoria == len(acciones)


def test_separacion_de_funciones_y_roles(editorial):
    web, admin, p = editorial
    version, _ = crear(p["todo"], "propio")
    assert mover(p["todo"], version, "enviar").status_code == 200

    assert mover(p["todo"], version, "aprobar").status_code == 403  # autora con todos los roles
    assert mover(p["autora"], version, "aprobar").status_code == 403  # sin rol de revisión
    assert mover(p["revisora"], version, "publicar").status_code == 403  # sin rol: no se revela el estado
    assert mover(p["publicadora"], version, "publicar").status_code == 409  # todavía no aprobada
    assert mover(p["revisora"], version, "aprobar").status_code == 200
    assert mover(p["revisora"], version, "publicar").status_code == 403  # sin rol de publicación
    lectora = cuidadora(web, admin)
    assert lectora.get("/editorial").status_code == 404
    assert (
        enviar(lectora, "post", f"{API}/items", {"slug": "x", "principio": "conexion", **version_valida()}).status_code
        == 403
    )
    assert mover(lectora, version, "publicar").status_code == 403


def test_no_se_publica_lo_que_incumple_las_reglas(editorial):
    _web, _admin, p = editorial
    version, _ = crear(p["autora"], "corto")
    assert enviar(p["autora"], "put", f"{API}/versions/{version}", version_valida(minutos=5)).status_code == 204
    assert mover(p["autora"], version, "enviar").status_code == 200
    assert mover(p["revisora"], version, "aprobar").status_code == 200

    respuesta = mover(p["publicadora"], version, "publicar")

    assert respuesta.status_code == 409
    assert respuesta.json["error"]["code"] == "not_publishable"
    assert any("10 y 15 minutos" in problema for problema in respuesta.json["error"]["problems"])


def test_la_base_impide_editar_lo_publicado_y_borrar(editorial, url_postgres, rol_app):
    _web, _admin, p = editorial
    version, _ = crear(p["autora"], "fijo")
    publicar(p, version)
    motor = create_engine(url_postgres, poolclass=pool.NullPool)

    @event.listens_for(motor, "connect")
    def como_app(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute(f"SET ROLE {rol_app}")
        raw.commit()

    for sql in (
        "UPDATE content_version SET title = 'cambiado' WHERE id = :v",
        "UPDATE content_version SET status = 'borrador' WHERE id = :v",
        "DELETE FROM content_version WHERE id = :v",
    ):
        with pytest.raises(DBAPIError), motor.begin() as conn:
            conn.execute(text(sql), {"v": version})
    motor.dispose()


def test_publicaciones_concurrentes_dejan_una_sola_vigente(editorial):
    _web, _admin, p = editorial
    v1, item = crear(p["autora"], "carrera")
    publicar(p, v1)
    candidatas = []
    for _ in range(3):
        v = enviar(p["autora"], "post", f"{API}/items/{item}/versions").json["version"]
        assert mover(p["autora"], v, "enviar").status_code == 200
        assert mover(p["revisora"], v, "aprobar").status_code == 200
        candidatas.append(v)

    with ThreadPoolExecutor(max_workers=3) as hilos:
        codigos = list(hilos.map(lambda v: mover(p["publicadora"], v, "publicar").status_code, candidatas))

    assert sorted(codigos) == [200, 200, 200]  # se serializan: cada una retira la anterior
    with _admin.connect() as conn:
        vigentes = conn.execute(text("SELECT count(*) FROM content_version WHERE status = 'publicada'")).scalar()
    assert vigentes == 1


def test_xss_almacenado_se_escapa_en_editorial_y_biblioteca(editorial):
    web, admin, p = editorial
    datos = {"slug": "xss", "principio": "conexion", **version_valida(titulo=f"Título {SCRIPT}")}
    version = enviar(p["autora"], "post", f"{API}/items", datos).json["version"]
    publicar(p, version)
    lectora = cuidadora(web, admin)

    for html in (
        p["autora"].get(f"/editorial/versiones/{version}").get_data(as_text=True),
        p["autora"].get("/editorial").get_data(as_text=True),
        lectora.get("/biblioteca/modulo/xss").get_data(as_text=True),
    ):
        assert SCRIPT not in html and "&lt;script&gt;" in html


def test_subir_ver_y_publicar_un_recurso(editorial, tmp_path):
    web, admin, p = editorial
    version, _ = crear(p["autora"], "con-imagen")
    imagen = png(4, 4)

    subida = p["autora"].post(
        f"{API}/assets", data={"archivo": (__import__("io").BytesIO(imagen), "familia.png", "image/png")},
        headers={"X-CSRFToken": csrf(p["autora"])}, content_type="multipart/form-data",
    )  # fmt: skip
    assert subida.status_code == 201, subida.json
    recurso, ident = subida.json["recurso"], subida.json["id"]
    guardados = list((tmp_path / "archivos").iterdir())
    assert len(guardados) == 1 and guardados[0].name != "familia.png" and guardados[0].read_bytes() == imagen
    bloques = [*version_valida()["bloques"], {"formato": "infografia", "recurso": recurso, "titulo": "Familia"}]
    assert enviar(p["autora"], "put", f"{API}/versions/{version}", version_valida(bloques=bloques)).status_code == 204

    propuesta = enviar(p["autora"], "post", f"{API}/versions/{version}/blocks/1/alt-text/proposal")
    assert propuesta.status_code == 200 and propuesta.json["status"] == "propuesto"
    assert mover(p["autora"], version, "enviar").status_code == 200
    assert mover(p["revisora"], version, "aprobar").status_code == 200
    bloqueada = mover(p["publicadora"], version, "publicar")
    assert bloqueada.status_code == 409  # la propuesta del modelo no basta
    assert any("alt-text" in x for x in bloqueada.json["error"]["problems"])

    lectora = cuidadora(web, admin)
    assert lectora.get(f"/biblioteca/archivos/{ident}").status_code == 404  # no publicado
    previa = p["autora"].get(f"/editorial/archivos/{ident}")
    assert previa.status_code == 200 and previa.data == imagen
    assert previa.headers["Content-Security-Policy"] == "default-src 'none'; sandbox; frame-ancestors 'none'"
    assert previa.headers["X-Content-Type-Options"] == "nosniff"
    assert previa.headers["Content-Disposition"].startswith("inline;")
    assert lectora.get(f"/editorial/archivos/{ident}").status_code == 404


def test_rechazos_de_subida(editorial, identidad_app):
    _web, _admin, p = editorial

    def subir(client, datos, nombre, tipo):
        return client.post(
            f"{API}/assets", data={"archivo": (__import__("io").BytesIO(datos), nombre, tipo)},
            headers={"X-CSRFToken": csrf(client)}, content_type="multipart/form-data",
        )  # fmt: skip

    svg = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>'
    assert subir(p["autora"], svg, "x.svg", "image/svg+xml").json["error"]["code"] == "tipo_no_admitido"
    assert subir(p["autora"], png(), "x.pdf", "application/pdf").json["error"]["code"] == "tipo_no_coincide"
    assert subir(p["autora"], PDF, "guia.pdf", "application/pdf").status_code == 201
    assert subir(p["revisora"], png(), "x.png", "image/png").status_code == 403
    sin_csrf = p["autora"].post(
        f"{API}/assets", data={"archivo": (__import__("io").BytesIO(png()), "x.png", "image/png")}
    )
    assert sin_csrf.status_code == 400
    web_sin_almacen, _admin2 = identidad_app
    assert "editorial_api.subir" in web_sin_almacen.view_functions


def test_integridad_rota_no_se_sirve(editorial, tmp_path):
    _web, _admin, p = editorial
    subida = p["autora"].post(
        f"{API}/assets", data={"archivo": (__import__("io").BytesIO(png()), "x.png", "image/png")},
        headers={"X-CSRFToken": csrf(p["autora"])}, content_type="multipart/form-data",
    )  # fmt: skip
    archivo = next((tmp_path / "archivos").iterdir())
    archivo.write_bytes(png(2, 2))

    assert p["autora"].get(f"/editorial/archivos/{subida.json['id']}").status_code == 500


def test_frame_src_solo_en_modulos_con_video(editorial):
    web, admin, p = editorial
    con_video, _ = crear(p["autora"], "con-video")
    video = {
        "formato": "video",
        "url": "https://www.youtube-nocookie.com/embed/abc",
        "titulo": "V",
        "transcripcion": "T",
    }
    bloques = [*version_valida()["bloques"], video]
    assert enviar(p["autora"], "put", f"{API}/versions/{con_video}", version_valida(bloques=bloques)).status_code == 204
    publicar(p, con_video)
    sin_video, _ = crear(p["autora"], "sin-video")
    publicar(p, sin_video)
    lectora = cuidadora(web, admin)

    csp_video = lectora.get("/biblioteca/modulo/con-video").headers["Content-Security-Policy"]
    csp_otro = lectora.get("/biblioteca/modulo/sin-video").headers["Content-Security-Policy"]

    assert "frame-src https://www.youtube-nocookie.com" in csp_video and "*" not in csp_video
    assert "script-src 'self'" in csp_video  # no se debilita script-src
    assert "frame-src" not in csp_otro
    malo = version_valida(bloques=[*bloques[:1], {**video, "url": "https://evil.example/embed"}])
    otro, _ = crear(p["autora"], "video-malo")
    assert enviar(p["autora"], "put", f"{API}/versions/{otro}", malo).status_code == 400


def test_completar_revalida_consentimiento_sesion_y_publicacion(editorial):
    web, admin, p = editorial
    version, _ = crear(p["autora"], "completar")
    publicar(p, version)
    lectora = cuidadora(web, admin)
    ruta = "/api/v1/content/modules/completar/completion"

    assert enviar(lectora, "post", ruta).status_code == 204
    assert enviar(lectora, "post", ruta).status_code == 204  # idempotente
    consentimiento(lectora, "service", False)
    assert enviar(lectora, "post", ruta).status_code == 403
    consentimiento(lectora, "service")
    assert mover(p["publicadora"], version, "retirar").status_code == 200
    assert enviar(lectora, "post", ruta).status_code == 404  # retirado
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM content_completion")).scalar() == 1


def test_retirada_concurrente_del_consentimiento_no_cruza_la_escritura(editorial):
    web, admin, p = editorial
    version, _ = crear(p["autora"], "carrera-consentimiento")
    publicar(p, version)
    lectoras = [cuidadora(web, admin) for _ in range(4)]
    ruta = "/api/v1/content/modules/carrera-consentimiento/completion"

    def completar_y_retirar(client):
        with ThreadPoolExecutor(max_workers=2) as hilos:
            completar = hilos.submit(enviar, client, "post", ruta)
            hilos.submit(consentimiento, client, "service", False)
            return completar.result().status_code

    codigos = [completar_y_retirar(c) for c in lectoras]

    assert set(codigos) <= {204, 403}
    with admin.connect() as conn:
        # Cada marca existente se escribió con el consentimiento todavía vigente: es anterior a la retirada.
        cruzadas = conn.execute(
            text("""
            SELECT count(*) FROM content_completion c
            WHERE EXISTS (
              SELECT 1 FROM consent_record r WHERE r.account_id = c.account_id AND r.purpose = 'service'
                AND NOT r.accepted AND r.occurred_at < c.completed_at)
            """)
        ).scalar()
    assert cruzadas == 0
