"""T-CONTENT con PostgreSQL: solo lo publicado llega al cuidador; completar es idempotente."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from crianzapp.infrastructure.db import base_de_datos
from crianzapp.sinteticos.contenido_ejemplo import MODULOS, sembrar_contenido

from .test_autorizacion import consentimiento
from .test_identidad import csrf, login, registrar

SLUG = MODULOS[0][0].slug


def _cuidador(web, admin, servicio=True):
    client, email, _datos, _token = registrar(web, admin)
    assert login(client, email).status_code == 200
    if servicio:
        consentimiento(client, "service")
    return client


def _completar(client, slug=SLUG):
    return client.post(f"/api/v1/content/modules/{slug}/completion", headers={"X-CSRFToken": csrf(client)})


def _estado(admin, slug, estado):
    """Deja el módulo sin versión publicada por transiciones legales (el disparador de 0009 lo exige):
    retira la publicada y, para borrador o revisión, crea la versión siguiente en ese estado."""
    with admin.begin() as conn:
        item = conn.execute(text("SELECT id FROM content_item WHERE slug = :slug"), {"slug": slug}).scalar_one()
        conn.execute(
            text("UPDATE content_version SET status = 'retirada' WHERE item_id = :i AND status = 'publicada'"),
            {"i": item},
        )
        if estado != "retirada":
            conn.execute(
                text("""
                INSERT INTO content_version (id, item_id, number, status, title, description, minutes, blocks)
                SELECT gen_random_uuid(), item_id, number + 1, 'borrador', title, description, minutes, blocks
                FROM content_version WHERE item_id = :i ORDER BY number DESC LIMIT 1
                """),
                {"i": item},
            )
            if estado == "en_revision":
                conn.execute(
                    text("""
                    UPDATE content_version SET status = 'en_revision'
                    WHERE item_id = :i AND status = 'borrador'
                    """),
                    {"i": item},
                )


@pytest.fixture
def biblioteca(identidad_app):
    web, admin = identidad_app
    assert sembrar_contenido(admin) == 3
    assert sembrar_contenido(admin) == 3  # idempotente
    return web, admin


def test_el_cuidador_navega_por_principio_y_ve_los_publicados(biblioteca):
    web, admin = biblioteca
    client = _cuidador(web, admin)

    indice = client.get("/biblioteca").get_data(as_text=True)
    conexion = client.get("/biblioteca/conexion").get_data(as_text=True)
    modulo = client.get(f"/biblioteca/modulo/{SLUG}")

    for _item, version in MODULOS:
        assert version.titulo in indice
    assert MODULOS[0][1].titulo in conexion and MODULOS[2][1].titulo not in conexion
    assert modulo.status_code == 200
    assert modulo.headers["Cache-Control"] == "no-store"
    assert client.get("/biblioteca/otro-principio").status_code == 404


@pytest.mark.parametrize("estado", ["borrador", "en_revision", "retirada"])
def test_lo_no_publicado_da_404_al_cuidador(biblioteca, estado):
    web, admin = biblioteca
    client = _cuidador(web, admin)
    _estado(admin, SLUG, estado)

    assert client.get(f"/biblioteca/modulo/{SLUG}").status_code == 404
    assert MODULOS[0][1].titulo not in client.get("/biblioteca").get_data(as_text=True)
    assert _completar(client).status_code == 404
    assert client.get("/biblioteca/modulo/no-existe").status_code == 404


def test_sin_consentimiento_de_servicio_se_pide_aceptarlo(biblioteca):
    web, admin = biblioteca
    client = _cuidador(web, admin, servicio=False)

    pagina = client.get("/biblioteca")

    assert pagina.status_code == 403
    assert "Falta aceptar el uso del servicio" in pagina.get_data(as_text=True)
    assert _completar(client).status_code == 403


def test_completar_es_idempotente_por_cuenta_y_exige_csrf(biblioteca):
    web, admin = biblioteca
    a = _cuidador(web, admin)
    b = _cuidador(web, admin)

    assert a.post(f"/api/v1/content/modules/{SLUG}/completion").status_code == 400  # sin token CSRF
    assert _completar(a).status_code == 204
    assert _completar(a).status_code == 204

    assert "Completado" in a.get("/biblioteca").get_data(as_text=True)
    assert "Completado" not in b.get("/biblioteca").get_data(as_text=True)
    with admin.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM content_completion")).scalar_one() == 1


def test_el_rol_de_la_app_no_edita_contenido(biblioteca):
    web, _admin = biblioteca

    with base_de_datos(web).motor.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM content_version")).scalar_one() == 3
        with pytest.raises(ProgrammingError):
            conn.execute(text("UPDATE content_version SET title = 'x'"))


def test_una_sola_version_publicada_por_modulo(biblioteca):
    _web, admin = biblioteca
    item = MODULOS[0][0].id

    with pytest.raises(IntegrityError), admin.begin() as conn:
        conn.execute(
            text("""
            INSERT INTO content_version (id, item_id, number, status, title, description, minutes, blocks, published_at)
            VALUES (:id, :item, 2, 'publicada', 't', 'd', 12, '[]', now())
            """),
            {"id": uuid4(), "item": item},
        )
