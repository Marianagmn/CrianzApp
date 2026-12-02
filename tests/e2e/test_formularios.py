"""Formularios de identidad en un navegador real: validación, foco y token del enlace."""

TOKEN_SINTETICO = "A" * 43  # forma válida de token (43 caracteres URL-safe); no existe en ninguna base


def _peticiones_api(pagina):
    enviadas = []
    pagina.on("request", lambda r: enviadas.append(r.url) if "/api/v1/" in r.url else None)
    return enviadas


def test_enviar_vacio_muestra_el_resumen_con_foco_y_no_llama_a_la_api(navegador, servidor):
    pagina = navegador.new_page()
    enviadas = _peticiones_api(pagina)
    pagina.goto(servidor + "/ingresar")

    pagina.get_by_role("button", name="Ingresar").click()

    resumen = pagina.locator("[data-resumen-errores]")
    assert resumen.is_visible()
    assert pagina.evaluate("document.activeElement.matches('[data-resumen-errores]')")
    assert pagina.locator("#campo-email").get_attribute("aria-invalid") == "true"
    assert pagina.locator("#error-email").inner_text().startswith("Escribe")
    assert enviadas == []
    pagina.close()


def test_el_resumen_enlaza_al_campo_con_error(navegador, servidor):
    pagina = navegador.new_page()
    pagina.goto(servidor + "/registro")
    pagina.fill("#campo-invitation", "codigo")
    pagina.fill("#campo-email", "persona@example.com")
    pagina.fill("#campo-password", "una frase larga de prueba")
    pagina.fill("#campo-confirmacion", "otra frase distinta larga")

    pagina.get_by_role("button", name="Crear cuenta").click()
    pagina.locator("[data-resumen-errores] a").first.click()

    assert pagina.evaluate("document.activeElement.id") == "campo-confirmacion"
    assert "no coinciden" in pagina.locator("#error-confirmacion").inner_text()
    pagina.close()


def test_contrasena_corta_se_avisa_antes_de_enviar(navegador, servidor):
    pagina = navegador.new_page()
    enviadas = _peticiones_api(pagina)
    pagina.goto(servidor + "/restablecer-clave#token=" + TOKEN_SINTETICO)
    pagina.fill("#campo-password", "corta")
    pagina.fill("#campo-confirmacion", "corta")

    pagina.get_by_role("button", name="Guardar contraseña").click()

    assert "al menos 15 caracteres" in pagina.locator("#error-password").inner_text()
    assert enviadas == []
    pagina.close()


def test_el_token_del_enlace_se_borra_de_la_url_al_cargar(navegador, servidor):
    pagina = navegador.new_page()
    pagina.goto(servidor + "/verificar-correo#token=" + TOKEN_SINTETICO)

    pagina.wait_for_function("window.location.hash === ''")
    assert "token" not in pagina.url  # ni en el historial ni en un Referer
    assert pagina.get_by_role("button", name="Confirmar mi correo").is_enabled()
    pagina.close()


def test_sin_token_valido_el_formulario_se_desactiva_y_lo_explica(navegador, servidor):
    pagina = navegador.new_page()
    pagina.goto(servidor + "/verificar-correo#token=no-es-un-token")

    assert pagina.get_by_role("button", name="Confirmar mi correo").is_disabled()
    assert "no es válido" in pagina.locator("[data-resumen-errores]").inner_text()
    pagina.close()


def test_el_modulo_carga_sin_violar_la_csp(navegador, servidor):
    pagina = navegador.new_page()
    errores = []
    pagina.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pagina.goto(servidor + "/registro")
    pagina.wait_for_load_state("networkidle")

    assert not [e for e in errores if "Content Security Policy" in e]
    pagina.close()
