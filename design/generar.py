"""Genera los artefactos del sistema de diseño a partir de `tokens.json`.

    python -m design.generar             # escribe los archivos
    python -m design.generar --comprobar # falla si alguno está desactualizado

Salidas:
- `src/crianzapp/static/css/tokens.css`: variables CSS de los dos temas.
- `docs/diseno/contraste.md`: tabla de todas las parejas verificadas.
- `docs/diseno/img/paleta.svg`: muestrario, con los principios TBRI vistos
  con protanopía, deuteranopía y tritanopía simuladas.
"""

from __future__ import annotations

import argparse
import json
import sys
from html import escape
from pathlib import Path

from design.colorimetria import contraste, menor_diferencia, simular_cvd

RAIZ = Path(__file__).resolve().parents[1]
TOKENS = RAIZ / "design" / "tokens.json"
SALIDA_CSS = RAIZ / "src" / "crianzapp" / "static" / "css" / "tokens.css"
SALIDA_TABLA = RAIZ / "docs" / "diseno" / "contraste.md"
SALIDA_SVG = RAIZ / "docs" / "diseno" / "img" / "paleta.svg"

AVISO = "Archivo generado por `python -m design.generar` desde design/tokens.json. No editar a mano."
NOMBRES_CVD = {"protanopia": "Protanopía", "deuteranopia": "Deuteranopía", "tritanopia": "Tritanopía"}
NOMBRES_PRINCIPIO = {
    "principio-empoderamiento": "Empoderamiento",
    "principio-conexion": "Conexión",
    "principio-correccion": "Corrección",
}


def cargar_tokens() -> dict:
    return json.loads(TOKENS.read_text(encoding="utf-8"))


def _variables(prefijo: str, valores: dict, sangria: str = "  ") -> list[str]:
    lineas = []
    for nombre, valor in valores.items():
        if isinstance(valor, dict):
            lineas += _variables(f"{prefijo}-{nombre}", valor, sangria)
        else:
            lineas.append(f"{sangria}--{prefijo}-{nombre}: {valor};")
    return lineas


def generar_css(tokens: dict) -> str:
    claro = _variables("color", tokens["color"]["claro"])
    oscuro = _variables("color", tokens["color"]["oscuro"])
    oscuro_anidado = _variables("color", tokens["color"]["oscuro"], "    ")
    fijos = []
    for grupo, prefijo in (
        ("tipografia", "fuente"),
        ("espaciado", "espacio"),
        ("radio", "radio"),
        ("sombra", "sombra"),
        ("movimiento", "movimiento"),
        ("interaccion", "interaccion"),
    ):
        fijos += _variables(prefijo, tokens[grupo])

    partes = [
        f"/* {AVISO} */",
        f"/* Sistema de diseño CrianzApp v{tokens['version']} */",
        "",
        ":root {",
        "  color-scheme: light dark;",
        *fijos,
        *claro,
        "}",
        "",
        "@media (prefers-color-scheme: dark) {",
        '  :root:not([data-theme="claro"]) {',
        *oscuro_anidado,
        "  }",
        "}",
        "",
        ':root[data-theme="oscuro"] {',
        *oscuro,
        "}",
        "",
        "@media (prefers-reduced-motion: reduce) {",
        "  :root {",
        "    --movimiento-rapido: 0ms;",
        "    --movimiento-base: 0ms;",
        "  }",
        "}",
        "",
    ]
    return "\n".join(partes)


def filas_contraste(tokens: dict) -> list[dict]:
    filas = []
    for tema, colores in tokens["color"].items():
        for regla in tokens["verificaciones"]["contraste"]:
            for fondo in regla["fondos"]:
                razon = contraste(colores[regla["primer_plano"]], colores[fondo])
                filas.append(
                    {
                        "tema": tema,
                        "primer_plano": regla["primer_plano"],
                        "fondo": fondo,
                        "razon": razon,
                        "minimo": regla["minimo"],
                        "criterio": regla["criterio"],
                        "uso": regla["uso"],
                        "pasa": razon >= regla["minimo"],
                    }
                )
    return filas


def generar_tabla(tokens: dict) -> str:
    filas = filas_contraste(tokens)
    principios = tokens["verificaciones"]["principios"]
    lineas = [
        f"<!-- {AVISO} -->",
        "",
        "# Contraste verificado",
        "",
        f"{sum(f['pasa'] for f in filas)} de {len(filas)} parejas cumplen su mínimo "
        "(WCAG 2.2: 4,5:1 para texto, 3:1 para componentes, gráficas y foco).",
        "",
        "| Tema | Primer plano | Fondo | Razón | Mínimo | Criterio | Uso |",
        "|---|---|---|---:|---:|---|---|",
    ]
    for f in filas:
        marca = "✅" if f["pasa"] else "❌"
        lineas.append(
            f"| {f['tema']} | `{f['primer_plano']}` | `{f['fondo']}` | {marca} {f['razon']:.2f} "
            f"| {f['minimo']:.1f} | {f['criterio']} | {f['uso']} |"
        )

    lineas += [
        "",
        "## Principios TBRI con daltonismo simulado",
        "",
        f"Menor ΔE2000 entre los tres colores de principio (mínimo exigido: {principios['delta_e_minimo']}).",
        "",
        "| Tema | Visión típica | " + " | ".join(NOMBRES_CVD[s] for s in principios["simulaciones"]) + " |",
        "|---|---:|" + "---:|" * len(principios["simulaciones"]),
    ]
    for tema, colores in tokens["color"].items():
        lista = [colores[c] for c in principios["colores"]]
        valores = [menor_diferencia(lista)] + [menor_diferencia(lista, s) for s in principios["simulaciones"]]
        lineas.append(f"| {tema} | " + " | ".join(f"{v:.1f}" for v in valores) + " |")
    lineas.append("")
    return "\n".join(lineas)


def _muestra(x: int, y: int, color: str, titulo: str, subtitulo: str, texto: str) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="120" height="64" rx="8" fill="{color}" stroke="#00000022"/>'
        f'<text x="{x}" y="{y + 82}" font-size="12" fill="{texto}">{escape(titulo)}</text>'
        f'<text x="{x}" y="{y + 98}" font-size="11" fill="{texto}" opacity="0.75">{escape(subtitulo)}</text>'
    )


def generar_svg(tokens: dict) -> str:
    claro = tokens["color"]["claro"]
    oscuro = tokens["color"]["oscuro"]
    texto = claro["texto"]
    base = [
        "primario",
        "acento",
        "texto",
        "texto-suave",
        "borde-fuerte",
        "foco",
        "exito",
        "aviso",
        "peligro",
        "info",
    ]
    principios = tokens["verificaciones"]["principios"]["colores"]
    simulaciones = tokens["verificaciones"]["principios"]["simulaciones"]
    ancho, paso = 1360, 132
    alto = 880

    piezas = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" '
        f'width="{ancho}" height="{alto}" font-family="Atkinson Hyperlegible, system-ui, sans-serif" '
        'role="img" aria-labelledby="titulo desc">',
        f'<title id="titulo">Muestrario del sistema de diseño CrianzApp v{escape(tokens["version"])}</title>',
        '<desc id="desc">Colores base, colores de los principios TBRI en tema claro y oscuro, '
        "y cómo se ven con tres tipos de daltonismo simulado.</desc>",
        f"<!-- {AVISO} -->",
        f'<rect width="{ancho}" height="{alto}" fill="{claro["fondo"]}"/>',
        (
            f'<text x="32" y="48" font-size="24" font-weight="700" fill="{texto}">'
            f"CrianzApp · sistema de diseño v{escape(tokens['version'])}</text>"
        ),
        f'<text x="32" y="96" font-size="15" font-weight="700" fill="{texto}">Colores base (tema claro)</text>',
    ]
    for i, nombre in enumerate(base):
        piezas.append(_muestra(32 + i * paso, 112, claro[nombre], nombre, claro[nombre], texto))

    piezas.append(
        f'<text x="32" y="272" font-size="15" font-weight="700" fill="{texto}">Principios TBRI: claro y oscuro</text>'
    )
    for i, nombre in enumerate(principios):
        x = 32 + i * (paso * 2 + 40)
        piezas.append(
            f'<text x="{x}" y="300" font-size="13" font-weight="700" fill="{texto}">'
            f"{escape(NOMBRES_PRINCIPIO[nombre])}</text>"
        )
        piezas.append(_muestra(x, 312, claro[nombre], "claro", claro[nombre], texto))
        piezas.append(
            f'<rect x="{x + paso}" y="312" width="120" height="64" rx="8" fill="{oscuro["superficie"]}"/>'
            f'<rect x="{x + paso + 16}" y="328" width="88" height="32" rx="6" fill="{oscuro[nombre]}"/>'
            f'<text x="{x + paso}" y="394" font-size="12" fill="{texto}">oscuro</text>'
            f'<text x="{x + paso}" y="410" font-size="11" fill="{texto}" opacity="0.75">{oscuro[nombre]}</text>'
        )

    piezas.append(
        f'<text x="32" y="472" font-size="15" font-weight="700" fill="{texto}">Principios con daltonismo simulado '
        "(Machado et al., 2009)</text>"
    )
    filas = [("Visión típica", None)] + [(NOMBRES_CVD[s], s) for s in simulaciones]
    for j, (etiqueta, tipo) in enumerate(filas):
        y = 496 + j * 88
        piezas.append(f'<text x="32" y="{y + 38}" font-size="13" fill="{texto}">{escape(etiqueta)}</text>')
        for i, nombre in enumerate(principios):
            color = simular_cvd(claro[nombre], tipo) if tipo else claro[nombre]
            x = 200 + i * 232
            piezas.append(
                f'<rect x="{x}" y="{y}" width="212" height="64" rx="8" fill="{color}"/>'
                f'<text x="{x + 12}" y="{y + 40}" font-size="19" font-weight="700" fill="#FFFFFF">'
                f"{escape(NOMBRES_PRINCIPIO[nombre])}</text>"
            )
        lista = [claro[c] for c in principios]
        delta = menor_diferencia(lista, tipo)
        piezas.append(f'<text x="920" y="{y + 38}" font-size="13" fill="{texto}">ΔE2000 mínimo: {delta:.1f}</text>')
    piezas.append("</svg>")
    return "\n".join(piezas) + "\n"


def salidas(tokens: dict) -> dict[Path, str]:
    return {
        SALIDA_CSS: generar_css(tokens),
        SALIDA_TABLA: generar_tabla(tokens),
        SALIDA_SVG: generar_svg(tokens),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--comprobar", action="store_true", help="no escribe; falla si algo está desactualizado")
    args = parser.parse_args(argv)

    desactualizados = []
    for ruta, contenido in salidas(cargar_tokens()).items():
        actual = ruta.read_text(encoding="utf-8") if ruta.exists() else None
        if actual == contenido:
            continue
        if args.comprobar:
            desactualizados.append(ruta.relative_to(RAIZ))
        else:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(contenido, encoding="utf-8")
            print(f"escrito {ruta.relative_to(RAIZ)}")

    if desactualizados:
        print("Desactualizados (ejecuta `python -m design.generar`):", *desactualizados, sep="\n  ")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
