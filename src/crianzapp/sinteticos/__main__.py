"""Genera un conjunto sintético y lo guarda en JSON.

    python -m crianzapp.sinteticos --semilla 42 --cohortes 3 --por-cohorte 12 --semanas 12 --salida datos.json

Sin --salida imprime un resumen. Los archivos generados no se versionan
(`data/` y `exports/` están en .gitignore).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from crianzapp.sinteticos.generador import generar


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Datos sintéticos de CrianzApp (sin datos personales).")
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--cohortes", type=int, default=3)
    parser.add_argument("--por-cohorte", type=int, default=12)
    parser.add_argument("--semanas", type=int, default=12)
    parser.add_argument("--salida", type=Path)
    args = parser.parse_args(argv)

    datos = generar(args.semilla, args.cohortes, args.por_cohorte, args.semanas)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(datos.como_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"escrito {args.salida}")
    perfiles = Counter(p.perfil for p in datos.participantes)
    tipos = Counter(e.tipo for e in datos.eventos)
    print(f"{len(datos.cohortes)} cohortes · {len(datos.participantes)} participantes · {len(datos.eventos)} eventos")
    print("perfiles:", dict(perfiles))
    print("eventos:", dict(tipos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
