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

    from crianzapp.application.authorization.acceso import CatalogoPrograma
    from crianzapp.application.authorization.onboarding import Esquema
    from crianzapp.config import Configuracion


def create_app(
    configuracion: Configuracion | None = None,
    *,
    esquema: Esquema | None = None,
    catalogo_programa: CatalogoPrograma | None = None,
) -> Flask:
    from crianzapp.aplicacion import create_app as _create_app

    return _create_app(configuracion, esquema=esquema, catalogo_programa=catalogo_programa)
