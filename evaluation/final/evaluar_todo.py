"""Evaluación final de la IA sobre la versión integrada (S14).

Reúne en un solo JSON todo lo que se puede medir sin red y sin el corpus:
- casos de comportamiento del agente y pruebas de citas (LLM simulado);
- clasificador de principios (validación cruzada de 5 pliegues);
- detector de riesgo: Avance 3 (copia congelada) frente a v2, en desarrollo y prueba;
- sentimiento (solo regresión: la cifra sintética no es una estimación válida).

Lo que necesita la clave de Groq y el corpus (Ragas del agente con citas [Fuente N],
zero-shot del clasificador) se registra como «pendiente», nunca estimado.

    python evaluation/final/evaluar_todo.py
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))


def _modulo(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def comportamiento() -> dict:
    """Corre los 7 casos de comportamiento y las pruebas de citas con el LLM simulado."""
    salida = subprocess.run(  # nosec B603 - intérprete actual y rutas fijas
        [sys.executable, "-m", "pytest", "-q", "tests/asistente/test_agente.py", "tests/asistente/test_citas.py"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    resumen = salida.stdout.strip().splitlines()[-1] if salida.stdout.strip() else "sin salida"
    return {"resultado": resumen, "ok": salida.returncode == 0}


def main() -> int:
    casos_riesgo = json.loads((RAIZ / "evaluation/riesgo/casos.json").read_text(encoding="utf-8"))
    evaluar_riesgo = _modulo("evaluar_riesgo", RAIZ / "evaluation/riesgo/evaluar.py")
    avance3 = _modulo("detector_avance3", RAIZ / "evaluation/riesgo/detector_avance3.py")
    riesgo = {}
    for conjunto in ("desarrollo", "prueba"):
        for nombre, detector in (("avance3", avance3.clasificar_riesgo), ("v2", None)):
            r = (
                evaluar_riesgo.evaluar(casos_riesgo[conjunto], detector)
                if detector
                else evaluar_riesgo.evaluar(casos_riesgo[conjunto])
            )
            riesgo[f"{nombre}_{conjunto}"] = {
                k: r[k] for k in ("n", "recall_riesgo", "falsas_alarmas", "exactitud_categoria")
            }

    clasificador = _modulo("evaluar_principios", RAIZ / "evaluation/clasificador/evaluar.py")
    from crianzapp.infrastructure.knowledge.clasificador_principios import RUTA_DATOS

    items = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))["items"]
    cv = clasificador.validacion_cruzada(items)

    sentimiento = _modulo("evaluar_sentimiento", RAIZ / "evaluation/sentimiento/evaluar.py")
    casos_sent = json.loads((RAIZ / "evaluation/sentimiento/casos.json").read_text(encoding="utf-8"))

    resultado = {
        "fecha": datetime.now(UTC).isoformat(timespec="seconds"),
        "comportamiento_agente": comportamiento(),
        "riesgo": riesgo,
        "clasificador_principios_cv5": {k: cv[k] for k in ("macro_f1", "exactitud", "f1")},
        "sentimiento_regresion": {k: sentimiento.evaluar(casos_sent[k])["macro_f1"] for k in ("desarrollo", "prueba")},
        "pendiente_con_clave_y_corpus": [
            "Ragas del agente con citas [Fuente N] (faithfulness, answer_relevancy, context_precision, context_recall)",
            "Clasificador de principios zero-shot con LLM",
        ],
    }
    destino = RAIZ / "evaluation/results/evaluacion-final.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(resultado, ensure_ascii=False, indent=1))
    return 0 if resultado["comportamiento_agente"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
