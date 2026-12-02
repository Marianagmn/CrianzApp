"""Demo 1 a través de Chromium y las rutas reales, con correo sintético."""

import os
from pathlib import Path
from threading import Thread
from uuid import uuid4

import pytest
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from crianzapp.infrastructure.db.identidad import IdentidadPostgres

from .test_identidad import AUTH, ME, NEW_PASSWORD, PASSWORD, correo


@pytest.mark.e2e
def test_demo_sintetica_navegador(identidad_app):
    app, admin = identidad_app
    server = make_server("127.0.0.1", 0, app, threaded=True)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    email = f"{uuid4().hex}@example.com"
    invitation = IdentidadPostgres(admin).invitacion_sintetica(email)
    try:
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).exists():
                motivo = "Falta Chromium de Playwright (python -m playwright install chromium)"
                if os.environ.get("CRIANZAPP_EXIGIR_E2E") == "1":
                    pytest.fail(motivo)
                pytest.skip(motivo)
            browser = playwright.chromium.launch()
            page = browser.new_page()
            assert page.goto(f"http://127.0.0.1:{server.server_port}/").ok

            def api(path, values=None):
                return page.evaluate(
                    """async ({path, values}) => {
                        const headers = {};
                        if (values !== null) {
                            const seed = await fetch('/api/v1/auth/csrf');
                            headers['X-CSRFToken'] = (await seed.json()).csrf_token;
                            headers['Content-Type'] = 'application/json';
                        }
                        const response = await fetch(path, {
                            method: values !== null ? 'POST' : 'GET',
                            headers,
                            body: values !== null ? JSON.stringify(values) : null,
                        });
                        return {
                            status: response.status,
                            body: response.status === 204 ? null : await response.json(),
                            cache: response.headers.get('Cache-Control'),
                        };
                    }""",
                    {"path": path, "values": values},
                )

            def token_desde_fragmento(token):
                return page.evaluate(
                    """async token => {
                        const helper = await import('/static/js/identidad.js');
                        history.replaceState(null, '', '#token=' + token);
                        const value = helper.tomarTokenDeEnlace();
                        if (location.hash || localStorage.length || sessionStorage.length) {
                            throw new Error('El token debe quedar solo en memoria');
                        }
                        return value;
                    }""",
                    token,
                )

            assert api(ME)["status"] == 401
            assert (
                api(AUTH + "register", {"email": email, "password": PASSWORD, "invitation": invitation})["status"]
                == 202
            )
            verification = token_desde_fragmento(correo(app, email, "verify"))
            assert api(AUTH + "verify", {"token": verification})["status"] == 204
            assert api(AUTH + "login", {"email": email, "password": PASSWORD})["status"] == 200
            session = next(cookie for cookie in page.context.cookies() if cookie["name"] == "crianzapp")
            assert session["httpOnly"] and session["sameSite"] == "Lax"
            assert "crianzapp=" not in page.evaluate("document.cookie")
            assert all(not option["accepted"] for option in api(ME + "/consents")["body"]["choices"])
            assert (
                api(ME + "/consents", {"purpose": "service", "version": "draft-1", "accepted": True})["status"] == 204
            )
            choices = api(ME + "/consents")["body"]["choices"]
            assert [option["purpose"] for option in choices if option["accepted"]] == ["service"]
            assert api(ME)["status"] == 200 and api(ME)["cache"] == "no-store"
            assert api(AUTH + "logout", {})["status"] == 204
            assert api(ME)["status"] == 401
            assert api(AUTH + "recovery", {"email": email})["status"] == 202
            reset = token_desde_fragmento(correo(app, email, "recovery"))
            assert api(AUTH + "recovery/confirm", {"token": reset, "password": NEW_PASSWORD})["status"] == 204
            assert api(AUTH + "login", {"email": email, "password": NEW_PASSWORD})["status"] == 200
            assert api(AUTH + "logout", {})["status"] == 204
            browser.close()
    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()
