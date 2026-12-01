"""Cada tool se invoca directamente, sin LLM (migradas del Avance 3)."""

from crianzapp.application.assistant.herramientas import (
    DOMINIOS_PERMITIDOS_WEB,
    MAX_CARACTERES_EXTRACTO_WEB,
    MAX_CARACTERES_FRAGMENTO,
    MAX_FRAGMENTOS_TOOL,
    MAX_RESULTADOS_WEB,
    buscar_en_base,
    buscar_en_web,
    generar_referencia_apa,
)


def test_buscar_en_base_devuelve_documento_y_ubicacion(base):
    resultado = buscar_en_base("¿Qué son los rituales a la hora de dormir?", base)

    assert resultado
    for fragmento in resultado:
        assert fragmento["documento"]
        assert fragmento["pagina"] or fragmento["seccion"]


def test_limites_de_fragmentos_y_longitud_estan_en_codigo(base):
    resultado = buscar_en_base("rituales dormir juego hidratación sentidos rabietas cuerpo", base)

    assert len(resultado) <= MAX_FRAGMENTOS_TOOL
    assert all(len(f["texto"]) <= MAX_CARACTERES_FRAGMENTO for f in resultado)


def test_fuera_de_dominio_y_consulta_vacia_devuelven_lista_vacia(base):
    assert buscar_en_base("¿Cuál es la capital de Francia?", base) == []
    assert buscar_en_base("   ", base) == []


def test_apa_reconoce_documento_por_tema():
    resultado = generar_referencia_apa("el de empoderamiento")

    assert resultado["documento"] == "empoderamiento"
    assert "2013" in resultado["referencia_apa"]
    assert "Empoderamiento" in resultado["referencia_apa"]


def test_apa_reconoce_articulo_academico_real():
    resultado = generar_referencia_apa("artículo de Gómez Muzzio")

    assert "Terapia Psicológica" in resultado["referencia_apa"]
    assert "2008" in resultado["referencia_apa"]


def test_apa_no_inventa_citas():
    resultado = generar_referencia_apa("un documento que no existe")

    assert "error" in resultado
    assert "referencia_apa" not in resultado


class BuscadorFalso:
    def __init__(self, respuesta=None, error=None):
        self.respuesta = respuesta or {"results": []}
        self.error = error
        self.llamadas = []

    def search(self, query, *, include_domains, max_results):
        self.llamadas.append({"query": query, "include_domains": include_domains, "max_results": max_results})
        if self.error:
            raise self.error
        return self.respuesta


def test_web_rechaza_si_no_se_uso_la_base_primero():
    buscador = BuscadorFalso()

    resultado = buscar_en_web("normas vigentes", se_uso_base=False, buscador=buscador)

    assert "error" in resultado[0]
    assert buscador.llamadas == []  # ni siquiera llega al proveedor


def test_web_sin_buscador_configurado_no_rompe():
    assert "error" in buscar_en_web("tema", se_uso_base=True, buscador=None)[0]


def test_web_usa_dominios_fijos_y_recorta_resultados():
    respuesta = {
        "results": [{"title": f"T{i}", "url": f"https://icbf.gov.co/{i}", "content": "c" * 500} for i in range(5)]
    }
    buscador = BuscadorFalso(respuesta)

    resultado = buscar_en_web("tema público", se_uso_base=True, buscador=buscador)

    assert len(resultado) == MAX_RESULTADOS_WEB
    assert all(r["origen"] == "web" and len(r["extracto"]) <= MAX_CARACTERES_EXTRACTO_WEB for r in resultado)
    assert buscador.llamadas[0]["include_domains"] == DOMINIOS_PERMITIDOS_WEB
    assert buscador.llamadas[0]["max_results"] <= MAX_RESULTADOS_WEB
    assert {"icbf.gov.co", "who.int"} <= set(DOMINIOS_PERMITIDOS_WEB)


def test_web_si_el_proveedor_falla_devuelve_error_controlado():
    resultado = buscar_en_web("tema", se_uso_base=True, buscador=BuscadorFalso(error=TimeoutError("lento")))

    assert "error" in resultado[0]
