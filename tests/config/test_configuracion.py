"""La configuración falla cerrada y nunca revela secretos."""

import pytest

from crianzapp.config import Configuracion, ConfiguracionInvalida, Entorno, cargar_configuracion

# Valores sintéticos: no son credenciales de ningún sistema.
CLAVE = "k7Q2vX9pL4mR8sT1wY6zB3nC5dF0gH2j"
CONTRASENA = "contrasena-sintetica-de-prueba"
URL = f"postgresql://crianzapp_app:{CONTRASENA}@localhost:5432/crianzapp"
URL_PRUEBAS = f"postgresql://crianzapp_app:{CONTRASENA}@localhost:5432/crianzapp_pruebas"


def variables(**cambios: str) -> dict[str, str]:
    base = {
        "CRIANZAPP_ENTORNO": "desarrollo",
        "SECRET_KEY": CLAVE,
        "DATABASE_URL": URL,
        "CRIANZAPP_HOSTS_PERMITIDOS": "crianzapp.example",
    }
    base.update(cambios)
    return {k: v for k, v in base.items() if v is not None}


def problemas(**cambios: str) -> str:
    with pytest.raises(ConfiguracionInvalida) as error:
        cargar_configuracion(variables(**cambios))
    return str(error.value)


# --- Entornos ---------------------------------------------------------------


@pytest.mark.parametrize("entorno", ["desarrollo", "staging", "produccion"])
def test_entornos_validos(entorno):
    config = cargar_configuracion(variables(CRIANZAPP_ENTORNO=entorno))

    assert config.entorno is Entorno(entorno)


def test_entorno_pruebas_con_base_de_pruebas():
    config = cargar_configuracion(variables(CRIANZAPP_ENTORNO="pruebas", DATABASE_URL=URL_PRUEBAS))

    assert config.para_flask()["TESTING"] is True


@pytest.mark.parametrize("valor", ["", "  ", "Produccion", "prod", "production", "dev"])
def test_entorno_ausente_o_desconocido_se_rechaza(valor):
    assert "CRIANZAPP_ENTORNO" in problemas(CRIANZAPP_ENTORNO=valor)


def test_entorno_pruebas_no_acepta_una_base_real():
    assert "«prueba» o «test»" in problemas(CRIANZAPP_ENTORNO="pruebas")


def test_lee_os_environ_si_no_recibe_variables(monkeypatch):
    for nombre, valor in variables().items():
        monkeypatch.setenv(nombre, valor)

    assert cargar_configuracion().entorno is Entorno.DESARROLLO


# --- SECRET_KEY -------------------------------------------------------------


@pytest.mark.parametrize(
    ("valor", "motivo"),
    [
        ("", "Falta SECRET_KEY"),
        ("   ", "Falta SECRET_KEY"),
        ("corta-de-20-caracter", "demasiado corta"),
        ("a" * 40, "trivial"),
        ("cambiar-por-una-clave-generada-0123456789", "trivial"),
    ],
)
def test_secret_key_ausente_corta_o_trivial_se_rechaza(valor, motivo):
    assert motivo in problemas(SECRET_KEY=valor)


# --- DATABASE_URL -----------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "",
        "no es una url",
        "mysql://u:p@localhost/crianzapp",
        "sqlite:///crianzapp.db",
        "postgresql://u:p@localhost:puerto/crianzapp",
        "postgresql://u:p@/crianzapp",
        "postgresql://u:p@localhost:5432/",
    ],
)
def test_url_de_bd_ausente_o_invalida_se_rechaza(url):
    assert "DATABASE_URL" in problemas(DATABASE_URL=url)


def test_url_postgresql_se_normaliza_al_controlador_psycopg():
    config = cargar_configuracion(variables())

    assert config.database_url.startswith("postgresql+psycopg://")


# --- Debug y combinaciones --------------------------------------------------


@pytest.mark.parametrize("entorno", ["staging", "produccion"])
def test_debug_prohibido_en_entornos_reales(entorno):
    assert "CRIANZAPP_DEBUG no puede estar activo" in problemas(CRIANZAPP_ENTORNO=entorno, CRIANZAPP_DEBUG="true")


def test_debug_permitido_en_desarrollo():
    assert cargar_configuracion(variables(CRIANZAPP_DEBUG="1")).debug is True


def test_debug_con_valor_ambiguo_se_rechaza():
    assert "CRIANZAPP_DEBUG debe ser true o false" in problemas(CRIANZAPP_DEBUG="quizas")


def test_reporta_todos_los_problemas_juntos():
    with pytest.raises(ConfiguracionInvalida) as error:
        cargar_configuracion({})

    assert len(error.value.problemas) == 3  # entorno, SECRET_KEY y DATABASE_URL


# --- Cookies por entorno ----------------------------------------------------


def test_cookies_en_desarrollo_por_http():
    flask = cargar_configuracion(variables()).para_flask()

    assert flask["SESSION_COOKIE_SECURE"] is False
    assert flask["SESSION_COOKIE_NAME"] == "crianzapp"
    assert flask["SESSION_COOKIE_HTTPONLY"] is True
    assert flask["SESSION_COOKIE_SAMESITE"] == "Lax"


@pytest.mark.parametrize("entorno", ["staging", "produccion"])
def test_cookies_en_https_usan_secure_y_prefijo_host(entorno):
    flask = cargar_configuracion(variables(CRIANZAPP_ENTORNO=entorno)).para_flask()

    assert flask["SESSION_COOKIE_SECURE"] is True
    assert flask["SESSION_COOKIE_NAME"].startswith("__Host-")
    assert flask["PREFERRED_URL_SCHEME"] == "https"
    assert flask["DEBUG"] is False
    assert flask["TESTING"] is False


# --- Sin fugas de secretos --------------------------------------------------


def test_repr_y_url_segura_no_muestran_secretos():
    config = cargar_configuracion(variables())

    for texto in (repr(config), str(config), config.database_url_sin_credenciales):
        assert CLAVE not in texto
        assert CONTRASENA not in texto
        assert "crianzapp_app" not in texto  # tampoco el usuario
    assert config.database_url_sin_credenciales == "postgresql+psycopg://localhost:5432/crianzapp"


def test_la_descripcion_de_la_base_no_incluye_parametros():
    config = cargar_configuracion(variables(DATABASE_URL=URL + "?sslmode=require&application_name=crianzapp"))

    assert config.database_url_sin_credenciales == "postgresql+psycopg://localhost:5432/crianzapp"


@pytest.mark.parametrize("parametro", ["password", "sslpassword", "PASSWORD"])
def test_contrasenas_en_los_parametros_de_la_url_se_rechazan(parametro):
    secreto = "sintetico-en-parametro"
    mensaje = problemas(DATABASE_URL=f"postgresql://crianzapp_app@localhost:5432/crianzapp?{parametro}={secreto}")

    assert "no debe llevar contraseñas en sus parámetros" in mensaje
    assert secreto not in mensaje


def test_los_errores_no_muestran_valores():
    secreto_corto = "contrasena-corta-01"
    mensaje = problemas(SECRET_KEY=secreto_corto, DATABASE_URL=f"mysql://u:{CONTRASENA}@h/b")

    assert secreto_corto not in mensaje
    assert CONTRASENA not in mensaje


def test_la_configuracion_es_inmutable():
    config = cargar_configuracion(variables())

    with pytest.raises(AttributeError):
        config.debug = True  # type: ignore[misc]
    assert isinstance(config, Configuracion)


# --- Proxies ----------------------------------------------------------------


def test_por_defecto_no_se_confia_en_ningun_proxy():
    assert cargar_configuracion(variables()).proxies_confiables == 0


def test_proxies_confiables_explicitos():
    config = cargar_configuracion(variables(CRIANZAPP_PROXIES_CONFIABLES="1", CRIANZAPP_PROXIES_REDES="10.0.0.0/8"))

    assert config.proxies_confiables == 1
    assert [str(r) for r in config.redes_proxies] == ["10.0.0.0/8"]


@pytest.mark.parametrize("valor", ["-1", "uno", "4", "1.5"])
def test_proxies_confiables_invalidos_se_rechazan(valor):
    assert "CRIANZAPP_PROXIES_CONFIABLES" in problemas(CRIANZAPP_PROXIES_CONFIABLES=valor)


def test_proxies_sin_redes_se_rechazan():
    """Contar proxies no basta: sin saber desde dónde llegan, cualquiera podría fingir serlo."""
    assert "hace falta CRIANZAPP_PROXIES_REDES" in problemas(CRIANZAPP_PROXIES_CONFIABLES="1")


@pytest.mark.parametrize("redes", ["no-es-una-red", "10.0.0.1/8", "0.0.0.0/0", "::/0"])
def test_redes_de_proxies_invalidas_se_rechazan(redes):
    assert "CRIANZAPP_PROXIES_REDES" in problemas(CRIANZAPP_PROXIES_CONFIABLES="1", CRIANZAPP_PROXIES_REDES=redes)


def test_redes_sin_proxies_es_una_configuracion_incoherente():
    assert "no tiene efecto" in problemas(CRIANZAPP_PROXIES_REDES="10.0.0.0/8")


# --- Hosts permitidos -------------------------------------------------------


@pytest.mark.parametrize("entorno", ["staging", "produccion"])
def test_hosts_obligatorios_en_entornos_reales(entorno):
    assert "Falta CRIANZAPP_HOSTS_PERMITIDOS" in problemas(CRIANZAPP_ENTORNO=entorno, CRIANZAPP_HOSTS_PERMITIDOS="")


def test_hosts_por_defecto_en_local():
    config = cargar_configuracion(variables(CRIANZAPP_HOSTS_PERMITIDOS=""))

    assert config.para_flask()["TRUSTED_HOSTS"] == ["localhost", "127.0.0.1"]


@pytest.mark.parametrize(
    "hosts", ["https://crianzapp.example", "crianzapp.example:443", "*.example", ".example", "crianzapp.example/x", ","]
)
def test_hosts_con_esquema_puerto_o_comodin_se_rechazan(hosts):
    assert "CRIANZAPP_HOSTS_PERMITIDOS" in problemas(CRIANZAPP_HOSTS_PERMITIDOS=hosts)


def test_hosts_permitidos_se_normalizan():
    config = cargar_configuracion(variables(CRIANZAPP_HOSTS_PERMITIDOS=" CrianzApp.Example , staging.example "))

    assert config.hosts_permitidos == ("crianzapp.example", "staging.example")


def test_zona_horaria_por_defecto_es_la_del_estudio():
    assert str(cargar_configuracion(variables()).zona_horaria) == "America/Bogota"


def test_zona_horaria_invalida_se_rechaza():
    assert "CRIANZAPP_ZONA_HORARIA" in problemas(CRIANZAPP_ZONA_HORARIA="Marte/Olympus")


def test_sin_base_de_zonas_bogota_usa_un_desfase_fijo(monkeypatch):
    """La imagen slim puede no traer tzdata; Colombia no tiene horario de verano."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfoNotFoundError

    import crianzapp.config as config

    def sin_tzdata(nombre):
        raise ZoneInfoNotFoundError(nombre)

    monkeypatch.setattr(config, "ZoneInfo", sin_tzdata)

    zona = config.resolver_zona("America/Bogota")
    assert zona.utcoffset(datetime(2027, 7, 1)) == timedelta(hours=-5)
    with pytest.raises(ZoneInfoNotFoundError):
        config.resolver_zona("Europe/Madrid")
