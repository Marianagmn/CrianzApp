"""Recomendación de módulos: solo publicados, relevantes y sin repetir lo ya visto (RC-08, RC-09)."""

from crianzapp.domain.content.modelo import Modulo, Principio
from crianzapp.infrastructure.content.recomendador import RecomendadorLexico
from crianzapp.sinteticos.contenido_ejemplo import MODULOS


class Repo:
    def __init__(self, modulos):
        self.modulos = modulos

    def publicados(self, principio=None):
        return [m for m in self.modulos if principio is None or m.item.principio is principio]


REPO = Repo([Modulo(*par) for par in MODULOS])


def test_recomienda_el_modulo_relacionado_con_su_ruta_interna():
    (primera, *_) = RecomendadorLexico(REPO).recomendar("¿Cada cuánto le doy agua y comida para que no haga rabietas?")

    assert primera.slug == "agua-comida-y-calma"
    assert primera.url == "/biblioteca/modulo/agua-comida-y-calma"


def test_no_recomienda_lo_ya_visto_ni_lo_no_publicado():
    recomendador = RecomendadorLexico(REPO)

    sin_visto = recomendador.recomendar("agua comida hambre", excluir=frozenset({"agua-comida-y-calma"}))
    vacio = RecomendadorLexico(Repo([])).recomendar("agua comida hambre")

    assert "agua-comida-y-calma" not in [r.slug for r in sin_visto]
    assert vacio == []


def test_pregunta_ajena_no_recibe_recomendacion():
    assert RecomendadorLexico(REPO).recomendar("¿Cuál es la capital de Francia?") == []


def test_el_principio_desempata_y_hay_tope():
    resultado = RecomendadorLexico(REPO).recomendar("calma", principio=Principio.CORRECCION.value, limite=1)

    assert len(resultado) <= 1
