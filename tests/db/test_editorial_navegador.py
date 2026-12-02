"""Flujo editorial en Chromium con interacciones reales: autora, revisora, publicadora y cuidadora."""

import re
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from crianzapp.domain.authorization.modelo import Rol
from crianzapp.infrastructure.db.estudio import OperadorGrants

from .navegador import correr_axe, ingresar, servido
from .test_autorizacion import consentimiento
from .test_identidad import PASSWORD, login, registrar


def _persona(web, admin, *roles):
    client, email, _, _ = registrar(web, admin)
    assert login(client, email).status_code == 200
    cuenta = client.get("/api/v1/me").json["account_id"]
    for rol in roles:
        OperadorGrants(admin).asignar(cuenta, rol, None, None, None, datetime.now(UTC), None, "operations", uuid4())
    if roles:
        assert login(client, email).status_code == 200  # el cambio de privilegios revocó la sesión
    return client, email


@pytest.mark.e2e
def test_crear_revisar_aprobar_y_publicar_desde_la_interfaz(identidad_app):
    web, admin = identidad_app
    _, autora = _persona(web, admin, Rol.CONTENT_EDITOR)
    _, revisora = _persona(web, admin, Rol.CONTENT_REVIEWER)
    _, publicadora = _persona(web, admin, Rol.CONTENT_PUBLISHER)
    lectora_api, lectora = _persona(web, admin)
    consentimiento(lectora_api, "service")

    with servido(web) as (base, navegador):
        pagina = ingresar(navegador, base, autora, PASSWORD)
        pagina.goto(base + "/editorial")
        assert correr_axe(pagina) == []
        pagina.get_by_label("Identificador en la URL").fill("jugar-juntos")
        pagina.get_by_label("Principio").select_option("conexion")
        pagina.get_by_label("Título", exact=True).fill("Diez minutos de juego")
        pagina.get_by_label("Descripción breve").fill("Un rato de juego sin pantallas para conectar.")
        pagina.get_by_label("Duración en minutos").fill("12")
        pagina.get_by_label(re.compile("^Texto")).fill("Por qué jugar\n\nEl juego compartido calma.\n\nDeja que guíe.")
        pagina.get_by_label(re.compile("^Para recordar")).fill("Sin pantallas\nDiez minutos")
        pagina.get_by_role("button", name="Crear borrador").click()
        pagina.wait_for_url(re.compile(r".*/editorial/versiones/[0-9a-f-]+$"))
        url_version = pagina.url
        assert pagina.get_by_role("heading", name=re.compile("Diez minutos de juego")).is_visible()
        assert "El juego compartido calma." in pagina.locator(".editorial__previa").inner_text()
        assert correr_axe(pagina) == []
        pagina.get_by_role("button", name="Enviar a revisión").click()
        pagina.wait_for_load_state("networkidle")
        assert "en revision" in pagina.get_by_role("heading", level=1).inner_text()
        assert pagina.get_by_role("button", name="Aprobar").count() == 0  # la autora no revisa

        revision = ingresar(navegador, base, revisora, PASSWORD)
        revision.goto(url_version)
        revision.get_by_role("button", name="Aprobar").click()
        revision.wait_for_load_state("networkidle")
        assert "aprobada" in revision.get_by_role("heading", level=1).inner_text()

        publicacion = ingresar(navegador, base, publicadora, PASSWORD)
        publicacion.goto(url_version)
        publicacion.get_by_role("button", name="Publicar").click()
        publicacion.wait_for_load_state("networkidle")
        assert "publicada" in publicacion.get_by_role("heading", level=1).inner_text()

        cuidadora = ingresar(navegador, base, lectora, PASSWORD)
        cuidadora.goto(base + "/biblioteca/modulo/jugar-juntos")
        assert cuidadora.get_by_role("heading", level=1).inner_text() == "Diez minutos de juego"
        assert cuidadora.goto(base + "/editorial").status == 404


@pytest.mark.e2e
def test_publicar_sin_cumplir_muestra_los_problemas(identidad_app):
    web, admin = identidad_app
    autora_api, _ = _persona(web, admin, Rol.CONTENT_EDITOR)
    _, revisora = _persona(web, admin, Rol.CONTENT_REVIEWER)
    _, publicadora = _persona(web, admin, Rol.CONTENT_PUBLISHER)
    from .test_editorial import crear, enviar, mover, version_valida

    version, _ = crear(autora_api, "corto-ui")
    assert (
        enviar(autora_api, "put", f"/api/v1/editorial/versions/{version}", version_valida(minutos=5)).status_code == 204
    )
    assert mover(autora_api, version, "enviar").status_code == 200

    with servido(web) as (base, navegador):
        revision = ingresar(navegador, base, revisora, PASSWORD)
        revision.goto(f"{base}/editorial/versiones/{version}")
        revision.get_by_role("button", name="Aprobar").click()
        revision.wait_for_load_state("networkidle")
        publicacion = ingresar(navegador, base, publicadora, PASSWORD)
        publicacion.goto(f"{base}/editorial/versiones/{version}")
        assert "10 y 15 minutos" in publicacion.get_by_text("Antes de publicar").locator("..").inner_text()
        publicacion.get_by_role("button", name="Publicar").click()
        alerta = publicacion.locator("[data-errores-editorial]")
        alerta.wait_for(state="visible")
        assert "10 y 15 minutos" in alerta.inner_text()
