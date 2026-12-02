"""Adaptador para un archivo YAML versionado que se entrega con el código."""

from pathlib import Path
from types import MappingProxyType

import yaml  # type: ignore[import-untyped]

from crianzapp.application.authorization.onboarding import Esquema

MAX_YAML = 16_384


def cargar_esquema(path: Path) -> Esquema:
    with path.open("rb") as source:
        raw = source.read(MAX_YAML + 1)
    if len(raw) > MAX_YAML:
        raise ValueError("El esquema de caracterización supera el tamaño admitido")
    # El YAML es un recurso instalado y revisado, jamás una carga del cliente HTTP.
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as error:
        raise ValueError("YAML de caracterización inválido") from error
    if not isinstance(data, dict) or not {"version", "draft", "fields"} <= data.keys() <= {
        "version",
        "draft",
        "fields",
        "required",
    }:
        raise ValueError("Estructura de caracterización inválida")
    version, draft, raw_fields = data["version"], data["draft"], data["fields"]
    if not isinstance(version, str) or type(draft) is not bool or not isinstance(raw_fields, dict):
        raise ValueError("Metadatos de caracterización inválidos")
    fields: dict[str, frozenset[str]] = {}
    for key, options in raw_fields.items():
        if not isinstance(key, str) or not isinstance(options, list) or not all(isinstance(v, str) for v in options):
            raise ValueError("Campo de caracterización inválido")
        fields[key] = frozenset(options)
    # Los esquemas existentes mantienen su contrato cuando omiten required.
    required = data.get("required", list(fields))
    if not isinstance(required, list) or not all(isinstance(key, str) for key in required):
        raise ValueError("Campos obligatorios de caracterización inválidos")
    return Esquema(version, MappingProxyType(fields), draft, frozenset(required))
