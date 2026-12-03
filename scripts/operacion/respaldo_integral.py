"""Respaldo y restauración conjunta de PostgreSQL y de sus archivos referenciados."""

import argparse
import hashlib
import io
import re
import shutil

# Los procesos reciben listas de argumentos y ejecutables de operación, sin shell.
import subprocess  # nosec B404
import tarfile
import tempfile
from pathlib import Path

import psycopg

CLAVE = re.compile(r"[0-9a-f]{32}")
SCRIPTS = Path(__file__).resolve().parent
GPG = shutil.which("gpg") or "/usr/bin/gpg"
BASE = "respaldo.pgdump.gpg"
RECURSOS = "recursos.tar.gpg"
LIMITE = 10 * 1024 * 1024


def ejecutar(*args: str) -> None:
    subprocess.run(args, check=True)  # noqa: S603  # nosec B603


def resumen(path: Path) -> str:
    with path.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


def metadatos(conn: psycopg.Connection) -> dict[str, tuple[str, int]]:
    return {
        clave: (digest, tamano)
        for clave, digest, tamano in conn.execute(
            "SELECT storage_key, sha256, size_bytes FROM content_asset ORDER BY storage_key"
        )
    }


def verificar(volumen: Path, esperado: dict[str, tuple[str, int]]) -> None:
    for clave, (digest, tamano) in esperado.items():
        archivo = volumen / clave
        if (
            archivo.is_symlink()
            or not archivo.is_file()
            or archivo.stat().st_size != tamano
            or resumen(archivo) != digest
        ):
            raise ValueError("Un recurso no coincide con sus metadatos.")


def empaquetar(volumen: Path, esperado: dict[str, tuple[str, int]], destino: Path, receptor: str) -> None:
    args = [GPG, "--batch", "--encrypt", "--trust-model", "always", "--recipient", receptor, "--output", str(destino)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as cifrado:  # noqa: S603  # nosec B603
        if cifrado.stdin is None:
            raise RuntimeError("No hay canal de cifrado.")
        with tarfile.open(fileobj=cifrado.stdin, mode="w|") as tar:
            for clave, (digest, tamano) in esperado.items():
                archivo = volumen / clave
                dato = archivo.read_bytes()
                if len(dato) != tamano or hashlib.sha256(dato).hexdigest() != digest:
                    raise ValueError("Un recurso cambió al respaldar.")
                miembro = tarfile.TarInfo(clave)
                miembro.size = tamano
                miembro.mode = 0o600
                tar.addfile(miembro, io.BytesIO(dato))
        cifrado.stdin.close()
        if cifrado.wait():
            raise ValueError("GnuPG no cifró el volumen.")


def respaldo(destino: Path, volumen: Path, receptor: str, firmante: str) -> None:
    if not volumen.is_dir() or destino.exists():
        raise ValueError("El volumen debe existir y el destino debe ser nuevo.")
    with tempfile.TemporaryDirectory(dir=destino.parent) as tmp:
        copia = Path(tmp) / "copia"
        with psycopg.connect() as conn:
            conn.execute("SET LOCAL lock_timeout = '10s'")
            conn.execute("LOCK TABLE content_asset IN SHARE MODE")
            esperado = metadatos(conn)
            verificar(volumen, esperado)
            ejecutar("bash", str(SCRIPTS / "respaldar.sh"), str(copia))
            empaquetar(volumen, esperado, copia / RECURSOS, receptor)
        manifest = copia / "SHA256SUMS"
        manifest.write_text("".join(f"{resumen(copia / nombre)}  {nombre}\n" for nombre in (BASE, RECURSOS)))
        ejecutar(
            GPG,
            "--batch",
            "--yes",
            "--local-user",
            firmante,
            "--detach-sign",
            "--output",
            str(copia / "SHA256SUMS.sig"),
            str(manifest),
        )
        if destino.exists():
            raise ValueError("El destino ya existe.")
        copia.rename(destino)


def extraer(fuente: Path, volumen: Path) -> None:
    args = [GPG, "--batch", "--decrypt", "--", str(fuente)]
    with subprocess.Popen(args, stdout=subprocess.PIPE) as cifrado:  # noqa: S603  # nosec B603
        if cifrado.stdout is None:
            raise RuntimeError("No hay canal de descifrado.")
        with tarfile.open(fileobj=cifrado.stdout, mode="r|") as tar:
            for miembro in tar:
                if not miembro.isfile() or not CLAVE.fullmatch(miembro.name) or not 0 < miembro.size <= LIMITE:
                    raise ValueError("Miembro de respaldo inválido.")
                archivo = tar.extractfile(miembro)
                if archivo is None:
                    raise ValueError("El recurso no se pudo abrir.")
                with archivo, (volumen / miembro.name).open("xb") as salida:
                    salida.write(archivo.read())
                (volumen / miembro.name).chmod(0o600)
        # Consumir el relleno de tar para que GnuPG termine de verificar el cifrado.
        while cifrado.stdout.read(64 * 1024):
            pass
        if cifrado.wait():
            raise ValueError("GnuPG no pudo verificar el volumen.")


def restauracion(copia: Path, volumen: Path, firmante: str) -> None:
    if volumen.exists():
        raise ValueError("El volumen destino debe ser nuevo.")
    # Verificar el manifiesto y su firmante antes de abrir ambos respaldos.
    resultado = subprocess.run(  # noqa: S603  # nosec B603
        [GPG, "--batch", "--status-fd=1", "--verify", str(copia / "SHA256SUMS.sig"), str(copia / "SHA256SUMS")],
        check=True,
        capture_output=True,
        text=True,
    )
    firmas = [linea.split() for linea in resultado.stdout.splitlines() if linea.startswith("[GNUPG:] VALIDSIG ")]
    if not any(firmante.upper() in (datos[2], datos[-1]) for datos in firmas):
        raise ValueError("La firma del respaldo no coincide.")
    esperado = "".join(f"{resumen(copia / nombre)}  {nombre}\n" for nombre in (BASE, RECURSOS))
    if (copia / "SHA256SUMS").read_text() != esperado:
        raise ValueError("El contenido del respaldo no coincide con el manifiesto.")

    with tempfile.TemporaryDirectory(dir=volumen.parent) as tmp:
        extraidos = Path(tmp) / "volumen"
        extraidos.mkdir(mode=0o700)
        extraer(copia / RECURSOS, extraidos)
        ejecutar("bash", str(SCRIPTS / "restaurar_prueba.sh"), str(copia))
        with psycopg.connect() as conn:
            archivos = metadatos(conn)
        if {p.name for p in extraidos.iterdir()} != archivos.keys():
            raise ValueError("El volumen restaurado no corresponde a la base recuperada.")
        verificar(extraidos, archivos)
        if volumen.exists():
            raise ValueError("El volumen destino ya existe.")
        extraidos.rename(volumen)


def main() -> None:
    import os

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operacion", choices=("respaldo", "restauracion"))
    parser.add_argument("copia", type=Path)
    parser.add_argument("volumen", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    firmante = os.environ["CRIANZAPP_BACKUP_FIRMANTE"]
    if not re.fullmatch(r"[0-9a-fA-F]{40}", firmante):
        parser.error("La huella de firma debe tener 40 caracteres hexadecimales.")
    if args.operacion == "respaldo":
        receptor = os.environ["CRIANZAPP_BACKUP_DESTINATARIO"]
        if not re.fullmatch(r"[0-9a-fA-F]{40}", receptor):
            parser.error("La huella de cifrado debe tener 40 caracteres hexadecimales.")
        respaldo(args.copia, args.volumen, receptor, firmante)
    else:
        restauracion(args.copia, args.volumen, firmante)


if __name__ == "__main__":
    main()
