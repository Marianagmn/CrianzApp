"""Agente de CrianzApp: el LLM decide cuándo y qué tool usar.

Migrado del Avance 3 (etapa M1). El modelo recibe las tools
(`application/assistant/herramientas.py`) y decide si las llama, en qué orden y
cuántas veces, hasta `MAX_ITERACIONES` idas y vueltas. La clasificación de
riesgo sigue siendo determinística (`domain/safety`).

Cambios respecto del Avance 3:
- El índice, el cliente LLM y el buscador web se inyectan (puertos): el agente
  no lee el entorno, no crea clientes y no conoce Groq ni Tavily.
- El registro por turno ya no escribe la pregunta en un JSONL: emite un
  `EventoTurno` solo con metadatos (ADR-005).
"""

from __future__ import annotations

import json
import logging
import re
import time
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from crianzapp.application.assistant.agente.ejemplos import construir_few_shot
from crianzapp.application.assistant.agente.prompt_sistema import AGENTE_SYSTEM_PROMPT
from crianzapp.application.assistant.contrato import limpiar_texto_modelo, validar_formato
from crianzapp.application.assistant.herramientas import (
    TOOLS_SCHEMA,
    buscar_en_base,
    buscar_en_web,
    generar_referencia_apa,
)
from crianzapp.application.assistant.puertos import BuscadorWeb, ClienteLLM, EventoTurno, IndiceConocimiento
from crianzapp.domain.safety.riesgo import clasificar_riesgo, mensaje_de_seguridad

LOGGER = logging.getLogger(__name__)
NOMBRES_TOOLS = frozenset(tool["function"]["name"] for tool in TOOLS_SCHEMA)

MAX_ITERACIONES = 4
MAX_TURNOS_HISTORIAL = 4

MENSAJE_SIN_EVIDENCIA = (
    "Mi especialidad es la crianza responsable y no encontré información "
    "suficiente en la guía ni en fuentes públicas confiables para responder "
    "esto con seguridad."
)
MENSAJE_SIN_LLM = (
    "El agente necesita un modelo con tool calling para decidir qué "
    "herramienta usar; no está configurado en este entorno."
)

AVISO_PROFESIONAL = "Esta orientación no reemplaza la atención de un profesional."
_PRINCIPIOS = (("conexion", "conexion"), ("empoderamiento", "empoderamiento"), ("correccion", "correccion"))

# Citas numeradas (S6): cada resultado de una tool recibe un número único en el
# turno y el modelo cita [Fuente N]. Corrige la regresión del Avance 3, en la que
# las citas libres (Fuente: doc, p.X) no se podían verificar contra el contexto.
_PATRON_CITA = re.compile(r"\[Fuente (\d{1,2})\]")


def citas(texto: str) -> list[int]:
    """Números citados en el texto, en orden y sin repetir."""
    vistos: list[int] = []
    for numero in (int(n) for n in _PATRON_CITA.findall(texto)):
        if numero not in vistos:
            vistos.append(numero)
    return vistos


def _numerar(resultados: list[dict[str, Any]], siguiente: int) -> list[dict[str, Any]]:
    return [{"fuente": siguiente + i, **r} for i, r in enumerate(resultados)]


class AgenteCrianza:
    """Loop de tool-calling con Groq sobre las tools de `src/tools.py`."""

    def __init__(
        self,
        base_conocimiento: IndiceConocimiento,
        llm: ClienteLLM | None,
        buscador_web: BuscadorWeb | None = None,
        registrar_evento: Callable[[EventoTurno], None] | None = None,
    ) -> None:
        self.base_conocimiento = base_conocimiento
        self.llm = llm
        self.buscador_web = buscador_web
        self._registrar_evento = registrar_evento or _registrar_en_log
        if llm is None:
            LOGGER.warning("Sin cliente LLM: el agente no puede decidir ni llamar tools.")

    def estado(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "llm_configured": self.llm is not None,
            "web_configured": self.buscador_web is not None,
        }

    # ------------------------------------------------------------------ flujo
    def responder(self, mensaje: str, historial: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]:
        tipo_riesgo = clasificar_riesgo(mensaje)
        if tipo_riesgo:
            # Se cuenta el turno de seguridad (RC-22.2) sin guardar el mensaje; solo la categoría.
            resultado = self._resultado(
                mensaje_de_seguridad(tipo_riesgo),
                [],
                [],
                "safety",
                "Por seguridad, esta situación requiere acompañamiento humano.",
                tool_calls=[],
                llamadas_llm=0,
            )
            resultado["risk_category"] = tipo_riesgo
            return resultado

        if self.llm is None:
            return self._resultado(
                MENSAJE_SIN_LLM, [], [], "no_llm", None, tool_calls=[], llamadas_llm=0, registrar=False
            )

        historial = [
            turno for turno in (historial or []) if isinstance(turno, dict) and isinstance(turno.get("content"), str)
        ][-MAX_TURNOS_HISTORIAL:]

        mensajes: list[dict[str, Any]] = [
            {"role": "system", "content": AGENTE_SYSTEM_PROMPT.strip()},
            *construir_few_shot(),
            *[{"role": t["role"], "content": t["content"]} for t in historial],
            {"role": "user", "content": mensaje},
        ]

        registro_tools: list[dict[str, Any]] = []
        fuentes: list[dict[str, Any]] = []  # numeradas en orden de llegada: [Fuente 1], [Fuente 2]…
        se_uso_base = False
        se_uso_apa = False
        llamadas_llm = 0
        tokens_totales = 0
        inicio = time.perf_counter()
        resultado_final: dict[str, Any] | None = None
        modo_correccion = False  # Groq no permite combinar tools+json_object:
        # la llamada normal lleva tools; una corrección de formato se hace
        # en una llamada aparte sin tools y con json_object forzado.

        for _ in range(MAX_ITERACIONES):
            llamadas_llm += 1
            try:
                completion = self._llamar_llm(mensajes, forzar_json=modo_correccion)
            except Exception:
                LOGGER.warning("Falló la llamada al modelo")
                break
            uso = completion.usage
            tokens_totales += getattr(uso, "total_tokens", 0) or 0
            mensaje_modelo = completion.choices[0].message

            if mensaje_modelo.tool_calls:
                mensajes.append(
                    {
                        "role": "assistant",
                        "content": mensaje_modelo.content,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                },
                            }
                            for tc in mensaje_modelo.tool_calls
                        ],
                    }
                )
                for tc in mensaje_modelo.tool_calls:
                    nombre = tc.function.name
                    try:
                        argumentos = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        argumentos = {}
                    resultado_tool = self._ejecutar_tool(nombre, argumentos, se_uso_base)
                    registro_tools.append({"tool": nombre, "argumentos": argumentos})
                    if nombre == "buscar_en_base":
                        se_uso_base = True
                        if isinstance(resultado_tool, list):
                            resultado_tool = _numerar(resultado_tool, len(fuentes) + 1)
                            fuentes.extend({**r, "origen": "base"} for r in resultado_tool)
                    elif nombre == "generar_referencia_apa":
                        se_uso_apa = True
                    elif nombre == "buscar_en_web":
                        if isinstance(resultado_tool, list):
                            validos = [r for r in resultado_tool if "error" not in r]
                            errores = [r for r in resultado_tool if "error" in r]
                            resultado_tool = [*_numerar(validos, len(fuentes) + 1), *errores]
                            fuentes.extend(
                                {**r, "origen": r.get("origen", "web")} for r in resultado_tool[: len(validos)]
                            )
                    mensajes.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": json.dumps(resultado_tool, ensure_ascii=False),
                        }
                    )
                continue

            contenido = mensaje_modelo.content or ""
            if not registro_tools and not contenido.lstrip().startswith("{"):
                # No se llamó ninguna tool y la respuesta no parece el JSON
                # del contrato (saludo/charla casual): se acepta como texto
                # plano, sin exigir el contrato. Si sí parece JSON (p. ej. el
                # modelo arma una abstención estructurada sin llamar tools,
                # como ante una instrucción maliciosa), igual se intenta
                # formatear abajo en vez de mostrar el JSON crudo.
                resultado_final = contenido.strip() or None
                break
            try:
                resultado_final = self._componer_respuesta(contenido, exigir_cita=not se_uso_apa, total=len(fuentes))
                break
            except (ValueError, KeyError, TypeError) as error:
                LOGGER.warning("Respuesta final fuera del contrato")
                if not registro_tools:
                    # Sin tools de por medio no hay nada que corregir con
                    # otra llamada (no hay evidencia ni citas que pedir):
                    # se muestra el texto tal cual en vez de reintentar.
                    resultado_final = contenido.strip() or None
                    break
                mensajes.append({"role": "assistant", "content": contenido})
                mensajes.append(
                    {
                        "role": "user",
                        "content": (
                            f"Tu respuesta no cumplió el formato ({error}). "
                            "Devuelve únicamente el JSON corregido, con las "
                            "mismas claves y citas [Fuente N] con números "
                            "que existan en los resultados de las tools."
                        ),
                    }
                )
                modo_correccion = True

        latencia_ms = (time.perf_counter() - inicio) * 1000

        if resultado_final is None:
            return self._resultado(
                MENSAJE_SIN_EVIDENCIA,
                [],
                [],
                "no_evidence",
                "No se pudo completar una respuesta válida con las tools disponibles.",
                tool_calls=registro_tools,
                llamadas_llm=llamadas_llm,
                tokens=tokens_totales,
                latencia_ms=latencia_ms,
            )

        citadas = set(citas(resultado_final))
        return self._resultado(
            resultado_final,
            [{**f, "citada": f["fuente"] in citadas} for f in fuentes],
            [f.get("texto", "") for f in fuentes if f["origen"] == "base"],
            "agent",
            None,
            tool_calls=registro_tools,
            llamadas_llm=llamadas_llm,
            tokens=tokens_totales,
            latencia_ms=latencia_ms,
        )

    # -------------------------------------------------------------------- LLM
    def _llamar_llm(self, mensajes: list[dict[str, Any]], forzar_json: bool) -> Any:
        """`forzar_json=True` es la llamada de corrección de formato: Groq no
        permite combinar `tools` con `response_format=json_object`, así que
        esa llamada se hace sin tools (ya no se esperan más en ese turno)."""
        return self.llm.completar(mensajes, tools=None if forzar_json else TOOLS_SCHEMA, forzar_json=forzar_json)

    def _ejecutar_tool(self, nombre: str, argumentos: dict[str, Any], se_uso_base: bool) -> Any:
        try:
            if nombre == "buscar_en_base":
                return buscar_en_base(argumentos.get("consulta", ""), self.base_conocimiento)
            if nombre == "generar_referencia_apa":
                return generar_referencia_apa(argumentos.get("documento", ""))
            if nombre == "buscar_en_web":
                return buscar_en_web(
                    argumentos.get("consulta", ""),
                    se_uso_base=bool(argumentos.get("se_uso_base", se_uso_base)),
                    buscador=self.buscador_web,
                )
            return {"error": f"Tool desconocida: {nombre}"}
        except Exception:
            LOGGER.warning("Falló la ejecución de una herramienta del asistente")
            return {"error": "La tool falló al ejecutarse."}

    # --------------------------------------------------------------- respuesta
    @staticmethod
    def _extraer_json(contenido: str) -> dict[str, Any]:
        try:
            datos = json.loads(contenido)
        except json.JSONDecodeError:
            coincidencia = re.search(r"\{.*\}", contenido, re.DOTALL)
            if not coincidencia:
                raise ValueError("La respuesta no contiene un objeto JSON.") from None
            datos = json.loads(coincidencia.group(0))
        if not isinstance(datos, dict):
            raise ValueError("La respuesta debe ser un objeto JSON.")
        return datos

    @classmethod
    def _componer_respuesta(cls, contenido: str, exigir_cita: bool = True, total: int = 0) -> str:
        """Valida el JSON del modelo y lo convierte en texto para la persona.

        Cada cita debe ser [Fuente N] con 1 <= N <= total (los resultados que
        devolvieron las tools en este turno). `exigir_cita=False` se usa cuando
        la única tool fue `generar_referencia_apa`: la referencia ya es la cita.
        """
        datos = cls._extraer_json(contenido)
        for clave in ("validacion", "lectura_conducta", "limite_de_la_guia", "senal_alerta"):
            if isinstance(datos.get(clave), str):
                datos[clave] = limpiar_texto_modelo(datos[clave]) or None
        if isinstance(datos.get("estrategias"), list):
            datos["estrategias"] = [
                limpiar_texto_modelo(item) if isinstance(item, str) else item for item in datos["estrategias"]
            ]
        validar_formato(datos)

        texto_estrategias = " ".join(datos["estrategias"])
        es_abstencion = texto_estrategias.strip().rstrip(".") == MENSAJE_SIN_EVIDENCIA.rstrip(".")
        citado = citas(" ".join(str(v) for v in datos.values() if isinstance(v, str)) + " " + texto_estrategias)
        if any(not 1 <= numero <= total for numero in citado):
            raise ValueError(f"Hay citas [Fuente N] que no corresponden a ningún resultado (hay {total}).")
        if exigir_cita and not es_abstencion and not citas((datos["lectura_conducta"] or "") + " " + texto_estrategias):
            raise ValueError("Ninguna estrategia cita una fuente [Fuente N].")

        partes = [datos["validacion"].strip()]
        if datos["lectura_conducta"]:
            partes.append(datos["lectura_conducta"].strip())
        partes.append("Qué puedes intentar:\n" + "\n".join(f"• {texto.strip()}" for texto in datos["estrategias"]))
        if datos["limite_de_la_guia"]:
            partes.append(f"Lo que la guía no cubre: {datos['limite_de_la_guia'].strip()}")
        if datos["senal_alerta"]:
            partes.append(f"Nota importante: {datos['senal_alerta'].strip()}")
        if datos["derivar_a_profesional"]:
            partes.append(AVISO_PROFESIONAL)
        return "\n\n".join(partes)

    # ------------------------------------------------------------ utilidades
    def _registrar(
        self,
        modo: str,
        tool_calls: list[dict[str, Any]],
        llamadas_llm: int,
        tokens: int,
        latencia_ms: float,
        principio: str | None = None,
        abstencion: bool = False,
        escalado: bool = False,
    ) -> None:
        """Emite los metadatos del turno. Ni la pregunta ni los argumentos de las
        tools (que la parafrasean) salen de aquí (ADR-005)."""
        evento = EventoTurno(
            modo=modo,
            tools=tuple(llamada["tool"] for llamada in tool_calls),
            llamadas_llm=llamadas_llm,
            tokens=tokens,
            latencia_ms=round(latencia_ms, 1),
            principio=principio,
            abstencion=abstencion,
            escalado=escalado,
        )
        try:
            self._registrar_evento(evento)
        except Exception:  # un fallo de métricas nunca debe tumbar la respuesta
            LOGGER.warning("No se pudo registrar el evento del turno", exc_info=True)

    def _resultado(
        self,
        respuesta: str,
        fuentes: list[dict[str, Any]],
        contextos: list[str],
        modo: str,
        aviso: str | None,
        tool_calls: list[dict[str, Any]],
        llamadas_llm: int,
        tokens: int = 0,
        latencia_ms: float = 0.0,
        registrar: bool = True,
    ) -> dict[str, Any]:
        abstencion = modo == "no_evidence" or MENSAJE_SIN_EVIDENCIA in respuesta
        escalado = modo == "safety" or AVISO_PROFESIONAL in respuesta
        principio = principio_de(fuentes)
        if registrar:
            self._registrar(modo, tool_calls, llamadas_llm, tokens, latencia_ms, principio, abstencion, escalado)
        return {
            "answer": respuesta,
            "respuesta": respuesta,
            "sources": fuentes,
            "fuentes": fuentes,
            "contexts": contextos,
            "mode": modo,
            "notice": aviso,
            "tool_calls": tool_calls,
            "llm_calls": llamadas_llm,
            "tokens": tokens,
            "latencia_ms": latencia_ms,
            "principle": principio,
            "abstained": abstencion,
            "escalated": escalado,
        }


def principio_de(fuentes: Sequence[Mapping[str, Any]]) -> str | None:
    """Principio TBRI dominante entre las fuentes **citadas** de la base, por el título del documento."""
    conteo: dict[str, int] = {}
    for fuente in fuentes:
        if fuente.get("origen") != "base" or not fuente.get("citada"):
            continue
        titulo = unicodedata.normalize("NFKD", str(fuente.get("documento") or "")).encode("ascii", "ignore").decode()
        for clave, principio in _PRINCIPIOS:
            if clave in titulo.lower():
                conteo[principio] = conteo.get(principio, 0) + 1
    return max(conteo, key=lambda p: conteo[p]) if conteo else None


def _registrar_en_log(evento: EventoTurno) -> None:
    LOGGER.info(
        "turno asistente modo=%s tools=%s llamadas_llm=%d tokens=%d latencia_ms=%.1f "
        "principio=%s abstencion=%s escalado=%s",
        evento.modo,
        ",".join(nombre for nombre in evento.tools if nombre in NOMBRES_TOOLS) or "-",
        evento.llamadas_llm,
        evento.tokens,
        evento.latencia_ms,
        evento.principio or "-",
        evento.abstencion,
        evento.escalado,
    )
