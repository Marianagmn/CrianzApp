"""`AlmacenArchivos` sobre un directorio local fuera de la raíz web (volumen en Docker).

- La clave la genera el servidor (32 hex): nunca llega del usuario, así que no hay rutas
  que recorrer. Aun así se valida y se resuelve dentro de la raíz.
- Escritura atómica: archivo temporal en el mismo directorio, `fsync` y `os.replace`; si algo
  falla, el temporal se borra. Permisos 0600 en archivos y 0700 en la raíz.
- Ningún archivo se sirve desde aquí directamente: la vista comprueba permisos y el SHA-256.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

_CLAVE = re.compile(r"[0-9a-f]{32}")


class AlmacenLocal:
    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz.resolve()
        self.raiz.mkdir(mode=0o700, parents=True, exist_ok=True)

    def _ruta(self, clave: str) -> Path:
        if not _CLAVE.fullmatch(clave):
            raise ValueError("clave inválida")
        ruta = (self.raiz / clave).resolve()
        if ruta.parent != self.raiz:
            raise ValueError("clave fuera del almacén")
        return ruta

    def guardar(self, clave: str, datos: bytes) -> None:
        destino = self._ruta(clave)
        descriptor, temporal = tempfile.mkstemp(dir=self.raiz, prefix=".subida-")
        try:
            with os.fdopen(descriptor, "wb") as archivo:
                archivo.write(datos)
                archivo.flush()
                os.fsync(archivo.fileno())
            os.chmod(temporal, 0o600)
            os.replace(temporal, destino)
        except BaseException:
            Path(temporal).unlink(missing_ok=True)
            raise

    def leer(self, clave: str) -> bytes:
        return self._ruta(clave).read_bytes()

    def borrar(self, clave: str) -> None:
        self._ruta(clave).unlink(missing_ok=True)
