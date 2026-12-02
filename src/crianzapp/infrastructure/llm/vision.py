"""Adaptador de visión en Groq para `DescriptorImagenes` (alt-text asistido, S5).

Reutiliza la configuración del taller multimodal del Avance 3: el mismo modelo
de visión, temperatura 0 e imagen en base64 (data URI). La imagen va solo a
Groq, que es uno de los dos destinos de salida permitidos (S6). La clave la
entrega quien lo construye; este módulo no lee el entorno.
"""

from __future__ import annotations

import base64
from typing import Any

MODELO_VISION = "qwen/qwen3.8-27b"
TIMEOUT_SEGUNDOS = 40.0
MAX_TOKENS = 300


class DescriptorGroq:
    def __init__(self, api_key: str, modelo: str = MODELO_VISION, cliente: Any | None = None) -> None:
        if not api_key:
            raise ValueError("DescriptorGroq necesita una clave.")
        self.modelo = modelo
        if cliente is None:
            from groq import Groq  # import diferido: sin visión real no hace falta el paquete

            cliente = Groq(api_key=api_key, timeout=TIMEOUT_SEGUNDOS, max_retries=1)
        self._cliente = cliente

    def describir(self, imagen: bytes, tipo_mime: str, instrucciones: str) -> str:
        datos = base64.b64encode(imagen).decode("ascii")
        respuesta = self._cliente.chat.completions.create(
            model=self.modelo,
            temperature=0,
            max_tokens=MAX_TOKENS,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": instrucciones},
                        {"type": "image_url", "image_url": {"url": f"data:{tipo_mime};base64,{datos}"}},
                    ],
                }
            ],
        )
        return respuesta.choices[0].message.content or ""
