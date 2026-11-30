"""El backlog como código es coherente antes de tocar GitHub."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sincronizar_backlog", RAIZ / "scripts" / "github" / "sincronizar_backlog.py"
)
sb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sb)

ETIQUETAS = {e["nombre"] for e in sb.cargar("etiquetas.json")["etiquetas"]}
HITOS = sb.cargar("hitos.json")["hitos"]
REQUISITOS = sb.cargar("requisitos.json")["requisitos"]


def test_etiquetas_de_las_plantillas_de_issue_existen():
    for plantilla in (RAIZ / ".github" / "ISSUE_TEMPLATE").glob("*.md"):
        cabecera = plantilla.read_text(encoding="utf-8").split("---")[1]
        usadas = json.loads(re.search(r"labels:\s*(\[.*\])", cabecera).group(1))
        assert set(usadas) <= ETIQUETAS, plantilla.name


def test_colores_de_etiqueta_son_hex_de_seis_digitos():
    for e in sb.cargar("etiquetas.json")["etiquetas"]:
        assert re.fullmatch(r"[0-9A-F]{6}", e["color"]), e["nombre"]


def test_hay_un_hito_por_semana_en_orden():
    assert [h["titulo"].split(" ·")[0] for h in HITOS] == [f"S{i}" for i in range(1, 17)]
    fechas = [h["vence"] for h in HITOS]
    assert fechas == sorted(fechas)


def test_estan_rc_01_a_rc_23_en_orden_y_sin_repetir():
    # Mariana cargó RC-01..RC-12 y Julián RC-13..RC-23 (plan, S1).
    assert [rc["id"] for rc in REQUISITOS] == [f"RC-{i:02d}" for i in range(1, 24)]


@pytest.mark.parametrize("rc", REQUISITOS, ids=lambda rc: rc["id"])
def test_cada_requisito_usa_etiquetas_existentes(rc):
    assert set(sb.etiquetas_issue(rc)) <= ETIQUETAS


@pytest.mark.parametrize("rc", REQUISITOS, ids=lambda rc: rc["id"])
def test_cuerpo_sigue_la_plantilla(rc):
    cuerpo = sb.cuerpo_issue(rc)

    for seccion in ("## Historia", "## Criterio de aceptación", "## Capas", "## Depende de", "## Pruebas esperadas"):
        assert seccion in cuerpo
    for palabra in ("**Given**", "**When**", "**Then**"):
        assert palabra in cuerpo


def test_ningun_requisito_que_espera_a_la_investigadora_esta_ready():
    for rc in REQUISITOS:
        menciona_tipo_a = any("tipo A" in d for d in rc["depende"])
        if menciona_tipo_a:
            assert rc["estado"] == "needs-client", rc["id"]


def test_simulacion_no_usa_red_ni_token(monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    def sin_red(*_args, **_kwargs):
        raise AssertionError("la simulación no debe llamar a la red")

    # El script sale a la red solo por _ABRIDOR (ver test_solicitudes.py); se cierra esa puerta.
    monkeypatch.setattr(sb._ABRIDOR, "open", sin_red)

    assert sb.main([]) == 0
    salida = capsys.readouterr().out
    assert "crear issue: [RC-01]" in salida
    assert f"{len(ETIQUETAS) + len(HITOS) + len(REQUISITOS)} acciones" in salida


def test_aplicar_sin_token_falla_limpio(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    assert sb.main(["--aplicar"]) == 2



def test_solo_los_modulos_de_adr_008_llevan_la_etiqueta_fase_4():
    con_fase_4 = {rc["id"] for rc in REQUISITOS if "fase:4" in sb.etiquetas_issue(rc)}

    assert con_fase_4 == {"RC-13", "RC-16", "RC-17", "RC-18"}
