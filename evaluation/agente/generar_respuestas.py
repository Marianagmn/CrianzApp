"""Paso 1 de la re-medición (S6): corre el agente de CrianzApp sobre el golden set.

Escribe un JSONL con el formato que puntúa Ragas (`user_input`, `response`,
`retrieved_contexts`, `reference`) y el costo por pregunta (llamadas, tokens,
latencia). No importa Ragas ni langchain: el puntaje (paso 2) se corre en el
entorno de evaluación aparte (evaluation/README.md, regla 4).

    GROQ_API_KEY=... CRIANZAPP_CORPUS_DIR=... CRIANZAPP_INDICE_DIR=... \\
      python evaluation/agente/generar_respuestas.py --salida evaluation/results/agente-s6.jsonl

Solo indexa lo aprobado en registro.json (M3). Sin la clave o el corpus, falla
con un mensaje claro: nunca se inventan métricas (regla 1).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[2]
GOLDEN = RAIZ / "evaluation" / "golden_set" / "preguntas_avance3.json"


def filas(agente: Any, preguntas: Iterable[dict[str, str]], pausa: float = 0.0) -> Iterable[dict[str, Any]]:
    for numero, item in enumerate(preguntas, start=1):
        inicio = time.perf_counter()
        resultado = agente.responder(item["question"])
        yield {
            "id": numero,
            "user_input": item["question"],
            "response": resultado["answer"],
            "retrieved_contexts": resultado["contexts"],
            "reference": item["ground_truth"],
            "mode": resultado["mode"],
            "citadas": [f["fuente"] for f in resultado["sources"] if f.get("citada")],
            "llm_calls": resultado["llm_calls"],
            "tokens": resultado["tokens"],
            "latencia_ms": round((time.perf_counter() - inicio) * 1000),
        }
        if pausa:
            time.sleep(pausa)  # margen para el límite por minuto de Groq


def escribir(destino: Path, registros: Iterable[dict[str, Any]], al_escribir: Callable[[dict], None] = print) -> int:
    destino.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with destino.open("w", encoding="utf-8") as salida:
        for registro in registros:
            salida.write(json.dumps(registro, ensure_ascii=False) + "\n")
            salida.flush()  # si la cuota corta la corrida, queda lo medido
            total += 1
            al_escribir({k: registro[k] for k in ("id", "mode", "citadas", "tokens")})
    return total


def _agente_real() -> Any:
    sys.path.insert(0, str(RAIZ / "src"))
    from crianzapp.application.assistant.agente.agente import AgenteCrianza
    from crianzapp.infrastructure.knowledge.registro import reconstruir
    from crianzapp.infrastructure.llm.groq import ClienteGroq
    from crianzapp.infrastructure.web.tavily import BuscadorTavily

    faltan = [v for v in ("GROQ_API_KEY", "CRIANZAPP_CORPUS_DIR") if not os.environ.get(v)]
    if faltan:
        raise SystemExit(f"Faltan variables: {', '.join(faltan)}. No se genera nada (regla 1).")
    indice = os.environ.get("CRIANZAPP_INDICE_DIR")
    base, manifiesto = reconstruir(Path(os.environ["CRIANZAPP_CORPUS_DIR"]), Path(indice) if indice else None)
    print(f"Índice {manifiesto['huella'][:12]} con {len(manifiesto['documentos'])} documentos aprobados.")
    tavily = os.environ.get("TAVILY_API_KEY")
    return AgenteCrianza(base, ClienteGroq(os.environ["GROQ_API_KEY"]), BuscadorTavily(tavily) if tavily else None)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--pausa", type=float, default=4.0, help="Segundos entre preguntas (cuota de Groq).")
    args = parser.parse_args(argv)
    preguntas = json.loads(GOLDEN.read_text(encoding="utf-8"))
    total = escribir(args.salida, filas(_agente_real(), preguntas, args.pausa))
    print(f"{total}/{len(preguntas)} preguntas en {args.salida}")
    return 0 if total == len(preguntas) else 1


if __name__ == "__main__":
    raise SystemExit(main())
