"""Servidor local para las demos con la investigadora (solo datos sintéticos, SUP-19).

Levanta la app real en el entorno `pruebas` sobre una base local cuyo nombre
contiene «prueba». Además:
- aplica las migraciones y siembra el programa y los módulos de ejemplo;
- crea N invitaciones sintéticas (`demo-1@example.com`…) y las imprime;
- imprime en esta consola los enlaces del buzón sintético (verificación y
  recuperación), que en `pruebas` no salen a ningún correo real.

    python scripts/demo/servir_demo.py --base postgresql+psycopg://usuario:clave@127.0.0.1:5432/crianzapp_demo_prueba

Solo escucha en 127.0.0.1. No sirve para staging ni producción: la configuración
de `pruebas` lo impide (nombre de la base), la base debe estar en esta máquina
(127.0.0.1, localhost o ::1) y las invitaciones exigen example.com. Los enlaces y
códigos que imprime son sintéticos y de un solo uso: no se pegan en issues ni PR.
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))

HOSTS_LOCALES = frozenset({"127.0.0.1", "localhost", "::1"})


def comprobar_base_local(url: str) -> None:
    """La demo migra y siembra datos sintéticos: nunca contra una base de otra máquina."""
    from urllib.parse import urlsplit

    entorno = os.environ.get("CRIANZAPP_ENTORNO", "").strip().lower()
    if entorno in ("staging", "produccion"):
        raise SystemExit(f"servir_demo no se ejecuta con CRIANZAPP_ENTORNO={entorno}.")
    try:
        host = urlsplit(url).hostname
    except ValueError:
        host = None
    if host not in HOSTS_LOCALES:
        raise SystemExit("La base de la demo debe estar en esta máquina (127.0.0.1, localhost o ::1).")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Servidor local de demo con datos sintéticos.")
    parser.add_argument("--base", required=True, help="URL de PostgreSQL local; el nombre debe contener «prueba».")
    parser.add_argument("--puerto", type=int, default=5000)
    parser.add_argument("--invitaciones", type=int, default=3)
    args = parser.parse_args(argv)
    comprobar_base_local(args.base)

    from alembic import command
    from alembic.config import Config

    from crianzapp import create_app
    from crianzapp.config import cargar_configuracion
    from crianzapp.infrastructure.db import base_de_datos
    from crianzapp.infrastructure.db.identidad import IdentidadPostgres
    from crianzapp.sinteticos.contenido_ejemplo import sembrar_contenido
    from crianzapp.sinteticos.muro import MuroSintetico
    from crianzapp.sinteticos.sembrado import sembrar_programa
    from crianzapp.sinteticos.tablero import TableroSintetico

    os.environ["DATABASE_URL"] = args.base
    command.upgrade(Config(str(RAIZ / "alembic.ini")), "head")
    origen = f"http://127.0.0.1:{args.puerto}"
    app = create_app(
        cargar_configuracion(
            {
                "CRIANZAPP_ENTORNO": "pruebas",
                "SECRET_KEY": secrets.token_hex(32),
                "DATABASE_URL": args.base,
            }
        ),
        tablero=TableroSintetico(),  # demo 3: /equipo/tablero con datos sintéticos
        simulador=True,  # demo 4: /practicar (fase 4, detrás de bandera)
        muro=MuroSintetico(),  # demo 4: /muro con publicaciones sintéticas
    )
    motor = base_de_datos(app).motor
    sembrar_programa(motor)
    sembrar_contenido(motor)

    correo = app.extensions["crianzapp.correo_sintetico"]
    enviar_original = correo.send

    def enviar_y_mostrar(email: str, purpose: str, token: str) -> None:
        enviar_original(email, purpose, token)
        ruta = "/verificar-correo" if purpose == "verify" else "/restablecer-clave"
        print(f"\n[buzón sintético] {purpose} para {email}: {origen}{ruta}#token={token}\n", flush=True)

    object.__setattr__(correo, "send", enviar_y_mostrar)

    print("\nInvitaciones sintéticas (válidas 1 hora):")
    for numero in range(1, args.invitaciones + 1):
        email = f"demo-{numero}@example.com"
        print(f"  {email}  código: {IdentidadPostgres(motor).invitacion_sintetica(email)}")
    print(f"\nAbre {origen}/registro\n", flush=True)
    app.run(host="127.0.0.1", port=args.puerto, debug=False, use_reloader=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
