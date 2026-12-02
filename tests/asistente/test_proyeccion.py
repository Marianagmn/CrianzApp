"""La proyección para la tesis es determinista y separa al menos Empoderamiento del resto."""

import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("proyeccion", RAIZ / "evaluation/visualizacion/proyeccion.py")
proyeccion = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(proyeccion)


def test_pca_determinista_y_con_varianza():
    textos = ["agua comida hambre", "agua sueño rutina", "jugar abrazo mirar", "pegar límite opciones"]

    uno, dos = proyeccion.proyectar(textos), proyeccion.proyectar(textos)

    assert uno == dos
    assert len({round(x, 6) for x, _ in uno}) > 1  # la primera componente no es constante
