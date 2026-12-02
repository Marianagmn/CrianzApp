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

    from crianzapp.config import Configuracion


def create_app(configuracion: Configuracion | None = None) -> Flask:
    from crianzapp.aplicacion import create_app as _create_app

    return _create_app(configuracion)
