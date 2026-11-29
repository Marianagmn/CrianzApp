"""Cada issue del backlog se puede rastrear a los documentos de los que sale.

Fuentes: los requisitos de la investigadora (01), los supuestos (02), la
especificación funcional (RF) y ADR-008 (fase 4). Si uno de esos documentos
cambia, estas pruebas dicen qué issue quedó desalineado.
"""

import importlib.util
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sincronizar_backlog_trazabilidad", RAIZ / "scripts" / "github" / "sincronizar_backlog.py"
)
sb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sb)

REQUISITOS = sb.cargar("requisitos.json")["requisitos"]
IDS = {rc["id"] for rc in REQUISITOS}
DOCS = RAIZ / "docs"
CLIENTE = (DOCS / "requisitos" / "01-requisitos-cliente.md").read_text(encoding="utf-8")
SUPUESTOS = (DOCS / "requisitos" / "02-supuestos-y-pendientes.md").read_text(encoding="utf-8")
ESPECIFICACION = (DOCS / "arquitectura" / "02-especificacion-funcional.md").read_text(encoding="utf-8")
ADR_008 = (DOCS / "arquitectura" / "adr" / "ADR-008-alcance-ampliado-por-cliente.md").read_text(encoding="utf-8")

# | SUP-05 | A | Caracterización mínima | ...
TIPO_SUPUESTO = dict(re.findall(r"^\| (SUP-\d{2}) \| ([AE]) \|", SUPUESTOS, flags=re.M))
# Tabla §2: | RC-01 | Lo que pidió | RF-06 | S2 | Notas |. Las de §3 tienen otras columnas.
_FILAS_RC = (re.split(r"\s*\|\s*", m.strip("| ")) for m in re.findall(r"^\| RC-\d{2} \|.*$", CLIENTE, re.M))
SEMANAS_CLIENTE = {fila[0]: fila[3] for fila in _FILAS_RC if len(fila) == 5 and fila[3].startswith("S")}


def _semanas(texto: str) -> set[int]:
    """«S3–S4» → {3, 4}; «S2, S6» → {2, 6}."""
    semanas: set[int] = set()
    for inicio, fin in re.findall(r"S(\d+)(?:\s*[–-]\s*S(\d+))?", texto):
        semanas.update(range(int(inicio), int(fin or inicio) + 1))
    return semanas


def test_los_supuestos_se_leen_de_la_matriz():
    assert len(TIPO_SUPUESTO) >= 20
    assert TIPO_SUPUESTO["SUP-19"] == "A"


def test_cada_rc_de_la_investigadora_tiene_su_issue_y_viceversa():
    en_el_documento = set(re.findall(r"\bRC-\d{2}\b", CLIENTE))

    assert en_el_documento == IDS


@pytest.mark.parametrize("rc", REQUISITOS, ids=lambda rc: rc["id"])
def test_los_rf_citados_existen_en_la_especificacion(rc):
    citados = re.findall(r"RF-\d{2}", rc["rf"])

    assert citados, "cada requisito apunta al menos a un RF"
    for rf in citados:
        assert rf in ESPECIFICACION, rf


@pytest.mark.parametrize("rc", REQUISITOS, ids=lambda rc: rc["id"])
def test_la_semana_existe_y_coincide_con_el_documento_de_la_investigadora(rc):
    assert 1 <= rc["semana"] <= 16
    if rc["id"] in SEMANAS_CLIENTE:
        assert rc["semana"] in _semanas(SEMANAS_CLIENTE[rc["id"]]), SEMANAS_CLIENTE[rc["id"]]


@pytest.mark.parametrize("rc", REQUISITOS, ids=lambda rc: rc["id"])
def test_quien_lidera_es_un_integrante(rc):
    assert rc["lidera"] in sb.RESPONSABLES


@pytest.mark.parametrize("rc", REQUISITOS, ids=lambda rc: rc["id"])
def test_los_supuestos_citados_existen_y_su_tipo_es_el_de_la_matriz(rc):
    for dependencia in rc["depende"]:
        for sup in re.findall(r"SUP-\d{2}", dependencia):
            assert sup in TIPO_SUPUESTO, sup
            tipo = re.search(r"tipo ([AE])\b", dependencia)
            if tipo:
                assert tipo.group(1) == TIPO_SUPUESTO[sup], f"{rc['id']}: {dependencia}"


@pytest.mark.parametrize("rc", REQUISITOS, ids=lambda rc: rc["id"])
def test_las_dependencias_entre_requisitos_existen(rc):
    for dependencia in rc["depende"]:
        # RC-19.4 es una variable de RC-19, no otro requisito.
        for otro in re.findall(r"\bRC-\d{2}\b(?!\.\d)", dependencia):
            assert otro in IDS, otro
            assert otro != rc["id"], "un requisito no depende de sí mismo"


def test_los_modulos_de_la_fase_4_dependen_de_adr_008():
    linea = re.search(r"Requisitos relacionadas:\*\*(.*)", ADR_008).group(1)
    fase_4 = set(re.findall(r"RC-\d{2}", linea))

    assert fase_4 == {"RC-13", "RC-16", "RC-17", "RC-18"}
    for rc in REQUISITOS:
        if rc["id"] in fase_4:
            assert any("ADR-008" in d for d in rc["depende"]), rc["id"]
            assert 11 <= rc["semana"] <= 13, rc["id"]
