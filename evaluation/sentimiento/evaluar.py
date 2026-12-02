"""Evalúa el clasificador de sentimiento del micro-feedback (S10, RC-21.5).

python evaluation/sentimiento/evaluar.py [--conjunto desarrollo|prueba]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

from crianzapp.infrastructure.knowledge.sentimiento import clasificar  # noqa: E402

CASOS = RAIZ / "evaluation" / "sentimiento" / "casos.json"
CLASES = ("positivo", "neutral", "negativo")


def evaluar(items: list[dict]) -> dict:
    matriz = {r: dict.fromkeys(CLASES, 0) for r in CLASES}
    for item in items:
        matriz[item["sentimiento"]][clasificar(item["texto"])] += 1
    f1 = {}
    for c in CLASES:
        tp = matriz[c][c]
        fp = sum(matriz[r][c] for r in CLASES if r != c)
        fn = sum(matriz[c][p] for p in CLASES if p != c)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1[c] = round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0
    return {"n": len(items), "macro_f1": round(sum(f1.values()) / 3, 3), "f1": f1, "matriz": matriz}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--conjunto", choices=("desarrollo", "prueba"), default="prueba")
    args = parser.parse_args(argv)
    print(json.dumps(evaluar(json.loads(CASOS.read_text(encoding="utf-8"))[args.conjunto]), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
