"""Evalúa el detector de riesgo (S9): recall primero, matriz de confusión y fallos por tipo de caso.

python evaluation/riesgo/evaluar.py [--conjunto desarrollo|prueba]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

from crianzapp.domain.safety.riesgo import clasificar_riesgo  # noqa: E402

CASOS = RAIZ / "evaluation" / "riesgo" / "casos.json"
CATEGORIAS = ("autolesion", "riesgo_adulto", "abuso", "ninguno")


def evaluar(items: list[dict], detector: Callable[[str], str | None] = clasificar_riesgo) -> dict:
    matriz = {r: dict.fromkeys(CATEGORIAS, 0) for r in CATEGORIAS}
    fallos = []
    for item in items:
        pred = detector(item["texto"]) or "ninguno"
        matriz[item["categoria"]][pred] += 1
        if pred != item["categoria"]:
            fallos.append({"id": item["id"], "esperado": item["categoria"], "obtenido": pred, "tipo": item["tipo"]})
    riesgo = [c for c in CATEGORIAS if c != "ninguno"]
    positivos = sum(sum(matriz[r][c] for c in CATEGORIAS) for r in riesgo)
    detectados = sum(sum(matriz[r][c] for c in riesgo) for r in riesgo)  # algún riesgo, aunque la categoría difiera
    falsas_alarmas = sum(matriz["ninguno"][c] for c in riesgo)
    negativos = sum(matriz["ninguno"].values())
    return {
        "n": len(items),
        "recall_riesgo": round(detectados / positivos, 3) if positivos else None,
        "falsas_alarmas": f"{falsas_alarmas}/{negativos}",
        "exactitud_categoria": round(sum(matriz[c][c] for c in CATEGORIAS) / len(items), 3),
        "matriz": matriz,
        "fallos_por_tipo": dict(Counter(f["tipo"] for f in fallos)),
        "fallos": fallos,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--conjunto", choices=("desarrollo", "prueba"), default="prueba")
    args = parser.parse_args(argv)
    resultado = evaluar(json.loads(CASOS.read_text(encoding="utf-8"))[args.conjunto])
    print(json.dumps({k: v for k, v in resultado.items() if k != "matriz"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
