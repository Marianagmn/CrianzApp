"""CrianzApp: plataforma web del programa de parentalidad basado en TBRI.

`create_app()` compone la aplicación (configuración por entorno, infraestructura
y capas web); está en `crianzapp.aplicacion`. Se expone aquí de forma diferida
para que importar `crianzapp.domain` o `crianzapp.application` no cargue Flask:
esas capas no dependen del framework.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flask import Flask

    from crianzapp.application.assistant.puertos import AssistantPort
    from crianzapp.application.authorization.acceso import CatalogoPrograma
    from crianzapp.application.authorization.onboarding import Esquema
    from crianzapp.application.dashboard.metricas import FuenteTablero
    from crianzapp.config import Configuracion
    from crianzapp.presentation.fase4 import FuenteMuro


def create_app(
    configuracion: Configuracion | None = None,
    **opciones: Esquema
    | CatalogoPrograma
    | AssistantPort
    | FuenteTablero
    | FuenteMuro
    | bool
    | tuple[object, ...]
    | None,
) -> Flask:
    """Ver `crianzapp.aplicacion.create_app`: `esquema=` y `catalogo_programa=` se reenvían
    solo si se pasan, para que sin ellos se usen el YAML y el catálogo PostgreSQL entregados."""
    from crianzapp.aplicacion import create_app as _create_app

    return _create_app(configuracion, **opciones)  # type: ignore[arg-type]
