"""Clasificador de principio TBRI por turno (S7, RC-22.1).

Dos implementaciones del puerto `ClasificadorPrincipio`:

- `ClasificadorCentroides`: TF-IDF sobre raíces y un centroide por principio,
  entrenado con preguntas etiquetadas. Sin red y determinista; es el que usa la app.
- `ClasificadorLLM`: zero-shot con el LLM (una palabra de salida). Se evalúa
  contra el anterior; la corrida real necesita la clave de Groq.

Solo se guarda la etiqueta, nunca el texto (RC-22.1, ADR-005).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from crianzapp.infrastructure.knowledge.vectores import centroide, coseno, idf, tokenizar, vector

PRINCIPIOS = ("conexion", "empoderamiento", "correccion")
CONFIANZA_MINIMA = 0.05  # similitud máxima por debajo de la cual no se etiqueta (None)
RUTA_DATOS = Path(__file__).resolve().parents[2] / "recursos" / "clasificador" / "preguntas_principios.json"
# Términos semilla tomados del criterio de etiquetado (docs/ia/clasificador-principios.md §2).
# Se suman como ejemplos con peso 3: subieron la macro-F1 de 0,615 a 0,781 en validación cruzada.
SEMILLAS = {
    "conexion": "vínculo conexión jugar juego afecto abrazo cariño mirar ojos escuchar confianza presente atención "
    "tiempo calidad reparar perdón quiero amor tímido seguro cercanía",
    "empoderamiento": "hambre comer comida refrigerio agua sed dormir sueño cansado descanso ruido rutina horario "
    "transición cambio avisar preparar moverse saltar pantalla sensorial entorno",
    "correccion": "pegar morder gritar grosería límites obedecer desafiar opciones consecuencias castigo corregir "
    "pataleta rabieta empujar mentir compartir volver intentar respeto comportamiento",
}
PESO_SEMILLAS = 3


class ClasificadorCentroides:
    def __init__(self, ejemplos: Sequence[tuple[str, str]], semillas: bool = True) -> None:
        if semillas:
            ejemplos = [*ejemplos, *[(texto, p) for p, texto in SEMILLAS.items()] * PESO_SEMILLAS]
        if {p for _, p in ejemplos} != set(PRINCIPIOS):
            raise ValueError("Se necesitan ejemplos de los tres principios.")
        documentos = [tokenizar(texto) for texto, _ in ejemplos]
        self._pesos = idf(documentos)
        self._centroides = {
            principio: centroide(
                [vector(doc, self._pesos) for doc, (_, p) in zip(documentos, ejemplos, strict=True) if p == principio]
            )
            for principio in PRINCIPIOS
        }

    @classmethod
    def desde_archivo(cls, ruta: Path = RUTA_DATOS) -> ClasificadorCentroides:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        return cls([(item["pregunta"], item["principio"]) for item in datos["items"]])

    def puntajes(self, texto: str) -> dict[str, float]:
        consulta = vector(tokenizar(texto), self._pesos)
        return {p: coseno(consulta, c) for p, c in self._centroides.items()}

    def clasificar(self, texto: str) -> str | None:
        puntajes = self.puntajes(texto)
        mejor = max(PRINCIPIOS, key=lambda p: (puntajes[p], -PRINCIPIOS.index(p)))
        return mejor if puntajes[mejor] >= CONFIANZA_MINIMA else None


PROMPT_ZERO_SHOT = """Clasifica la pregunta de un cuidador en UNO de los tres principios de TBRI:
- conexion: vínculo, atención, juego, afecto, confianza, reparar la relación.
- empoderamiento: necesidades del cuerpo (hambre, sed, sueño, sensorial), entorno, rutinas y transiciones.
- correccion: responder a un comportamiento difícil, límites, opciones, volver a intentarlo, consecuencias.
Si la pregunta mezcla varios, elige el que pide ayuda de forma más directa.
Responde solo con una palabra: conexion, empoderamiento o correccion."""


class ClasificadorLLM:
    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def clasificar(self, texto: str) -> str | None:
        respuesta = self.llm.completar(
            [{"role": "system", "content": PROMPT_ZERO_SHOT}, {"role": "user", "content": texto}],
            tools=None,
            forzar_json=False,
        )
        salida = (respuesta.choices[0].message.content or "").strip().lower()
        salida = salida.replace("ó", "o").replace("í", "i").strip(".,;: \n")
        return salida if salida in PRINCIPIOS else None
