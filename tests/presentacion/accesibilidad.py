"""Verificador estático de accesibilidad sobre el HTML renderizado.

No reemplaza a axe-core con Playwright (lo que no ve: contraste calculado en
el navegador, orden de foco real, lectores de pantalla). Cubre lo estructural
que se puede comprobar en cada prueba, sin navegador y en milisegundos:
idioma, título, un solo h1, niveles sin saltos, enlace de salto, landmarks,
textos alternativos, nombres accesibles, ids únicos y nada en línea que la
CSP vaya a bloquear.
"""

from __future__ import annotations

import itertools
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser

_LANDMARKS = ("header", "nav", "main", "footer")
_INTERACTIVOS = ("a", "button")


@dataclass
class _Elemento:
    tag: str
    attrs: dict[str, str | None]
    texto: list[str] = field(default_factory=list)


class _Analizador(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lang: str | None = None
        self.titulo = ""
        self.encabezados: list[tuple[int, str]] = []
        self.ids: list[str] = []
        self.landmarks: list[_Elemento] = []
        self.interactivos: list[_Elemento] = []
        self.imagenes: list[dict] = []
        self.en_linea: list[str] = []
        self._abiertos: list[_Elemento] = []
        self._en_titulo = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self._en_titulo = True
        if a.get("id"):
            self.ids.append(a["id"])
        if "style" in a:
            self.en_linea.append(f"atributo style en <{tag}>")
        if any(nombre.startswith("on") for nombre in a):
            self.en_linea.append(f"manejador de evento en <{tag}>")
        if tag == "script" and not a.get("src"):
            self.en_linea.append("<script> en línea")
        if tag == "style":
            self.en_linea.append("<style> en línea")
        if tag == "img":
            self.imagenes.append(a)
        elemento = _Elemento(tag, a)
        if tag in _LANDMARKS:
            self.landmarks.append(elemento)
        if tag in _INTERACTIVOS or tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            if tag in _INTERACTIVOS:
                self.interactivos.append(elemento)
            self._abiertos.append(elemento)

    def handle_endtag(self, tag):
        if tag == "title":
            self._en_titulo = False
        for i in range(len(self._abiertos) - 1, -1, -1):
            if self._abiertos[i].tag == tag:
                elemento = self._abiertos.pop(i)
                if tag.startswith("h") and tag[1:].isdigit():
                    self.encabezados.append((int(tag[1]), " ".join("".join(elemento.texto).split())))
                break

    def handle_data(self, data):
        if self._en_titulo:
            self.titulo += data
        for elemento in self._abiertos:
            elemento.texto.append(data)


def problemas(html: str) -> list[str]:
    """Lista de problemas encontrados; vacía si la página pasa."""
    a = _Analizador()
    a.feed(html)
    encontrados: list[str] = []

    if not a.lang or not a.lang.startswith("es"):
        encontrados.append(f"<html lang> debe ser español, es {a.lang!r}")
    if not a.titulo.strip() or a.titulo.strip().startswith("·"):
        encontrados.append("la página no tiene <title> propio")

    niveles = [nivel for nivel, _ in a.encabezados]
    if niveles.count(1) != 1:
        encontrados.append(f"debe haber exactamente un <h1>, hay {niveles.count(1)}")
    for anterior, actual in itertools.pairwise(niveles):
        if actual > anterior + 1:
            encontrados.append(f"salto de encabezado h{anterior} → h{actual}")
    for nivel, texto in a.encabezados:
        if not texto:
            encontrados.append(f"<h{nivel}> vacío")

    repetidos = [i for i, n in Counter(a.ids).items() if n > 1]
    if repetidos:
        encontrados.append(f"ids repetidos: {repetidos}")

    conteo = Counter(e.tag for e in a.landmarks)
    for tag in ("header", "main", "footer"):
        if conteo[tag] != 1:
            encontrados.append(f"debe haber un <{tag}>, hay {conteo[tag]}")
    for nav in (e for e in a.landmarks if e.tag == "nav"):
        if not nav.attrs.get("aria-label"):
            encontrados.append("<nav> sin aria-label")
    main = next((e for e in a.landmarks if e.tag == "main"), None)

    enlaces = [e for e in a.interactivos if e.tag == "a"]
    if not enlaces or enlaces[0].attrs.get("href") != "#contenido":
        encontrados.append("el primer enlace debe ser «Saltar al contenido» (#contenido)")
    if main is None or main.attrs.get("id") != "contenido":
        encontrados.append('<main> debe tener id="contenido" para el enlace de salto')

    for elemento in a.interactivos:
        nombre = " ".join("".join(elemento.texto).split()) or elemento.attrs.get("aria-label")
        if not nombre:
            encontrados.append(f"<{elemento.tag}> sin nombre accesible")
        if elemento.tag == "a" and not elemento.attrs.get("href"):
            encontrados.append(f"enlace sin href: {nombre!r}")

    for imagen in a.imagenes:
        if imagen.get("alt") is None:
            encontrados.append(f"<img> sin alt: {imagen.get('src')}")

    encontrados.extend(a.en_linea)
    return encontrados
