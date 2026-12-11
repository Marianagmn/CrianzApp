"""Casos de uso del flujo editorial (RF-17) y de los recursos subidos (S5).

Cada operación abre una transacción, vuelve a comprobar la sesión y los roles editoriales de la
cuenta **dentro** de ella, bloquea el ítem (las publicaciones concurrentes se serializan), aplica
las reglas de `domain.content.editorial` y deja la transición y un evento de auditoría. La base
repite las reglas críticas con un disparador (0009).
"""

from __future__ import annotations

import secrets
from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, replace
from typing import Any, Protocol
from uuid import UUID, uuid4

from crianzapp.application.audit.eventos import Accion as AccionAuditoria
from crianzapp.application.audit.eventos import Evento, Objeto
from crianzapp.application.content.alt_text import DescriptorImagenes, con_propuesta, proponer, revisar
from crianzapp.application.content.archivos import AlmacenArchivos, ArchivoValidado, validar
from crianzapp.domain.authorization.modelo import Rol
from crianzapp.domain.content.editorial import ROLES_EDITORIALES, Accion, SinPermisoEditorial, autorizar, editable
from crianzapp.domain.content.modelo import (
    Bloque,
    ContenidoInvalido,
    ContentItem,
    ContentVersion,
    Estado,
    Infografia,
    Principio,
    bloque_desde_dict,
    con_bloques,
)
from crianzapp.domain.identity.modelo import SesionAutorizada


class NoEncontrado(Exception):
    pass


class NoPublicable(Exception):
    def __init__(self, problemas: Sequence[str]) -> None:
        self.problemas = list(problemas)
        super().__init__("; ".join(problemas))


@dataclass(frozen=True)
class VersionEditorial:
    item: ContentItem
    version: ContentVersion
    autor: UUID | None
    nota: str | None


@dataclass(frozen=True)
class Recurso:
    id: UUID
    clave: str
    tipo: str
    bytes: int
    sha256: str
    nombre: str


class EditorialTx(Protocol):
    def roles(self, session: SesionAutorizada) -> frozenset[Rol] | None: ...
    def bloquear_item(self, item: UUID) -> None: ...
    def item_por_slug(self, slug: str) -> ContentItem | None: ...
    def crear_item(self, item: ContentItem) -> None: ...
    def version(self, version: UUID) -> VersionEditorial | None: ...
    def ultima_version(self, item: UUID) -> ContentVersion | None: ...
    def publicada(self, item: UUID) -> ContentVersion | None: ...
    def insertar_version(self, version: ContentVersion, autor: UUID) -> None: ...
    def actualizar_contenido(self, version: ContentVersion) -> None: ...
    def cambiar_estado(self, version: UUID, estado: Estado, nota: str | None) -> None: ...
    def transicion(
        self, version: UUID, accion: str, desde: Estado | None, hacia: Estado, actor: UUID, rol: Rol, nota: str | None
    ) -> None: ...
    def guardar_recurso(self, recurso: Recurso, actor: UUID) -> None: ...
    def recurso(self, recurso: UUID) -> Recurso | None: ...
    def audit(self, event: Evento) -> None: ...


class RepositorioEditorial(Protocol):
    def transaction(self) -> AbstractContextManager[EditorialTx]: ...
    def versiones(self) -> Sequence[VersionEditorial]: ...


def bloques_de(datos: object) -> tuple[Bloque, ...]:
    if not isinstance(datos, list) or len(datos) > 40:
        raise ContenidoInvalido("bloques: lista de hasta 40")
    return tuple(bloque_desde_dict(b) if isinstance(b, Mapping) else _invalido() for b in datos)


def _invalido() -> Bloque:
    raise ContenidoInvalido("bloque: debe ser un objeto")


class Editorial:
    def __init__(
        self,
        repositorio: RepositorioEditorial,
        almacen: AlmacenArchivos | None = None,
        descriptor: DescriptorImagenes | None = None,
    ) -> None:
        self.repositorio = repositorio
        self.almacen = almacen
        self.descriptor = descriptor

    # --- lectura ---------------------------------------------------------------------
    def roles(self, session: SesionAutorizada) -> frozenset[Rol]:
        with self.repositorio.transaction() as tx:
            return self._roles(tx, session)

    def listar(self, session: SesionAutorizada) -> Sequence[VersionEditorial]:
        self.roles(session)
        return self.repositorio.versiones()

    def ver(self, session: SesionAutorizada, version: UUID) -> VersionEditorial:
        with self.repositorio.transaction() as tx:
            self._roles(tx, session)
            encontrada = tx.version(version)
            if encontrada is None:
                raise NoEncontrado
            return encontrada

    # --- autoría -----------------------------------------------------------------------
    def crear(
        self, session: SesionAutorizada, request: UUID, slug: str, principio: str, datos: Mapping[str, Any]
    ) -> VersionEditorial:
        with self.repositorio.transaction() as tx:
            self._exigir(tx, session, Rol.CONTENT_EDITOR)
            if tx.item_por_slug(slug) is not None:
                raise ContenidoInvalido("slug: ya existe")
            try:
                item = ContentItem(uuid4(), slug, Principio(principio), 0)
            except ValueError as error:
                raise ContenidoInvalido("principio inválido") from error
            version = self._version_desde(item.id, 1, datos)
            tx.crear_item(item)
            tx.insertar_version(version, session.account_id)
            self._registrar(tx, session, request, version.id, "crear", None, Estado.BORRADOR, Rol.CONTENT_EDITOR)
            return VersionEditorial(item, version, session.account_id, None)

    def nueva_version(self, session: SesionAutorizada, request: UUID, item: UUID) -> VersionEditorial:
        with self.repositorio.transaction() as tx:
            self._exigir(tx, session, Rol.CONTENT_EDITOR)
            tx.bloquear_item(item)
            ultima = tx.ultima_version(item)
            if ultima is None:
                raise NoEncontrado
            nueva = replace(ultima, id=uuid4(), numero=ultima.numero + 1, estado=Estado.BORRADOR, publicada_en=None)
            tx.insertar_version(nueva, session.account_id)
            self._registrar(tx, session, request, nueva.id, "crear", None, Estado.BORRADOR, Rol.CONTENT_EDITOR)
            encontrada = tx.version(nueva.id)
            assert encontrada is not None  # noqa: S101  # nosec B101
            return encontrada

    def editar(self, session: SesionAutorizada, request: UUID, version: UUID, datos: Mapping[str, Any]) -> None:
        with self.repositorio.transaction() as tx:
            self._exigir(tx, session, Rol.CONTENT_EDITOR)
            actual = self._editable(tx, version)
            tx.actualizar_contenido(self._version_desde(actual.item.id, actual.version.numero, datos, actual.version))
            self._auditar(tx, session, request, AccionAuditoria.CONTENT_EDIT, version)

    def revisar_alt_text(
        self, session: SesionAutorizada, request: UUID, version: UUID, indice: int, texto: str
    ) -> None:
        """Una persona aprueba (mismo texto) o corrige la propuesta del modelo (WCAG 1.1.1)."""
        with self.repositorio.transaction() as tx:
            roles = self._roles(tx, session)
            if not roles & {Rol.CONTENT_EDITOR, Rol.CONTENT_REVIEWER}:
                raise SinPermisoEditorial("revisar alt-text exige autoría o revisión")
            actual = self._editable(tx, version)
            bloques = list(actual.version.bloques)
            infografia = self._infografia(bloques, indice)
            bloques[indice] = revisar(infografia, texto)
            tx.actualizar_contenido(con_bloques(actual.version, bloques))
            self._auditar(tx, session, request, AccionAuditoria.CONTENT_EDIT, version)

    def proponer_alt_text(self, session: SesionAutorizada, request: UUID, version: UUID, indice: int) -> str:
        """Pide la propuesta al modelo de visión. Queda como «propuesto»: nunca se publica sola."""
        if self.descriptor is None or self.almacen is None:
            raise NoDisponible
        with self.repositorio.transaction() as tx:
            self._exigir(tx, session, Rol.CONTENT_EDITOR)
            actual = self._editable(tx, version)
            bloques = list(actual.version.bloques)
            infografia = self._infografia(bloques, indice)
            recurso = tx.recurso(_id_de_recurso(infografia.recurso))
            if recurso is None or not recurso.tipo.startswith("image/"):
                raise ContenidoInvalido("la infografía no tiene una imagen subida")
            imagen = self.almacen.leer(recurso.clave)
        propuesta = proponer(self.descriptor, imagen, recurso.tipo, infografia.titulo)  # fuera de la transacción
        with self.repositorio.transaction() as tx:
            self._exigir(tx, session, Rol.CONTENT_EDITOR)
            actual = self._editable(tx, version)
            bloques = list(actual.version.bloques)
            bloques[indice] = con_propuesta(self._infografia(bloques, indice), propuesta)
            tx.actualizar_contenido(con_bloques(actual.version, bloques))
            self._auditar(tx, session, request, AccionAuditoria.CONTENT_EDIT, version)
        return propuesta.texto

    # --- flujo -------------------------------------------------------------------------
    def transicion(
        self, session: SesionAutorizada, request: UUID, version: UUID, accion: Accion, nota: str | None = None
    ) -> Estado:
        if nota is not None and len(nota) > 500:
            raise ContenidoInvalido("nota: hasta 500 caracteres")
        with self.repositorio.transaction() as tx:
            roles = self._roles(tx, session)
            actual = tx.version(version)
            if actual is None:
                raise NoEncontrado
            tx.bloquear_item(actual.item.id)
            actual = tx.version(version)  # releer con el ítem bloqueado
            assert actual is not None  # noqa: S101  # nosec B101
            regla = autorizar(accion, actual.version.estado, roles, session.account_id, actual.autor)
            if accion is Accion.PUBLICAR:
                problemas = actual.version.problemas_para_publicar()
                if problemas:
                    raise NoPublicable(problemas)
                anterior = tx.publicada(actual.item.id)
                if anterior is not None:
                    tx.cambiar_estado(anterior.id, Estado.RETIRADA, None)
                    self._registrar(
                        tx, session, request, anterior.id, "retiro_por_nueva_version",
                        Estado.PUBLICADA, Estado.RETIRADA, regla.rol,
                    )  # fmt: skip
            tx.cambiar_estado(version, regla.hacia, nota if accion is Accion.SOLICITAR_CAMBIOS else None)
            self._registrar(tx, session, request, version, accion.value, regla.desde, regla.hacia, regla.rol, nota)
            return regla.hacia

    # --- recursos ------------------------------------------------------------------------
    def subir(self, session: SesionAutorizada, request: UUID, datos: bytes, nombre: str, tipo: str) -> Recurso:
        if self.almacen is None:
            raise NoDisponible
        validado: ArchivoValidado = validar(datos, nombre, tipo)
        with self.repositorio.transaction() as tx:
            self._exigir(tx, session, Rol.CONTENT_EDITOR)
            recurso = Recurso(
                uuid4(), secrets.token_hex(16), validado.tipo, validado.bytes, validado.sha256, validado.nombre
            )
            self.almacen.guardar(recurso.clave, datos)
            try:
                tx.guardar_recurso(recurso, session.account_id)
                tx.audit(
                    Evento(
                        AccionAuditoria.CONTENT_UPLOAD, Objeto.CONTENT_ASSET, session.account_id, request,
                        recurso.id, Rol.CONTENT_EDITOR.value,
                    )
                )  # fmt: skip
            except BaseException:
                self.almacen.borrar(recurso.clave)  # sin metadatos no queda un archivo huérfano
                raise
            return recurso

    # --- auxiliares -----------------------------------------------------------------------
    def _roles(self, tx: EditorialTx, session: SesionAutorizada) -> frozenset[Rol]:
        roles = tx.roles(session)
        if roles is None or not roles & ROLES_EDITORIALES:
            raise SinPermisoEditorial("sin rol editorial")
        return roles

    def _exigir(self, tx: EditorialTx, session: SesionAutorizada, rol: Rol) -> None:
        if rol not in self._roles(tx, session):
            raise SinPermisoEditorial(f"exige {rol.value}")

    def _editable(self, tx: EditorialTx, version: UUID) -> VersionEditorial:
        actual = tx.version(version)
        if actual is None:
            raise NoEncontrado
        tx.bloquear_item(actual.item.id)
        actual = tx.version(version)
        assert actual is not None  # noqa: S101  # nosec B101
        if not editable(actual.version.estado):
            raise VersionNoEditable
        return actual

    @staticmethod
    def _infografia(bloques: Sequence[Bloque], indice: int) -> Infografia:
        if not 0 <= indice < len(bloques) or not isinstance(bloques[indice], Infografia):
            raise ContenidoInvalido("el bloque indicado no es una infografía")
        bloque = bloques[indice]
        assert isinstance(bloque, Infografia)  # noqa: S101  # nosec B101
        return bloque

    @staticmethod
    def _version_desde(
        item: UUID, numero: int, datos: Mapping[str, Any], base: ContentVersion | None = None
    ) -> ContentVersion:
        if set(datos) - {"titulo", "descripcion", "minutos", "bloques"}:
            raise ContenidoInvalido("campos desconocidos")
        minutos = datos.get("minutos")
        if not isinstance(minutos, int) or isinstance(minutos, bool) or not 1 <= minutos <= 60:
            raise ContenidoInvalido("minutos: entero de 1 a 60")
        return ContentVersion(
            id=base.id if base else uuid4(),
            item_id=item,
            numero=numero,
            estado=Estado.BORRADOR,
            titulo=datos.get("titulo"),  # type: ignore[arg-type]  # lo valida ContentVersion
            descripcion=datos.get("descripcion"),  # type: ignore[arg-type]
            minutos=minutos,
            bloques=bloques_de(datos.get("bloques")),
        )

    def _registrar(
        self,
        tx: EditorialTx,
        session: SesionAutorizada,
        request: UUID,
        version: UUID,
        accion: str,
        desde: Estado | None,
        hacia: Estado,
        rol: Rol,
        nota: str | None = None,
    ) -> None:
        tx.transicion(version, accion, desde, hacia, session.account_id, rol, nota)
        tx.audit(
            Evento(
                AccionAuditoria.CONTENT_TRANSITION,
                Objeto.CONTENT_VERSION,
                session.account_id,
                request,
                version,
                rol.value,
            )
        )

    @staticmethod
    def _auditar(
        tx: EditorialTx, session: SesionAutorizada, request: UUID, accion: AccionAuditoria, version: UUID
    ) -> None:
        tx.audit(Evento(accion, Objeto.CONTENT_VERSION, session.account_id, request, version, Rol.CONTENT_EDITOR.value))


class VersionNoEditable(Exception):
    """Solo los borradores se editan (409)."""


class NoDisponible(Exception):
    """Sin almacén o sin modelo de visión configurado (503)."""


def _id_de_recurso(clave: str) -> UUID:
    """Las infografías subidas se referencian como `archivos/<uuid>.<ext>`."""
    if not clave.startswith("archivos/"):
        raise ContenidoInvalido("la infografía no usa un recurso subido")
    try:
        return UUID(clave.removeprefix("archivos/").rsplit(".", 1)[0])
    except ValueError as error:
        raise ContenidoInvalido("recurso inválido") from error


def clave_de_recurso(recurso: Recurso) -> str:
    extension = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "application/pdf": "pdf"}[recurso.tipo]
    return f"archivos/{recurso.id}.{extension}"
