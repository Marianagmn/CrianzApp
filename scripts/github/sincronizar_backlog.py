"""Sincroniza etiquetas, hitos e issues de requisitos con GitHub.

La fuente es `.github/backlog/*.json`. El script es idempotente: crea lo que
falta, actualiza lo que cambió y nunca borra ni cierra nada.

    # Ver qué haría, sin red ni token:
    python scripts/github/sincronizar_backlog.py

    # Aplicarlo (token con permiso de issues en el repo; para --proyecto,
    # también permiso de projects):
    GITHUB_TOKEN=... python scripts/github/sincronizar_backlog.py --aplicar
    GITHUB_TOKEN=... python scripts/github/sincronizar_backlog.py --aplicar --proyecto 1

El token se lee solo del entorno y nunca se imprime.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[2]
BACKLOG = RAIZ / ".github" / "backlog"
API = "https://api.github.com"
_API_HOST = "api.github.com"
REPO_POR_DEFECTO = "Marianagmn/CrianzApp"
RESPONSABLES = {"mariana": "Mariana", "julian": "Julián", "ambos": "Ambos"}
# dueño/nombre tal como los acepta GitHub; sin «..», barras extra ni «?».
_REPO_VALIDO = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")


class SolicitudBloqueada(Exception):
    """Una petición o redirección que llevaría el token fuera de la API de GitHub."""


def es_url_de_la_api(url: str) -> bool:
    partes = urllib.parse.urlsplit(url)
    return partes.scheme == "https" and partes.hostname == _API_HOST and partes.port in (None, 443)


def repo_valido(valor: str) -> str:
    """Tipo de argparse para --repo: evita rutas como `a/b/../../user` con el token."""
    if not _REPO_VALIDO.fullmatch(valor) or valor.split("/")[1] in (".", ".."):
        raise argparse.ArgumentTypeError(f"repositorio inválido: {valor!r} (formato dueño/nombre)")
    return valor


class _RedireccionSoloALaApi(urllib.request.HTTPRedirectHandler):
    """urllib reenvía la cabecera Authorization al destino de una redirección, aunque
    sea otro host. Solo se siguen redirecciones que se quedan en https://api.github.com."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        if not es_url_de_la_api(newurl):
            raise SolicitudBloqueada(f"redirección {code} fuera de {API} bloqueada: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_ABRIDOR = urllib.request.build_opener(_RedireccionSoloALaApi)


def cargar(nombre: str) -> dict:
    return json.loads((BACKLOG / nombre).read_text(encoding="utf-8"))


def titulo_hito(semana: int, hitos: list[dict]) -> str:
    return hitos[semana - 1]["titulo"]


def titulo_issue(rc: dict) -> str:
    return f"[{rc['id']}] {rc['titulo']}"


def es_fase_4(rc: dict) -> bool:
    """Los módulos de la fase 4 son los que dependen de ADR-008 (banderas apagadas por defecto)."""
    return any("ADR-008" in dependencia for dependencia in rc["depende"])


def etiquetas_issue(rc: dict) -> list[str]:
    etiquetas = [
        "type:requirement",
        f"priority:{rc['prioridad']}",
        f"status:{rc['estado']}",
        f"module:{rc['modulo']}",
        f"owner:{rc['lidera']}",
    ]
    if es_fase_4(rc):
        etiquetas.append("fase:4")
    return etiquetas


def cuerpo_issue(rc: dict) -> str:
    """Mismo formato que .github/ISSUE_TEMPLATE/funcionalidad.md."""
    depende = "\n".join(f"- {d}" for d in rc["depende"]) or "- Nada"
    pruebas = "\n".join(f"- [ ] {p}" for p in rc["pruebas"])
    return (
        f"**Requisito:** {rc['id']} / {rc['rf']} · **Semana del plan:** S{rc['semana']} · "
        f"**Lidera:** {RESPONSABLES[rc['lidera']]}\n\n"
        "## Historia\n\n"
        f"{rc['historia']}\n\n"
        "## Criterio de aceptación\n\n"
        f"- **Given** {rc['given']}\n"
        f"- **When** {rc['when']}\n"
        f"- **Then** {rc['then']}\n\n"
        "## Capas\n\n"
        "| Capa | Responsable |\n|---|---|\n"
        f"| Dominio / UI / IA: {rc['capas']['mariana']} | Mariana |\n"
        f"| Autorización / API / seguridad: {rc['capas']['julian']} | Julián |\n\n"
        "## Depende de\n\n"
        f"{depende}\n\n"
        "## Pruebas esperadas\n\n"
        f"{pruebas}\n\n"
        "---\n"
        "<sub>Generado desde `.github/backlog/requisitos.json` por "
        "`scripts/github/sincronizar_backlog.py`. Para cambiar el texto, edita el JSON y vuelve a "
        "sincronizar. Fuente: `docs/requisitos/01-requisitos-cliente.md`.</sub>\n"
    )


class GitHub:
    def __init__(self, repo: str, token: str) -> None:
        self.repo = repo
        self._token = token

    def _pedir(self, metodo: str, url: str, cuerpo: Any = None) -> Any:
        if not es_url_de_la_api(url):
            raise SolicitudBloqueada(f"solo se permiten peticiones a {API}: {url}")
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        # S310/B310: el esquema y el host se validan justo arriba (solo https://api.github.com)
        # y las redirecciones pasan por _RedireccionSoloALaApi.
        peticion = urllib.request.Request(url, data=datos, method=metodo)  # noqa: S310
        peticion.add_header("Authorization", f"Bearer {self._token}")
        peticion.add_header("Accept", "application/vnd.github+json")
        peticion.add_header("X-GitHub-Api-Version", "2022-11-28")
        peticion.add_header("User-Agent", "crianzapp-backlog")
        if datos:
            peticion.add_header("Content-Type", "application/json")
        try:
            with _ABRIDOR.open(peticion, timeout=30) as respuesta:
                contenido = respuesta.read()
        except urllib.error.HTTPError as error:
            detalle = error.read().decode(errors="replace")[:300]
            raise SystemExit(f"GitHub respondió {error.code} en {metodo} {url}: {detalle}") from None
        except SolicitudBloqueada as error:
            raise SystemExit(str(error)) from None
        return json.loads(contenido) if contenido else None

    def rest(self, metodo: str, ruta: str, cuerpo: Any = None) -> Any:
        return self._pedir(metodo, f"{API}/repos/{self.repo}{ruta}", cuerpo)

    def todos(self, ruta: str) -> list[dict]:
        resultados, pagina = [], 1
        separador = "&" if "?" in ruta else "?"
        while True:
            lote = self.rest("GET", f"{ruta}{separador}per_page=100&page={pagina}")
            resultados += lote
            if len(lote) < 100:
                return resultados
            pagina += 1

    def graphql(self, consulta: str, variables: dict) -> dict:
        respuesta = self._pedir("POST", f"{API}/graphql", {"query": consulta, "variables": variables})
        if respuesta.get("errors"):
            raise SystemExit(f"GraphQL: {respuesta['errors'][0].get('message')}")
        return respuesta["data"]


def plan(gh: GitHub | None) -> list[tuple[str, str, Any]]:
    """Lista de acciones (verbo, objeto, payload). Sin `gh`, supone el repo vacío."""
    etiquetas = cargar("etiquetas.json")["etiquetas"]
    hitos = cargar("hitos.json")["hitos"]
    requisitos = cargar("requisitos.json")["requisitos"]

    existentes_e = {e["name"]: e for e in gh.todos("/labels")} if gh else {}
    existentes_h = {h["title"]: h for h in gh.todos("/milestones?state=all")} if gh else {}
    existentes_i = (
        {i["title"].split("]")[0] + "]": i for i in gh.todos("/issues?state=all") if "pull_request" not in i}
        if gh
        else {}
    )

    acciones: list[tuple[str, str, Any]] = []
    for e in etiquetas:
        deseado = {"name": e["nombre"], "color": e["color"], "description": e["descripcion"]}
        actual = existentes_e.get(e["nombre"])
        if not actual:
            acciones.append(("crear etiqueta", e["nombre"], deseado))
        elif (actual["color"].upper(), actual.get("description") or "") != (e["color"], e["descripcion"]):
            acciones.append(("actualizar etiqueta", e["nombre"], deseado))

    for h in hitos:
        deseado = {"title": h["titulo"], "due_on": f"{h['vence']}T23:59:59Z", "description": h["descripcion"]}
        if h["titulo"] not in existentes_h:
            acciones.append(("crear hito", h["titulo"], deseado))

    for rc in requisitos:
        deseado = {
            "title": titulo_issue(rc),
            "body": cuerpo_issue(rc),
            "labels": etiquetas_issue(rc),
            "milestone": titulo_hito(rc["semana"], hitos),
        }
        actual = existentes_i.get(f"[{rc['id']}]")
        if not actual:
            acciones.append(("crear issue", deseado["title"], deseado))
        elif (actual["title"], actual.get("body") or "") != (deseado["title"], deseado["body"]):
            acciones.append(("actualizar issue", deseado["title"], deseado | {"number": actual["number"]}))
    return acciones


def aplicar(gh: GitHub, acciones: list[tuple[str, str, Any]], proyecto: int | None) -> None:
    hitos = {h["title"]: h["number"] for h in gh.todos("/milestones?state=all")}
    for verbo, objeto, datos in acciones:
        if verbo == "crear etiqueta":
            gh.rest("POST", "/labels", datos)
        elif verbo == "actualizar etiqueta":
            gh.rest("PATCH", f"/labels/{urllib.request.quote(objeto)}", {k: v for k, v in datos.items() if k != "name"})
        elif verbo == "crear hito":
            hitos[objeto] = gh.rest("POST", "/milestones", datos)["number"]
        elif verbo in ("crear issue", "actualizar issue"):
            cuerpo = {k: v for k, v in datos.items() if k != "number"} | {"milestone": hitos[datos["milestone"]]}
            if verbo == "crear issue":
                gh.rest("POST", "/issues", cuerpo)
            else:
                # Al actualizar no se tocan etiquetas de estado: el tablero las mueve a mano.
                cuerpo.pop("labels")
                gh.rest("PATCH", f"/issues/{datos['number']}", cuerpo)
        print(f"✓ {verbo}: {objeto}")

    if proyecto:
        agregar_a_proyecto(gh, proyecto)


def agregar_a_proyecto(gh: GitHub, numero: int) -> None:
    duenio = gh.repo.split("/")[0]
    datos = gh.graphql(
        "query($login:String!,$n:Int!){user(login:$login){projectV2(number:$n){id}}}",
        {"login": duenio, "n": numero},
    )
    proyecto_id = datos["user"]["projectV2"]["id"]
    for issue in gh.todos("/issues?state=all&labels=type:requirement"):
        gh.graphql(
            "mutation($p:ID!,$c:ID!){addProjectV2ItemById(input:{projectId:$p,contentId:$c}){item{id}}}",
            {"p": proyecto_id, "c": issue["node_id"]},
        )
        print(f"✓ en el proyecto {numero}: {issue['title']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=REPO_POR_DEFECTO, type=repo_valido)
    parser.add_argument("--aplicar", action="store_true", help="hace los cambios (sin esto, solo muestra el plan)")
    parser.add_argument("--proyecto", type=int, help="número del GitHub Project del dueño del repo")
    args = parser.parse_args(argv)

    if not args.aplicar:
        acciones = plan(None)
        for verbo, objeto, _ in acciones:
            print(f"· {verbo}: {objeto}")
        print(f"\n{len(acciones)} acciones (simulación contra un repo vacío). Usa --aplicar para hacerlas.")
        return 0

    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("Falta GITHUB_TOKEN en el entorno.", file=sys.stderr)
        return 2
    gh = GitHub(args.repo, token)
    acciones = plan(gh)
    aplicar(gh, acciones, args.proyecto)
    print(f"\n{len(acciones)} cambios aplicados en {args.repo}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
