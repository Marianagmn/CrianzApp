"""Pruebas en un navegador real (Chromium con Playwright) contra la app servida en local.

La app es la real (create_app), con sus cabeceras y su CSP: lo que pasa aquí es lo
que ve una persona. Se omiten, con el motivo visible, si Chromium no está
instalado (`python -m playwright install chromium`); con CRIANZAPP_EXIGIR_E2E=1,
como en la CI, fallan en lugar de omitirse.
"""

import os
import secrets
import sys
import threading
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

from flask import render_template  # noqa: E402
from jinja2 import ChoiceLoader, FileSystemLoader  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from crianzapp import create_app  # noqa: E402
from crianzapp.config import cargar_configuracion  # noqa: E402

AXE = Path(__file__).parent / "vendor" / "axe.min.js"


def pytest_collection_modifyitems(items):
    for item in items:
        if Path(item.fspath).is_relative_to(Path(__file__).parent):
            item.add_marker(pytest.mark.e2e)


def _chromium_disponible() -> bool:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:  # sin Playwright o sin navegador: las pruebas se omiten
        return False


@pytest.fixture(scope="session")
def servidor():
    """La app real servida en un puerto libre de 127.0.0.1, en un hilo."""
    app = create_app(
        cargar_configuracion(
            {
                "CRIANZAPP_ENTORNO": "pruebas",
                "SECRET_KEY": secrets.token_hex(32),
                # Puerto 1: las páginas públicas no usan la base.
                "DATABASE_URL": "postgresql://crianzapp_app:sintetica@127.0.0.1:1/crianzapp_pruebas",
            }
        )
    )
    # Muestrario de componentes: solo existe en esta fixture, nunca en la app real.
    app.jinja_loader = ChoiceLoader(
        [app.jinja_loader, FileSystemLoader(str(RAIZ / "tests" / "presentacion" / "plantillas"))]
    )

    @app.get("/_muestrario")
    def muestrario():
        return render_template("muestrario.html")

    # Caracterización sin sesión ni base: la misma plantilla y el mismo módulo JS que
    # /caracterizacion; las pruebas interceptan /api/v1/me/onboarding con page.route.
    @app.get("/_caracterizacion")
    def caracterizacion():
        esquema = app.extensions["crianzapp.esquema_onboarding"]
        return render_template("onboarding/caracterizacion.html", esquema=esquema, orden=list(esquema.campos))

    # Chat sin sesión ni asistente real: las pruebas interceptan /api/v1/assistant con page.route.
    @app.get("/_asistente")
    def asistente():
        return render_template("asistente/chat.html", disponible=True, maximo=1000)

    # Check-ins (S7) con el contrato propuesto; las pruebas interceptan /api/v1/checkins.
    @app.get("/_checkin")
    def checkin():
        return render_template("checkin/_muestra.html")

    # Tablero con la fuente sintética, sin sesión (la sesión y el permiso se prueban en tests/db).
    @app.get("/_tablero")
    def tablero_muestra():
        from datetime import date

        from crianzapp.application.dashboard import metricas
        from crianzapp.presentation import graficas
        from crianzapp.sinteticos.tablero import TableroSintetico

        fuente = TableroSintetico()
        corte = date(2027, 3, 1)
        datos = fuente.datos("C-01", corte)
        puntos = metricas.serie_semanal(datos, hasta=corte)
        return render_template(
            "tablero/tablero.html",
            cohortes=fuente.cohortes(),
            elegida="C-01",
            corte=corte,
            sintetico=True,
            resumen=metricas.resumen(datos),
            puntos=puntos,
            serie=graficas.lineas(puntos),
            embudo=graficas.barras(metricas.embudo_completitud(datos)),
            estres=graficas.barras(metricas.distribucion_estres(datos)),
            calor=graficas.calor(metricas.mapa_de_calor(datos, corte)),
            k=metricas.K_MINIMO,
            motor=(motor := metricas.motor_ia(datos)),
            principios=graficas.barras(motor.por_principio),
            sentimiento=graficas.barras(metricas.distribucion_sentimiento(datos)),
        )

    # Cuestionarios (S10): cualquier instrumento del motor, con la API interceptada.
    @app.get("/_instrumento/<codigo>")
    def instrumento(codigo):
        from crianzapp.infrastructure.instrumentos import cargar

        return render_template(
            "instrumentos/cuestionario.html",
            instrumento=cargar(codigo),
            api=f"/api/v1/instrumentos/{codigo}/respuestas",
        )

    # Simulador (S11) sin sesión: las pruebas interceptan /api/v1/simulador.
    @app.get("/_practicar/<id_>")
    def practicar(id_):
        from crianzapp.infrastructure.simulador import cargar as cargar_escenarios

        _v, borrador, escenarios = cargar_escenarios()
        escenario = next(e for e in escenarios if e.id == id_)
        return render_template("simulador/practica.html", escenario=escenario, maximo=500, borrador=borrador)

    # Gimnasio (S12): reto y progreso con datos de ejemplo; la API se intercepta.
    @app.get("/_gimnasio/reto/<id_>")
    def gimnasio_reto(id_):
        from crianzapp.domain.gimnasio.banco import cargar as cargar_banco
        from crianzapp.domain.gimnasio.banco import para_el_cliente

        banco = cargar_banco()
        return render_template(
            "gimnasio/reto.html",
            item=para_el_cliente(banco.item(id_)),
            necesidades=banco.necesidades,
            api="/api/v1/gimnasio/respuestas",
            borrador=banco.borrador,
        )

    @app.get("/_gimnasio/progreso")
    def gimnasio_progreso():
        from crianzapp.domain.gimnasio.banco import cargar as cargar_banco

        banco = cargar_banco()
        return render_template(
            "gimnasio/progreso.html",
            insignias=banco.insignias,
            obtenidas={"primer-paso"},
            avances={"guardian-conexion": 3, "maestro-regulacion": 1},
        )

    # Muro (S13) con publicaciones sintéticas; la API se intercepta.
    @app.get("/_muro")
    def muro_muestra():
        from crianzapp.domain.muro.modelo import MAX_CARACTERES, REACCIONES, TIPOS, avatar, visibles
        from crianzapp.sinteticos.muro import MuroSintetico

        fuente = MuroSintetico()
        publicaciones = visibles(fuente.publicaciones())
        return render_template(
            "muro/feed.html",
            publicaciones=publicaciones,
            avatares={p.id: avatar(p.semilla_avatar) for p in publicaciones},
            pregunta=fuente.pregunta(),
            tipos=TIPOS,
            reacciones=REACCIONES,
            maximo=MAX_CARACTERES,
            api_publicar="/api/v1/muro/publicaciones",
            api_reaccionar="/api/v1/muro/publicaciones/ID/reacciones",
            api_reportar="/api/v1/muro/publicaciones/ID/reportes",
        )

    # Biblioteca sin sesión ni base: el primer módulo de ejemplo (tiene infografía) y el índice.
    @app.get("/_modulo")
    def modulo():
        from crianzapp.domain.content.modelo import Modulo
        from crianzapp.presentation.biblioteca import NOMBRES
        from crianzapp.sinteticos.contenido_ejemplo import MODULOS

        return render_template(
            "biblioteca/modulo.html", modulo=Modulo(*MODULOS[0]), nombres=NOMBRES, completados=frozenset()
        )

    @app.get("/_biblioteca")
    def biblioteca():
        from crianzapp.domain.content.modelo import ORDEN_PRINCIPIOS, Modulo
        from crianzapp.presentation.biblioteca import DESCRIPCIONES, NOMBRES
        from crianzapp.sinteticos.contenido_ejemplo import MODULOS

        modulos = [Modulo(*par) for par in MODULOS]
        por_principio = {p: [m for m in modulos if m.item.principio is p] for p in ORDEN_PRINCIPIOS}
        return render_template(
            "biblioteca/indice.html",
            por_principio=por_principio,
            descripciones=DESCRIPCIONES,
            nombres=NOMBRES,
            completados=frozenset({modulos[0].item.id}),
        )

    http = make_server("127.0.0.1", 0, app, threaded=True)
    hilo = threading.Thread(target=http.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()


@pytest.fixture(scope="session")
def navegador():
    if not _chromium_disponible():
        motivo = "Chromium de Playwright no está instalado (python -m playwright install chromium)"
        if os.environ.get("CRIANZAPP_EXIGIR_E2E") == "1":
            pytest.fail(motivo + " y CRIANZAPP_EXIGIR_E2E=1 lo exige")
        pytest.skip(motivo)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        chromium = p.chromium.launch()
        yield chromium
        chromium.close()


def correr_axe(pagina) -> list[dict]:
    """Ejecuta axe-core con las reglas de WCAG 2.0, 2.1 y 2.2 nivel A y AA; devuelve las violaciones.

    axe se carga con evaluate (protocolo del navegador), no con un <script> en la
    página: la CSP real bloquearía un script en línea, y no se debilita para probar.
    """
    pagina.evaluate(AXE.read_text(encoding="utf-8"))
    resultado = pagina.evaluate(
        """() => axe.run(document, {
            runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']},
            resultTypes: ['violations'],
        })"""
    )
    return resultado["violations"]


def describir(violaciones: list[dict]) -> str:
    lineas = []
    for v in violaciones:
        nodos = "; ".join(n["target"][0] if n["target"] else "?" for n in v["nodes"][:3])
        lineas.append(f"{v['id']} ({v['impact']}): {v['help']} → {nodos}")
    return "\n".join(lineas)
