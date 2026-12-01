"""Adaptador de Groq para el puerto `ClienteLLM` (migración M1).

Conserva los parámetros con los que se midió la línea base del Avance 3
(`docs/ia/linea-base-avance3.md`): modelo `openai/gpt-oss-120b`, temperatura
0,3, hasta 2500 tokens de salida, esfuerzo de razonamiento bajo, timeout de
40 s y un reintento.

La clave la entrega la composición de la aplicación (S2/S6); este módulo no lee
el entorno. El paquete `groq` se importa al crear el cliente: entra como
dependencia de runtime en M2 (S6), cuando el chat se conecta a la app.
"""

from __future__ import annotations

from typing import Any

MODELO_PREDETERMINADO = "openai/gpt-oss-120b"
MAX_TOKENS_RESPUESTA = 2500
TEMPERATURA = 0.3
TIMEOUT_SEGUNDOS = 40.0


class ClienteGroq:
    def __init__(self, api_key: str, modelo: str = MODELO_PREDETERMINADO, cliente: Any | None = None) -> None:
        if not api_key:
            raise ValueError("ClienteGroq necesita una clave; sin clave, no se crea el cliente.")
        self.modelo = modelo
        if cliente is None:
            from groq import Groq  # import diferido: la app y las pruebas no lo necesitan sin LLM real

            cliente = Groq(api_key=api_key, timeout=TIMEOUT_SEGUNDOS, max_retries=1)
        self._cliente = cliente

    def completar(
        self,
        mensajes: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None,
        forzar_json: bool,
    ) -> Any:
        parametros: dict[str, Any] = {
            "model": self.modelo,
            "messages": mensajes,
            "temperature": TEMPERATURA,
            "max_completion_tokens": MAX_TOKENS_RESPUESTA,
        }
        # Groq no permite combinar tools con response_format=json_object.
        if forzar_json:
            parametros["response_format"] = {"type": "json_object"}
        elif tools:
            parametros["tools"] = tools
            parametros["tool_choice"] = "auto"
        if "gpt-oss" in self.modelo:
            parametros["reasoning_effort"] = "low"
        return self._cliente.chat.completions.create(**parametros)

    def __repr__(self) -> str:  # nunca muestra la clave
        return f"ClienteGroq(modelo={self.modelo!r})"
