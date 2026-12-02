"""Análisis de la prueba de usabilidad (S15): SUS por persona, promedio con IC 95 %, éxito por tarea y tiempos.

Entrada: un CSV por sesión con una fila por participante (seudónimo U01…), sin nombres:

    participante,s01,…,s10,t1_exito,t1_seg,t2_exito,t2_seg,…

- s01…s10: respuestas SUS de 1 a 5 (Brooke).
- tK_exito: 1 = completó sin ayuda, 0.5 = con ayuda, 0 = no completó.
- tK_seg: segundos hasta completar (vacío si no completó).

    python evaluation/usabilidad/analizar.py datos/usabilidad.csv

Los datos reales no se versionan (`data/` está en .gitignore). El ejemplo inventado que usan las pruebas
está en `tests/instrumentos/fixtures/usabilidad_ejemplo.csv` (no proviene de ninguna persona).
"""

from __future__ import annotations

import csv
import math
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

from crianzapp.domain.instruments.escalas import puntuar  # noqa: E402
from crianzapp.infrastructure.instrumentos import cargar  # noqa: E402

# Bangor, Kortum y Miller (2009): adjetivos asociados al puntaje SUS.
ADJETIVOS = ((85.0, "Excelente"), (72.6, "Buena"), (52.0, "Aceptable"), (0.0, "Pobre"))
T_95 = {2: 12.71, 3: 4.30, 4: 3.18, 5: 2.78, 6: 2.57, 7: 2.45, 8: 2.36, 9: 2.31, 10: 2.26}


def adjetivo(puntaje: float) -> str:
    return next(nombre for umbral, nombre in ADJETIVOS if puntaje >= umbral)


def analizar(filas: list[dict[str, str]]) -> dict:
    sus = cargar("sus")
    puntajes = {
        f["participante"]: puntuar(sus, {f"s{i:02d}": int(f[f"s{i:02d}"]) for i in range(1, 11)}).total for f in filas
    }
    valores = list(puntajes.values())
    media = statistics.mean(valores)
    n = len(valores)
    ic = None
    if n >= 2:
        margen = T_95.get(n, 1.96) * statistics.stdev(valores) / math.sqrt(n)
        ic = (round(media - margen, 1), round(media + margen, 1))
    tareas = sorted({k.split("_")[0] for k in filas[0] if k.startswith("t") and k.endswith("_exito")})
    por_tarea = {}
    for tarea in tareas:
        exitos = [float(f[f"{tarea}_exito"]) for f in filas]
        tiempos = [float(f[f"{tarea}_seg"]) for f in filas if f.get(f"{tarea}_seg")]
        por_tarea[tarea] = {
            "exito_sin_ayuda": round(sum(e == 1 for e in exitos) / n, 2),
            "exito_total": round(sum(e > 0 for e in exitos) / n, 2),
            "mediana_seg": statistics.median(tiempos) if tiempos else None,
        }
    return {
        "n": n,
        "sus_por_participante": puntajes,
        "sus_media": round(media, 1),
        "sus_ic95": ic,
        "adjetivo": adjetivo(media),
        "sobre_promedio_68": media > 68,
        "tareas": por_tarea,
    }


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        raise SystemExit("Uso: python evaluation/usabilidad/analizar.py <archivo.csv>")
    with Path(argv[0]).open(encoding="utf-8") as entrada:
        filas = list(csv.DictReader(entrada))
    import json

    print(json.dumps(analizar(filas), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
