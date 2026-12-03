"""Configuración por entorno, validada al arranque.

Falla cerrada: si algo falta o es inseguro, la aplicación no arranca y el
error dice qué variable revisar, nunca su valor.

Variables (ver `.env.example`):

    CRIANZAPP_ENTORNO   desarrollo | pruebas | staging | produccion (obligatoria)
    SECRET_KEY          al menos 32 caracteres, generada por cada persona
    DATABASE_URL        postgresql://… o postgresql+psycopg://…
    CRIANZAPP_DEBUG     true | false (por defecto false; prohibido en staging y producción)
    CRIANZAPP_PROXIES_CONFIABLES  cuántos proxies reenvían la petición (0 por defecto)
    CRIANZAPP_PROXIES_REDES       redes (CIDR) de esos proxies; obligatoria si hay proxies
    CRIANZAPP_HOSTS_PERMITIDOS    hosts que la app atiende; obligatoria en staging y producción

Solo la composición de la aplicación (`create_app`) lee esta configuración.
Las capas `domain` y `application` no leen variables de entorno ni secretos.
"""

from __future__ import annotations

import ipaddress
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import timedelta, timezone, tzinfo
from enum import StrEnum
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit, urlunsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

LONGITUD_MINIMA_SECRETO = 32
# Valores de ejemplo o triviales que nunca deben usarse como clave, en ningún entorno.
SECRETOS_TRIVIALES = frozenset({"changeme", "change-me", "cambiar", "cambiame", "secret", "secreto", "dev", "test"})
ESQUEMAS_BD = frozenset({"postgresql", "postgresql+psycopg"})
# Parámetros de conexión que llevarían un secreto en la URL. La contraseña va en usuario:contraseña@.
PARAMETROS_SECRETOS_BD = frozenset({"password", "sslpassword"})
MAXIMO_PROXIES = 3
# Hosts por defecto en desarrollo y pruebas (incluye el healthcheck del contenedor).
HOSTS_LOCALES = ("localhost", "127.0.0.1")
_HOST_VALIDO = re.compile(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?")
VERDADERO = frozenset({"1", "true", "si", "sí", "yes"})
FALSO = frozenset({"", "0", "false", "no"})


class Entorno(StrEnum):
    DESARROLLO = "desarrollo"
    PRUEBAS = "pruebas"
    STAGING = "staging"
    PRODUCCION = "produccion"

    @property
    def usa_https(self) -> bool:
        """Staging y producción se sirven solo por HTTPS; desarrollo y pruebas, por HTTP local."""
        return self in (Entorno.STAGING, Entorno.PRODUCCION)


class ConfiguracionInvalida(Exception):
    """Reúne todos los problemas encontrados. Los mensajes nombran variables, nunca valores."""

    def __init__(self, problemas: list[str]) -> None:
        self.problemas = problemas
        super().__init__("La configuración no es válida:\n- " + "\n- ".join(problemas))


@dataclass(frozen=True)
class Configuracion:
    entorno: Entorno
    secret_key: str = field(repr=False)
    database_url: str = field(repr=False)
    debug: bool = False
    # Proxies delante de la app cuyas cabeceras X-Forwarded-* se aceptan. Con 0 no se confía en ninguna.
    proxies_confiables: int = 0
    # Solo se aceptan cabeceras reenviadas si la conexión llega desde estas redes.
    redes_proxies: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = ()
    # Valores aceptados en la cabecera Host (Flask TRUSTED_HOSTS); otro host responde 400.
    hosts_permitidos: tuple[str, ...] = HOSTS_LOCALES

    sesion_inactividad: int = 1_800
    sesion_absoluta: int = 43_200
    limite_ip: int = 40
    intentos_progresivos: int = 5
    # Zona del estudio: define qué es «hoy», cuándo termina una semana y la ventana de un check-in.
    zona_horaria: tzinfo = field(default_factory=lambda: resolver_zona(ZONA_POR_DEFECTO))
    # Almacén de recursos editoriales subidos (S5), fuera de la raíz web. Sin él, subir responde 503.
    archivos_dir: Path | None = None
    tablero_postgres: bool = False

    @property
    def database_url_sin_credenciales(self) -> str:
        """Para logs y mensajes: motor, host, puerto y base; nada de usuario, contraseña ni parámetros."""
        return _describir_bd(self.database_url)

    @property
    def nombre_cookie_sesion(self) -> str:
        # El prefijo __Host- exige Secure, Path=/ y sin Domain: solo es válido con HTTPS.
        return "__Host-crianzapp" if self.entorno.usa_https else "crianzapp"

    def para_flask(self) -> dict[str, object]:
        """Las claves de `app.config` que dependen del entorno."""
        return {
            "SECRET_KEY": self.secret_key,
            "DEBUG": self.debug,
            "TESTING": self.entorno is Entorno.PRUEBAS,
            "PREFERRED_URL_SCHEME": "https" if self.entorno.usa_https else "http",
            "SESSION_COOKIE_NAME": self.nombre_cookie_sesion,
            "SESSION_COOKIE_SECURE": self.entorno.usa_https,
            "SESSION_COOKIE_HTTPONLY": True,
            "SESSION_COOKIE_SAMESITE": "Lax",
            "TRUSTED_HOSTS": list(self.hosts_permitidos),
        }

    def __repr__(self) -> str:
        return (
            f"Configuracion(entorno={self.entorno.value!r}, debug={self.debug!r}, "
            f"database_url={self.database_url_sin_credenciales!r})"
        )


def cargar_configuracion(variables: Mapping[str, str] | None = None) -> Configuracion:
    """Lee y valida la configuración. Sin argumento, usa `os.environ`."""
    variables = os.environ if variables is None else variables
    problemas: list[str] = []

    entorno = _leer_entorno(variables, problemas)
    debug = _leer_booleano(variables, "CRIANZAPP_DEBUG", problemas)
    secret_key = variables.get("SECRET_KEY", "")
    _validar_secreto(secret_key, problemas)
    database_url = _validar_url_bd(variables.get("DATABASE_URL", ""), entorno, problemas)
    proxies = _leer_proxies(variables, problemas)
    redes = _leer_redes(variables, proxies, problemas)
    hosts = _leer_hosts(variables, entorno, problemas)

    if entorno is not None and entorno.usa_https and debug:
        problemas.append(f"CRIANZAPP_DEBUG no puede estar activo en {entorno.value}.")

    inactividad = _leer_entero(variables, "CRIANZAPP_SESION_INACTIVIDAD", 1_800, problemas)
    absoluta = _leer_entero(variables, "CRIANZAPP_SESION_ABSOLUTA", 43_200, problemas)
    ip = _leer_entero(variables, "CRIANZAPP_AUTH_LIMITE_IP", 40, problemas)
    intentos = _leer_entero(variables, "CRIANZAPP_AUTH_INTENTOS", 5, problemas)
    zona = _leer_zona(variables, problemas)
    archivos = _leer_directorio(variables, "CRIANZAPP_ARCHIVOS_DIR", problemas)
    tablero = _leer_booleano(variables, "CRIANZAPP_TABLERO_POSTGRES", problemas)
    if inactividad > absoluta:
        problemas.append("La inactividad de sesión no puede superar el límite absoluto.")
    if problemas or entorno is None:
        raise ConfiguracionInvalida(problemas)
    return Configuracion(
        entorno=entorno,
        secret_key=secret_key,
        database_url=database_url,
        debug=debug,
        proxies_confiables=proxies,
        redes_proxies=redes,
        hosts_permitidos=hosts,
        sesion_inactividad=inactividad,
        sesion_absoluta=absoluta,
        limite_ip=ip,
        intentos_progresivos=intentos,
        zona_horaria=zona or resolver_zona(ZONA_POR_DEFECTO),
        archivos_dir=archivos,
        tablero_postgres=tablero,
    )


ZONA_POR_DEFECTO = "America/Bogota"
# Colombia no tiene horario de verano desde 1993: si la imagen no trae la base de zonas
# (tzdata), un desfase fijo da el mismo resultado. Para otra zona, sin tzdata es un error.
_DESFASES_FIJOS = {"America/Bogota": timezone(timedelta(hours=-5), "America/Bogota")}


def resolver_zona(nombre: str) -> tzinfo:
    try:
        return ZoneInfo(nombre)
    except (ZoneInfoNotFoundError, ValueError):
        if nombre in _DESFASES_FIJOS:
            return _DESFASES_FIJOS[nombre]
        raise


def _leer_zona(variables: Mapping[str, str], problemas: list[str]) -> tzinfo | None:
    nombre = variables.get("CRIANZAPP_ZONA_HORARIA", "").strip() or ZONA_POR_DEFECTO
    try:
        return resolver_zona(nombre)
    except (ZoneInfoNotFoundError, ValueError):
        problemas.append("CRIANZAPP_ZONA_HORARIA no es una zona IANA válida (p. ej. America/Bogota).")
        return None


def cargar_url_base_de_datos(variables: Mapping[str, str] | None = None) -> str:
    """Solo DATABASE_URL, validada: lo que necesitan las migraciones (no requieren SECRET_KEY)."""
    variables = os.environ if variables is None else variables
    problemas: list[str] = []
    entorno = None
    if variables.get("CRIANZAPP_ENTORNO", "").strip():
        entorno = _leer_entorno(variables, problemas)
    url = _validar_url_bd(variables.get("DATABASE_URL", ""), entorno, problemas)
    if problemas:
        raise ConfiguracionInvalida(problemas)
    return url


def _leer_entorno(variables: Mapping[str, str], problemas: list[str]) -> Entorno | None:
    valor = variables.get("CRIANZAPP_ENTORNO", "").strip()
    if not valor:
        problemas.append("Falta CRIANZAPP_ENTORNO (desarrollo, pruebas, staging o produccion).")
        return None
    try:
        return Entorno(valor)
    except ValueError:
        problemas.append("CRIANZAPP_ENTORNO no es válido: debe ser desarrollo, pruebas, staging o produccion.")
        return None


def _leer_booleano(variables: Mapping[str, str], nombre: str, problemas: list[str]) -> bool:
    valor = variables.get(nombre, "").strip().lower()
    if valor in VERDADERO:
        return True
    if valor not in FALSO:
        problemas.append(f"{nombre} debe ser true o false.")
    return False


def _leer_entero(variables: Mapping[str, str], nombre: str, defecto: int, problemas: list[str]) -> int:
    valor = variables.get(nombre, str(defecto)).strip()
    if re.fullmatch(r"[0-9]{1,6}", valor) and 0 < int(valor) <= 86_400:
        return int(valor)
    problemas.append(f"{nombre} debe ser un entero entre 1 y 86400.")
    return defecto


def _leer_proxies(variables: Mapping[str, str], problemas: list[str]) -> int:
    valor = variables.get("CRIANZAPP_PROXIES_CONFIABLES", "0").strip() or "0"
    if not valor.isdigit() or int(valor) > MAXIMO_PROXIES:
        problemas.append(f"CRIANZAPP_PROXIES_CONFIABLES debe ser un entero entre 0 y {MAXIMO_PROXIES}.")
        return 0
    return int(valor)


def _leer_redes(
    variables: Mapping[str, str], proxies: int, problemas: list[str]
) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    valor = variables.get("CRIANZAPP_PROXIES_REDES", "").strip()
    if not valor:
        if proxies:
            # Contar proxies no basta: hay que saber desde dónde llegan, o cualquiera podría fingir serlo.
            problemas.append("Con CRIANZAPP_PROXIES_CONFIABLES > 0 hace falta CRIANZAPP_PROXIES_REDES (CIDR).")
        return ()
    redes = []
    for parte in (p.strip() for p in valor.split(",")):
        try:
            red = ipaddress.ip_network(parte, strict=True)
        except ValueError:
            problemas.append("CRIANZAPP_PROXIES_REDES debe ser una lista de redes CIDR, p. ej. 10.0.0.0/8.")
            return ()
        if red.prefixlen == 0:
            problemas.append("CRIANZAPP_PROXIES_REDES no puede incluir todo internet (/0).")
            return ()
        redes.append(red)
    if not proxies:
        problemas.append("CRIANZAPP_PROXIES_REDES no tiene efecto con CRIANZAPP_PROXIES_CONFIABLES=0.")
    return tuple(redes)


def _leer_directorio(variables: Mapping[str, str], nombre: str, problemas: list[str]) -> Path | None:
    valor = variables.get(nombre, "").strip()
    if not valor:
        return None
    ruta = Path(valor)
    if not ruta.is_absolute() or ".." in ruta.parts:
        problemas.append(f"{nombre} debe ser una ruta absoluta sin «..».")
        return None
    estaticos = (Path(__file__).parent / "static").resolve()
    if ruta.resolve() == estaticos or estaticos in ruta.resolve().parents:
        problemas.append(f"{nombre} no puede estar dentro de los archivos estáticos (raíz web).")
        return None
    return ruta


def _leer_hosts(variables: Mapping[str, str], entorno: Entorno | None, problemas: list[str]) -> tuple[str, ...]:
    valor = variables.get("CRIANZAPP_HOSTS_PERMITIDOS", "").strip().lower()
    if not valor:
        if entorno is not None and entorno.usa_https:
            problemas.append(f"Falta CRIANZAPP_HOSTS_PERMITIDOS en {entorno.value} (p. ej. crianzapp.example.org).")
        return HOSTS_LOCALES
    hosts = tuple(h.strip() for h in valor.split(",") if h.strip())
    if not hosts or not all(_HOST_VALIDO.fullmatch(h) for h in hosts):
        problemas.append(
            "CRIANZAPP_HOSTS_PERMITIDOS debe ser una lista de nombres de host, sin esquema, puerto ni comodines."
        )
        return HOSTS_LOCALES
    return hosts


def _validar_secreto(secreto: str, problemas: list[str]) -> None:
    if not secreto.strip():
        problemas.append('Falta SECRET_KEY. Genera una con: python -c "import secrets; print(secrets.token_hex(32))"')
    elif len(secreto) < LONGITUD_MINIMA_SECRETO:
        problemas.append(f"SECRET_KEY es demasiado corta: necesita al menos {LONGITUD_MINIMA_SECRETO} caracteres.")
    elif secreto.lower() in SECRETOS_TRIVIALES or len(set(secreto)) < 8 or secreto.lower().startswith("cambiar"):
        problemas.append("SECRET_KEY es un valor de ejemplo o trivial: genera una clave aleatoria.")


def _validar_url_bd(url: str, entorno: Entorno | None, problemas: list[str]) -> str:
    if not url.strip():
        problemas.append("Falta DATABASE_URL (postgresql+psycopg://usuario:contraseña@host:5432/base).")
        return ""
    try:
        partes = urlsplit(url)
        _ = partes.port  # valida el puerto: lanza ValueError si no es un número
    except ValueError:
        problemas.append("DATABASE_URL no es una URL válida.")
        return ""
    if partes.scheme not in ESQUEMAS_BD:
        problemas.append("DATABASE_URL debe usar postgresql:// o postgresql+psycopg://.")
        return ""
    base = partes.path.lstrip("/")
    if not partes.hostname or not base:
        problemas.append("DATABASE_URL debe incluir el host y el nombre de la base.")
        return ""
    if any(nombre.lower() in PARAMETROS_SECRETOS_BD for nombre, _ in parse_qsl(partes.query)):
        # SQLAlchemy muestra los parámetros de la URL tal cual en repr() y en errores.
        problemas.append("DATABASE_URL no debe llevar contraseñas en sus parámetros: van en usuario:contraseña@host.")
        return ""
    if entorno is Entorno.PRUEBAS and not ("prueba" in base or "test" in base):
        # Las pruebas crean y borran datos: nunca deben apuntar a una base real por accidente.
        problemas.append("En el entorno pruebas, el nombre de la base debe contener «prueba» o «test».")
    # Un solo controlador para toda la app: psycopg 3.
    return urlunsplit(partes._replace(scheme="postgresql+psycopg"))


def _describir_bd(url: str) -> str:
    """Solo motor, host, puerto y base: sin usuario, contraseña ni parámetros de conexión."""
    partes = urlsplit(url)
    puerto = f":{partes.port}" if partes.port else ""
    return f"{partes.scheme}://{partes.hostname}{puerto}{partes.path}"
