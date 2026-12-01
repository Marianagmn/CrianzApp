"""El generador es reproducible, no produce datos personales y tiene la forma de un estudio real."""

import json
import re
from collections import Counter, defaultdict
from dataclasses import fields
from datetime import timedelta

import pytest

from crianzapp.sinteticos.__main__ import main
from crianzapp.sinteticos.generador import (
    RANGOS_EDAD_CUIDADOR,
    RANGOS_EDAD_NINO,
    TIPOS_EVENTO,
    Participante,
    generar,
)


@pytest.fixture(scope="module")
def datos():
    return generar(semilla=7, cohortes=3, por_cohorte=20, semanas=12)


def test_misma_semilla_mismos_datos_y_otra_semilla_otros():
    assert generar(semilla=1).como_dict() == generar(semilla=1).como_dict()
    assert generar(semilla=1).como_dict() != generar(semilla=2).como_dict()


def test_sin_campos_ni_valores_de_identificacion_personal(datos):
    campos = {f.name for f in fields(Participante)}
    prohibidos = {"nombre", "correo", "email", "telefono", "documento", "direccion", "fecha_nacimiento"}
    assert not campos & prohibidos

    texto = json.dumps(datos.como_dict(), ensure_ascii=False)
    assert not re.search(r"[\w.+-]+@[\w-]+\.\w+", texto)  # correos
    assert not re.search(r"\b3\d{9}\b", texto)  # celulares colombianos
    assert all(re.fullmatch(r"P-\d{4}", p.participant_id) for p in datos.participantes)


def test_caracterizacion_usa_solo_rangos(datos):
    for p in datos.participantes:
        assert p.rango_edad_cuidador in RANGOS_EDAD_CUIDADOR
        assert p.rango_edad_nino in RANGOS_EDAD_NINO  # primera infancia, sin fecha exacta


def test_cada_participante_pertenece_a_una_cohorte_existente(datos):
    cohortes = {c.cohorte_id for c in datos.cohortes}
    assert {p.cohorte_id for p in datos.participantes} == cohortes
    assert len({p.participant_id for p in datos.participantes}) == len(datos.participantes)


def test_eventos_validos_y_dentro_del_periodo_de_su_cohorte(datos):
    cohorte_de = {p.participant_id: p.cohorte_id for p in datos.participantes}
    periodo = {c.cohorte_id: (c.inicio, c.inicio + timedelta(weeks=c.semanas + 1)) for c in datos.cohortes}
    for e in datos.eventos:
        assert e.tipo in TIPOS_EVENTO
        inicio, fin = periodo[cohorte_de[e.participant_id]]
        assert inicio <= e.momento.date() < fin
        if e.tipo == "checkin_respondido":
            assert 1 <= e.valor <= 5  # SUP-03


def test_un_checkin_al_iniciar_sesion_por_dia_como_maximo(datos):
    por_dia = Counter((e.participant_id, e.momento.date()) for e in datos.eventos if e.tipo == "checkin_enviado")
    assert max(por_dia.values()) == 1  # SUP-02


def test_una_asistencia_por_participante_y_sesion(datos):
    sesiones = {s.sesion_id: s.cohorte_id for s in datos.sesiones}
    cohorte_de = {p.participant_id: p.cohorte_id for p in datos.participantes}
    claves = [(a.sesion_id, a.participant_id) for a in datos.asistencias]
    assert len(claves) == len(set(claves)) == len(datos.participantes) * 12
    assert all(sesiones[s] == cohorte_de[p] for s, p in claves)


def _tasa_respuesta(datos):
    enviados, respondidos = defaultdict(int), defaultdict(int)
    perfil_de = {p.participant_id: p.perfil for p in datos.participantes}
    for e in datos.eventos:
        if e.tipo == "checkin_enviado":
            enviados[perfil_de[e.participant_id]] += 1
        elif e.tipo == "checkin_respondido":
            respondidos[perfil_de[e.participant_id]] += 1
    return {perfil: respondidos[perfil] / enviados[perfil] for perfil in enviados}


def test_perfiles_producen_adherencia_distinta(datos):
    tasa = _tasa_respuesta(datos)  # RC-19.1

    assert tasa["comprometido"] > tasa["irregular"]


def test_quien_abandona_queda_inactivo_mas_de_siete_dias(datos):
    ultimo = {}
    for e in datos.eventos:
        if e.tipo not in ("booster_enviado",):
            ultimo[e.participant_id] = max(ultimo.get(e.participant_id, e.momento), e.momento)
    fin = max(e.momento for e in datos.eventos)
    abandonos = [p.participant_id for p in datos.participantes if p.perfil == "abandono"]

    assert abandonos
    assert all(fin - ultimo[pid] > timedelta(days=7) for pid in abandonos if pid in ultimo)  # dispara SUP-04


def test_hay_estres_elevado_para_probar_el_escalamiento(datos):
    assert any(e.valor and e.valor >= 4 for e in datos.eventos)  # SUP-03


@pytest.mark.parametrize("argumento", [{"cohortes": 0}, {"por_cohorte": 0}, {"semanas": 0}])
def test_parametros_invalidos(argumento):
    with pytest.raises(ValueError):
        generar(**argumento)


def test_cli_escribe_json(tmp_path, capsys):
    salida = tmp_path / "datos.json"

    assert (
        main(["--semilla", "3", "--cohortes", "1", "--por-cohorte", "4", "--semanas", "2", "--salida", str(salida)])
        == 0
    )

    contenido = json.loads(salida.read_text(encoding="utf-8"))
    assert contenido["semilla"] == 3
    assert len(contenido["participantes"]) == 4
    assert "4 participantes" in capsys.readouterr().out
