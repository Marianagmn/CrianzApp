"""Composición de la aplicación: configuración, infraestructura y capas web.

Es el único lugar que lee la configuración y conecta las piezas. Arranque:

    flask --app src/crianzapp run                     # desarrollo
    gunicorn --chdir src "crianzapp:create_app()"     # contenedor (ver Dockerfile)
"""

from __future__ import annotations

import mimetypes
from enum import Enum
from pathlib import Path
from typing import Any, Final, cast
from uuid import UUID, uuid4

import click
from flask import Flask, has_request_context

from crianzapp.application.assistant.chat import Chat, HistorialTTL
from crianzapp.application.assistant.puertos import AssistantPort
from crianzapp.application.authorization.acceso import CatalogoPrograma, SeguridadEstudio
from crianzapp.application.authorization.onboarding import Esquema
from crianzapp.application.booster import RegistroClics, VerificadorEnlaces
from crianzapp.application.content.alt_text import DescriptorImagenes
from crianzapp.application.content.biblioteca import Biblioteca
from crianzapp.application.content.editorial import Editorial
from crianzapp.application.dashboard.metricas import FuenteTablero
from crianzapp.application.identity.cuentas import Identidad
from crianzapp.application.privacy.consentimiento import Consentimiento
from crianzapp.config import Configuracion, ConfiguracionInvalida, Entorno, cargar_configuracion
from crianzapp.domain.identity.modelo import SesionAutorizada
from crianzapp.infrastructure.archivos import AlmacenLocal
from crianzapp.infrastructure.booster import EnlacesBooster
from crianzapp.infrastructure.credenciales import Argon2id, CorreoSintetico
from crianzapp.infrastructure.db import registrar as registrar_base_de_datos
from crianzapp.infrastructure.db.asistente import TurnosPostgres
from crianzapp.infrastructure.db.auditoria import AuditoriaPostgres
from crianzapp.infrastructure.db.checkins import ActividadPostgres
from crianzapp.infrastructure.db.consentimiento import ConsentimientosPostgres
from crianzapp.infrastructure.db.contenido import ContenidoPostgres
from crianzapp.infrastructure.db.cuotas import CuotasPostgres
from crianzapp.infrastructure.db.editorial import EditorialPostgres, recurso_publico
from crianzapp.infrastructure.db.estudio import EstudioPostgres, OperadorGrants
from crianzapp.infrastructure.db.identidad import IdentidadPostgres
from crianzapp.infrastructure.db.programa import CatalogoProgramaPostgres
from crianzapp.infrastructure.db.senales import SenalesPostgres
from crianzapp.infrastructure.esquema_onboarding import cargar_esquema
from crianzapp.presentation import registrar as registrar_presentacion
from crianzapp.presentation.asistente import registrar as registrar_asistente
from crianzapp.presentation.auth import registrar as registrar_identidad
from crianzapp.presentation.authz import registrar as registrar_autorizacion
from crianzapp.presentation.biblioteca import registrar as registrar_biblioteca
from crianzapp.presentation.checkins import registrar as registrar_checkins
from crianzapp.presentation.editorial import registrar as registrar_editorial
from crianzapp.presentation.fase4 import FuenteMuro, registrar_booster, registrar_muro
from crianzapp.presentation.salud import registrar as registrar_salud
from crianzapp.presentation.seguridad import registrar as registrar_seguridad
from crianzapp.presentation.senales import registrar as registrar_senales
from crianzapp.presentation.trazabilidad import registrar as registrar_trazabilidad
from crianzapp.presentation.trazabilidad import request_id

CLAVE_CONFIGURACION = "crianzapp.configuracion"
CLAVE_ESQUEMA_ONBOARDING = "crianzapp.esquema_onboarding"
# Caracterización de SUP-05 que se entrega con el código (borrador hasta la firma).
RUTA_ESQUEMA_ONBOARDING = Path(__file__).parent / "recursos" / "onboarding" / "caracterizacion.yaml"


class _PorDefecto(Enum):
    VALOR = "por_defecto"


# Sin pasar el argumento: el YAML y el catálogo de PostgreSQL del repositorio.
# Pasar None explícitamente los desactiva (lo usan las pruebas de S4).
POR_DEFECTO: Final = _PorDefecto.VALOR

# Las imágenes slim no traen /etc/mime.types: sin esto, la fuente se serviría como
# application/octet-stream. Se registra aquí para no depender del sistema.
mimetypes.add_type("font/woff2", ".woff2")


def create_app(
    configuracion: Configuracion | None = None,
    *,
    esquema: Esquema | _PorDefecto | None = POR_DEFECTO,
    catalogo_programa: CatalogoPrograma | _PorDefecto | None = POR_DEFECTO,
    asistente: AssistantPort | None = None,
    tablero: FuenteTablero | None = None,
    simulador: bool = False,
    muro: FuenteMuro | None = None,
    booster: tuple[VerificadorEnlaces, RegistroClics] | None = None,
    vision: DescriptorImagenes | None = None,
    booster_enlaces: EnlacesBooster | None = None,
    muro_postgres: bool = False,
) -> Flask:
    """Crea una aplicación nueva. Sin argumento, lee y valida las variables de entorno.

    Cada llamada devuelve una instancia independiente: no hay estado global
    entre aplicaciones, así que las pruebas pueden crear varias.
    """
    configuracion = configuracion or cargar_configuracion()
    _exigir_entorno_aislado(
        configuracion.entorno,
        asistente=asistente is not None,
        tablero=tablero is not None or configuracion.tablero_postgres,
        simulador=simulador,
        muro=muro is not None or muro_postgres,
        booster=booster is not None or booster_enlaces is not None,
        vision=vision is not None,
    )

    if booster_enlaces is not None and any(
        c.clave == configuracion.secret_key.encode() for c in booster_enlaces.claves.values()
    ):
        raise ConfiguracionInvalida(["Los boosters requieren una clave distinta de SECRET_KEY."])

    # El nombre del paquete hace que Flask use crianzapp/templates y crianzapp/static.
    app = Flask("crianzapp")
    app.config.update(configuracion.para_flask())
    app.extensions[CLAVE_CONFIGURACION] = configuracion

    registrar_salud(app)
    registrar_trazabilidad(app)
    registrar_seguridad(app, configuracion)  # cabeceras, CSP, CSRF
    base = registrar_base_de_datos(app, configuracion.database_url)

    def correlacion() -> UUID:
        return UUID(request_id()) if has_request_context() else uuid4()

    synthetic = configuracion.entorno is Entorno.PRUEBAS
    senales = SenalesPostgres(base.motor, synthetic) if synthetic else None
    actividad = (
        ActividadPostgres(
            base.motor,
            synthetic,
            configuracion.secret_key,
            senales.evaluar_estres if senales else None,
            configuracion.zona_horaria,
        )
        if configuracion.entorno in (Entorno.DESARROLLO, Entorno.PRUEBAS)
        else None
    )
    cuentas = IdentidadPostgres(base.motor, correlacion, actividad.inicio if actividad else None)
    auditoria = AuditoriaPostgres(base.motor)
    correo = CorreoSintetico("http://localhost") if synthetic else None
    if correo is not None:
        app.extensions["crianzapp.correo_sintetico"] = correo
    identidad = Identidad(cuentas, Argon2id(), correo, configuracion.sesion_absoluta)
    consentimiento = Consentimiento(ConsentimientosPostgres(base.motor, correlacion), synthetic=synthetic)
    registrar_identidad(
        app,
        identidad,
        cuentas,
        consentimiento,
        configuracion.sesion_inactividad,
        configuracion.limite_ip,
        configuracion.intentos_progresivos,
        auditoria,
        actividad.ofrecer_inicio if actividad else None,
    )
    if synthetic:
        from crianzapp.infrastructure.db.apoyo import ApoyoPostgres
        from crianzapp.presentation.apoyo import registrar as registrar_apoyo
        from crianzapp.presentation.privacidad import registrar as registrar_privacidad

        registrar_privacidad(app, base.motor, configuracion.zona_horaria)
        registrar_apoyo(app, ApoyoPostgres(base.motor))
    if esquema is POR_DEFECTO:
        esquema = cargar_esquema(RUTA_ESQUEMA_ONBOARDING)
    if catalogo_programa is POR_DEFECTO:
        catalogo_programa = CatalogoProgramaPostgres(base.motor)
    app.extensions[CLAVE_ESQUEMA_ONBOARDING] = esquema
    estudio = SeguridadEstudio(EstudioPostgres(base.motor), esquema, synthetic=synthetic)
    registrar_autorizacion(app, estudio, OperadorGrants(base.motor), catalogo_programa)
    registrar_presentacion(app)  # capa de presentación (Mariana)
    almacen = AlmacenLocal(configuracion.archivos_dir) if configuracion.archivos_dir else None

    def recurso_de(recurso: UUID) -> tuple[Any, bool] | None:
        return recurso_publico(base.motor, recurso)

    contenido = ContenidoPostgres(base.motor, actividad.completado if actividad else None)
    registrar_biblioteca(
        app, Biblioteca(contenido), consentimiento, almacen, recurso_de, actividad.abrir_modulo if actividad else None
    )
    if actividad is not None:
        registrar_checkins(app, actividad)
    if senales is not None:
        registrar_senales(app, senales)
        from crianzapp.infrastructure.db.exportacion import ExportacionesPostgres
        from crianzapp.infrastructure.db.instrumentos import InstrumentosPostgres
        from crianzapp.presentation.instrumentos import registrar as registrar_instrumentos

        registrar_instrumentos(
            app,
            InstrumentosPostgres(base.motor, synthetic),
            ExportacionesPostgres(base.motor, synthetic, configuracion.secret_key),
        )
    if synthetic:
        from crianzapp.domain.gimnasio.banco import cargar as cargar_gimnasio
        from crianzapp.infrastructure.db.gimnasio import GimnasioPostgres
        from crianzapp.presentation.gimnasio import registrar as registrar_gimnasio

        registrar_gimnasio(app, GimnasioPostgres(base.motor, cargar_gimnasio(), synthetic, configuracion.zona_horaria))
    registrar_editorial(app, Editorial(EditorialPostgres(base.motor), almacen, vision), almacen, recurso_de)
    # Sin asistente inyectado, el chat se muestra como no disponible (ADR-010): se habilita
    # cuando estén los controles de Julián (rate limit, cuota, redacción, lista blanca).
    chat = None
    if asistente is not None:
        from crianzapp.infrastructure.content.recomendador import RecomendadorLexico
        from crianzapp.infrastructure.knowledge.clasificador_principios import ClasificadorCentroides

        repositorio = ContenidoPostgres(base.motor)
        biblioteca = Biblioteca(repositorio)

        def vistos(account: UUID) -> frozenset[str]:
            completados = biblioteca.completados(account)
            return frozenset(m.item.slug for m in biblioteca.todos() if m.item.id in completados)

        chat = Chat(
            asistente,
            HistorialTTL(),
            TurnosPostgres(base.motor),
            recomendador=RecomendadorLexico(repositorio),
            clasificador=ClasificadorCentroides.desde_archivo(),
            vistos=vistos,
            senales=senales,
        )

    def sesion_vigente(sesion: SesionAutorizada) -> bool:
        with cuentas.transaction() as tx:
            cuenta = tx.account(id=sesion.account_id)
            return cuenta is not None and cuenta.habilitada and tx.session_valid(sesion)

    registrar_asistente(app, chat, consentimiento, CuotasPostgres(base.motor), sesion_vigente)
    if simulador:  # fase 4, detrás de bandera (ADR-008, ADR-011)
        from crianzapp.infrastructure.db.practicas import PracticasPostgres
        from crianzapp.infrastructure.simulador import cargar as cargar_escenarios
        from crianzapp.presentation.simulador import registrar as registrar_simulador

        version, borrador, escenarios = cargar_escenarios()
        practicas = PracticasPostgres(base.motor, version, synthetic, configuracion.secret_key, senales)
        registrar_simulador(
            app, escenarios, consentimiento, borrador, practicas, cuentas, configuracion.secret_key.encode()
        )
    if muro_postgres:
        from crianzapp.infrastructure.db.muro import MuroPostgres
        from crianzapp.presentation.muro import registrar as registrar_muro_postgres

        registrar_muro_postgres(
            app,
            MuroPostgres(base.motor, synthetic, configuracion.secret_key, configuracion.zona_horaria),
            cuentas,
            configuracion.secret_key.encode(),
        )
    elif muro is not None:  # fase 4, detrás de bandera (ADR-008)
        registrar_muro(app, muro, consentimiento)
    if booster_enlaces is not None:
        from crianzapp.infrastructure.db.booster import ClicsPostgres

        registrar_booster(app, booster_enlaces, ClicsPostgres(base.motor, synthetic))
    elif booster is not None:
        registrar_booster(app, *booster)
    if configuracion.tablero_postgres:
        from crianzapp.infrastructure.db.tablero import TableroPostgres
        from crianzapp.presentation.tablero_estudio import registrar as registrar_tablero_estudio

        registrar_tablero_estudio(app, TableroPostgres(base.motor, synthetic, configuracion.zona_horaria))
    elif tablero is not None:
        from crianzapp.presentation.tablero import registrar as registrar_tablero

        registrar_tablero(app, tablero, zona=configuracion.zona_horaria)
    _registrar_comandos(app)
    return app


# Piezas restringidas a desarrollo y pruebas mientras se completan las dependencias y
# aprobaciones de cada función. La activación requiere su validación y pruebas en el
# entorno autorizado. Ver «Funcionalidades deshabilitadas o sintéticas» en el estado del plan.
PENDIENTES_DE_CONTROLES: Final = {
    "asistente": (
        "S9: validar el escalamiento y confirmar un equipo de atención, junto con las aprobaciones de "
        "corpus (SUP-20), ADR-010, protocolo (SUP-18) y claves rotadas"
    ),
    "tablero": "la validación del corte agregado, la autorización del piloto y el aval institucional",
    "simulador": "la revisión de los escenarios y del ADR-011 (SUP-12) antes del piloto",
    "muro": "la aprobación de SUP-11 y las políticas de moderación",
    "booster": "validar SUP-09, custodia de claves y redacción en la infraestructura de despliegue",
    "vision": "S6: lista blanca de salida, timeouts y presupuesto para el proveedor de visión",
}


def _exigir_entorno_aislado(entorno: Entorno, **solicitadas: bool) -> None:
    """Falla cerrado si staging o producción reciben una pieza sin sus controles.

    Gunicorn usa `create_app()` sin argumentos, así que hoy ninguna se registra allí; esta
    guarda evita que una inyección accidental (o un script de demo mal apuntado) la exponga.
    """
    if entorno in (Entorno.DESARROLLO, Entorno.PRUEBAS):
        return
    problemas = [
        f"{nombre}: no se habilita en {entorno.value} hasta {PENDIENTES_DE_CONTROLES[nombre]}."
        for nombre, pedida in solicitadas.items()
        if pedida
    ]
    if problemas:
        raise ConfiguracionInvalida(problemas)


def configuracion_de(app: Flask) -> Configuracion:
    return cast(Configuracion, app.extensions[CLAVE_CONFIGURACION])


def _registrar_comandos(app: Flask) -> None:
    from crianzapp.presentation.cli_estudio import registrar as registrar_cli_estudio

    registrar_cli_estudio(app, lambda: configuracion_de(app).entorno, lambda: configuracion_de(app).zona_horaria)

    @app.cli.command("verificar")
    def verificar() -> None:
        """Muestra el entorno y la base configurada (sin credenciales) y si la app está lista."""
        from crianzapp.presentation.salud import comprobar_dependencias

        configuracion = configuracion_de(app)
        click.echo(f"Entorno: {configuracion.entorno.value}")
        click.echo(f"Base de datos: {configuracion.database_url_sin_credenciales}")
        fallidas = comprobar_dependencias(app)
        if fallidas:
            raise click.ClickException("No está lista: " + ", ".join(fallidas))
        click.echo("Lista.")

    @app.cli.command("sembrar-programa")
    @click.option("--semilla", default=42, show_default=True)
    def sembrar_programa_cmd(semilla: int) -> None:
        """Siembra cohortes y sesiones sintéticas (solo desarrollo y pruebas; usar con el rol de migraciones)."""
        from crianzapp.infrastructure.db import base_de_datos
        from crianzapp.sinteticos.sembrado import sembrar_programa

        configuracion = configuracion_de(app)
        if configuracion.entorno not in (Entorno.DESARROLLO, Entorno.PRUEBAS):
            raise click.ClickException("Los datos sintéticos solo se siembran en desarrollo o pruebas (SUP-19).")
        resumen = sembrar_programa(base_de_datos(app).motor, semilla=semilla)
        click.echo(f"Sembradas {resumen['cohortes']} cohortes y {resumen['sesiones']} sesiones.")

    @app.cli.command("sembrar-contenido")
    def sembrar_contenido_cmd() -> None:
        """Publica los 3 micro-módulos de ejemplo (solo desarrollo y pruebas; rol de migraciones)."""
        from crianzapp.infrastructure.db import base_de_datos
        from crianzapp.sinteticos.contenido_ejemplo import sembrar_contenido

        if configuracion_de(app).entorno not in (Entorno.DESARROLLO, Entorno.PRUEBAS):
            raise click.ClickException("El contenido de ejemplo solo se siembra en desarrollo o pruebas.")
        click.echo(f"Sembrados {sembrar_contenido(base_de_datos(app).motor)} módulos de ejemplo.")

    corpus = click.Group("corpus", help="Gobernanza del corpus del asistente (M3).")
    app.cli.add_command(corpus)

    @corpus.command("verificar")
    @click.option("--corpus", "ruta", type=click.Path(file_okay=False, path_type=Path), envvar="CRIANZAPP_CORPUS_DIR")
    def corpus_verificar(ruta: Path | None) -> None:
        """Compara registro.json con los archivos: aprobados, retirados, pendientes y alterados."""
        from crianzapp.infrastructure.knowledge.registro import RegistroInvalido, verificar

        if ruta is None:
            raise click.ClickException("Indica --corpus o CRIANZAPP_CORPUS_DIR.")
        try:
            informe = verificar(ruta)
        except RegistroInvalido as error:
            raise click.ClickException(str(error)) from error
        click.echo(
            f"Aprobados: {len(informe.aprobados)}  Retirados: {len(informe.retirados)}  "
            f"Pendientes: {len(informe.pendientes)}  Sin registrar: {len(informe.sin_registrar)}"
        )
        for nombre in informe.alterados + informe.faltantes:
            click.echo(f"ALTERADO O FALTANTE: {nombre}")
        if not informe.valido:
            raise click.ClickException("El corpus no coincide con el registro.")

    @corpus.command("rebuild")
    @click.option("--corpus", "ruta", type=click.Path(file_okay=False, path_type=Path), envvar="CRIANZAPP_CORPUS_DIR")
    @click.option("--indice", type=click.Path(file_okay=False, path_type=Path), envvar="CRIANZAPP_INDICE_DIR")
    @click.option("--sin-vectores", is_flag=True, help="Solo BM25 (sin descargar el modelo de embeddings).")
    def corpus_rebuild(ruta: Path | None, indice: Path | None, sin_vectores: bool) -> None:
        """Reconstruye el índice solo con documentos aprobados y escribe manifiesto_indice.json."""
        from crianzapp.infrastructure.knowledge.registro import CorpusAlterado, RegistroInvalido, reconstruir

        if ruta is None or indice is None:
            raise click.ClickException("Indica --corpus e --indice (o CRIANZAPP_CORPUS_DIR y CRIANZAPP_INDICE_DIR).")
        try:
            _base, manifiesto = reconstruir(ruta, indice, usar_vectores=not sin_vectores)
        except (CorpusAlterado, RegistroInvalido) as error:
            raise click.ClickException(str(error)) from error
        click.echo(
            f"Índice {manifiesto['huella'][:12]}: {len(manifiesto['documentos'])} documentos, "
            f"{manifiesto['fragmentos']} fragmentos, vectores={manifiesto['vectores']}."
        )

    @app.cli.command("proponer-alt-text")
    @click.argument("imagen", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--titulo", required=True, help="Título de la infografía, como contexto para el modelo.")
    def proponer_alt_text_cmd(imagen: Path, titulo: str) -> None:
        """Propone un alt-text con visión. Es una PROPUESTA: el equipo editorial la aprueba o corrige."""
        import mimetypes as tipos
        import os

        from crianzapp.application.content.alt_text import ImagenNoAdmitida, proponer
        from crianzapp.infrastructure.llm.vision import DescriptorGroq

        clave = os.environ.get("GROQ_API_KEY", "")
        if not clave:
            raise click.ClickException("Falta GROQ_API_KEY en el entorno.")
        tipo = tipos.guess_type(imagen.name)[0] or ""
        try:
            propuesta = proponer(DescriptorGroq(clave), imagen.read_bytes(), tipo, titulo)
        except ImagenNoAdmitida as error:
            raise click.ClickException(str(error)) from error
        click.echo(f"Propuesta ({propuesta.modelo}), pendiente de revisión humana:\n{propuesta.texto}")
