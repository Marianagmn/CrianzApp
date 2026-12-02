"""Evalúa el clasificador de principios con validación cruzada estratificada (S7, RC-22.1).

    python evaluation/clasificador/evaluar.py                 # centroides, sin red
    GROQ_API_KEY=... python evaluation/clasificador/evaluar.py --llm   # además, zero-shot con Groq

Escribe evaluation/results/clasificador-principios.json con macro-F1, F1 por
clase y matriz de confusión. Las cifras se copian a docs/ia/clasificador-principios.md.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

from crianzapp.infrastructure.knowledge.clasificador_principios import (  # noqa: E402
    PRINCIPIOS,
    RUTA_DATOS,
    ClasificadorCentroides,
    ClasificadorLLM,
)

SIN_ETIQUETA = "sin_etiqueta"


def metricas(reales: Sequence[str], predichas: Sequence[str | None]) -> dict:
    etiquetas = [*PRINCIPIOS, SIN_ETIQUETA]
    matriz = {r: dict.fromkeys(etiquetas, 0) for r in PRINCIPIOS}
    for real, pred in zip(reales, predichas, strict=True):
        matriz[real][pred or SIN_ETIQUETA] += 1
    f1 = {}
    for p in PRINCIPIOS:
        tp = matriz[p][p]
        fp = sum(matriz[r][p] for r in PRINCIPIOS if r != p)
        fn = sum(matriz[p][e] for e in etiquetas if e != p)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1[p] = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    exactitud = sum(matriz[p][p] for p in PRINCIPIOS) / len(reales)
    return {
        "macro_f1": round(sum(f1.values()) / 3, 3),
        "f1": {k: round(v, 3) for k, v in f1.items()},
        "exactitud": round(exactitud, 3),
        "matriz": matriz,
        "n": len(reales),
    }


def validacion_cruzada(items: list[dict], k: int = 5, semilla: int = 7) -> dict:
    """k pliegues estratificados: cada pliegue tiene la misma proporción de principios."""
    azar = random.Random(semilla)  # noqa: S311  # nosec B311 - solo baraja para evaluar
    pliegues: list[list[dict]] = [[] for _ in range(k)]
    for p in PRINCIPIOS:
        grupo = [i for i in items if i["principio"] == p]
        azar.shuffle(grupo)
        for indice, item in enumerate(grupo):
            pliegues[indice % k].append(item)
    reales, predichas = [], []
    for indice, prueba in enumerate(pliegues):
        entrenamiento = [i for j, pl in enumerate(pliegues) if j != indice for i in pl]
        modelo = ClasificadorCentroides([(i["pregunta"], i["principio"]) for i in entrenamiento])
        for item in prueba:
            reales.append(item["principio"])
            predichas.append(modelo.clasificar(item["pregunta"]))
    return metricas(reales, predichas)


def evaluar_todo(items: list[dict], clasificar: Callable[[str], str | None]) -> dict:
    return metricas([i["principio"] for i in items], [clasificar(i["pregunta"]) for i in items])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true")
    parser.add_argument("--salida", type=Path, default=RAIZ / "evaluation" / "results" / "clasificador-principios.json")
    args = parser.parse_args(argv)
    items = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))["items"]
    resultado = {"centroides_cv5": validacion_cruzada(items)}
    if args.llm:
        from crianzapp.infrastructure.llm.groq import ClienteGroq

        clave = os.environ.get("GROQ_API_KEY")
        if not clave:
            raise SystemExit("Falta GROQ_API_KEY: no se reporta el zero-shot (regla 1 de evaluation/README.md).")
        resultado["llm_zero_shot"] = evaluar_todo(items, ClasificadorLLM(ClienteGroq(clave)).clasificar)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: {"macro_f1": v["macro_f1"], "exactitud": v["exactitud"]} for k, v in resultado.items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
