"""Wireframes de baja fidelidad de CrianzApp, generados como SVG.

    python -m design.wireframes              # escribe docs/diseno/wireframes/*.svg
    python -m design.wireframes --comprobar  # falla si alguno está desactualizado

Se generan con código en vez de dibujarse a mano para que se revisen en un
PR como cualquier otro cambio (el diff dice qué se movió) y para que todas
las pantallas compartan la misma retícula de 4 px, alturas de barra y
objetivo táctil de 44 px.

Son grises a propósito: sirven para discutir estructura y flujo con la
investigadora, no colores. Los círculos azules numerados remiten a las notas
de `docs/diseno/wireframes/README.md`.
"""

from __future__ import annotations

import argparse
import sys
from html import escape
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "docs" / "diseno" / "wireframes"
AVISO = "Generado por `python -m design.wireframes`. No editar a mano."

GRIS = {
    "fondo": "#F5F5F5",
    "marco": "#FFFFFF",
    "borde": "#9E9E9E",
    "bloque": "#E4E4E4",
    "bloque-oscuro": "#BDBDBD",
    "texto": "#2E2E2E",
    "texto-suave": "#6B6B6B",
    "accion": "#4A4A4A",
}
NOTA = "#2457C5"
ANCHO_MOVIL, ALTO_MOVIL = 360, 760
TACTIL = 44


class Lienzo:
    def __init__(self, ancho: int, alto: int, titulo: str, descripcion: str) -> None:
        self.ancho, self.alto = ancho, alto
        self.titulo, self.descripcion = titulo, descripcion
        self.piezas: list[str] = []

    def rect(self, x, y, w, h, relleno=GRIS["bloque"], borde=None, radio=6, grosor=1):
        trazo = f' stroke="{borde}" stroke-width="{grosor}"' if borde else ""
        self.piezas.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radio}" fill="{relleno}"{trazo}/>')

    def texto(self, x, y, contenido, tam=14, peso=400, color=GRIS["texto"], ancla="start"):
        self.piezas.append(
            f'<text x="{x}" y="{y}" font-size="{tam}" font-weight="{peso}" fill="{color}" '
            f'text-anchor="{ancla}">{escape(contenido)}</text>'
        )

    def lineas(self, x, y, w, n=3, alto=8, paso=16, ultima=0.6, color=GRIS["bloque"]):
        """Párrafo de relleno: n barras grises, la última más corta."""
        for i in range(n):
            ancho = w * (ultima if i == n - 1 and n > 1 else 1)
            self.rect(x, y + i * paso, round(ancho), alto, color, radio=4)

    def boton(self, x, y, w, etiqueta, primario=True, alto=TACTIL):
        if primario:
            self.rect(x, y, w, alto, GRIS["accion"], radio=8)
            color = "#FFFFFF"
        else:
            self.rect(x, y, w, alto, GRIS["marco"], GRIS["accion"], radio=8, grosor=1.5)
            color = GRIS["accion"]
        self.texto(x + w / 2, y + alto / 2 + 5, etiqueta, 14, 700, color, "middle")

    def chip(self, x, y, etiqueta, activo=False):
        ancho = 16 + round(len(etiqueta) * 6.6)
        relleno = GRIS["accion"] if activo else GRIS["marco"]
        self.rect(x, y, ancho, 32, relleno, GRIS["accion"], radio=16)
        self.texto(x + ancho / 2, y + 21, etiqueta, 12, 700, "#FFFFFF" if activo else GRIS["accion"], "middle")
        return ancho

    def icono(self, cx, cy, r=10, relleno=GRIS["bloque-oscuro"]):
        self.piezas.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{relleno}"/>')

    def imagen(self, x, y, w, h):
        self.rect(x, y, w, h, GRIS["bloque"], GRIS["bloque-oscuro"], radio=6)
        self.piezas.append(
            f'<path d="M{x} {y} L{x + w} {y + h} M{x + w} {y} L{x} {y + h}" '
            f'stroke="{GRIS["bloque-oscuro"]}" stroke-width="1"/>'
        )

    def nota(self, n, x, y):
        self.piezas.append(
            f'<circle cx="{x}" cy="{y}" r="11" fill="{NOTA}"/>'
            f'<text x="{x}" y="{y + 4.5}" font-size="12" font-weight="700" fill="#FFFFFF" '
            f'text-anchor="middle">{n}</text>'
        )

    def svg(self) -> str:
        cabecera = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.ancho} {self.alto}" '
            f'width="{self.ancho}" height="{self.alto}" '
            'font-family="Atkinson Hyperlegible, system-ui, sans-serif" role="img" aria-labelledby="t d">'
            f'<title id="t">{escape(self.titulo)}</title><desc id="d">{escape(self.descripcion)}</desc>'
            f"<!-- {AVISO} -->"
            f'<rect width="{self.ancho}" height="{self.alto}" fill="{GRIS["fondo"]}"/>'
        )
        return cabecera + "\n" + "\n".join(self.piezas) + "\n</svg>\n"


# --------------------------------------------------------------------------- piezas comunes


def movil(l: Lienzo, ox: int, oy: int, titulo: str, atras: bool = False, nav: str | None = None):
    """Marco de teléfono con barra superior y, si `nav`, barra inferior."""
    l.texto(ox, oy - 14, titulo, 15, 700)
    l.rect(ox, oy, ANCHO_MOVIL, ALTO_MOVIL, GRIS["marco"], GRIS["borde"], radio=20, grosor=1.5)
    l.rect(ox, oy, ANCHO_MOVIL, 56, GRIS["bloque"], radio=20)
    l.rect(ox, oy + 36, ANCHO_MOVIL, 20, GRIS["bloque"], radio=0)
    if atras:
        l.texto(ox + 16, oy + 34, "‹ Atrás", 14, 700, GRIS["accion"])
    l.texto(ox + ANCHO_MOVIL / 2, oy + 34, "CrianzApp", 15, 700, GRIS["texto"], "middle")
    l.icono(ox + ANCHO_MOVIL - 28, oy + 29, 12)
    if nav:
        y = oy + ALTO_MOVIL - 64
        l.rect(ox, y, ANCHO_MOVIL, 1, GRIS["bloque-oscuro"], radio=0)
        for i, nombre in enumerate(("Inicio", "Biblioteca", "Chat", "Progreso")):
            cx = ox + 45 + i * 90
            activo = nombre == nav
            l.icono(cx, y + 22, 10, GRIS["accion"] if activo else GRIS["bloque-oscuro"])
            l.texto(
                cx,
                y + 50,
                nombre,
                12,
                700 if activo else 400,
                GRIS["texto"] if activo else GRIS["texto-suave"],
                "middle",
            )


def etiqueta_principio(l: Lienzo, x: int, y: int, principio: str):
    ancho = 18 + round(len(principio) * 6.6)
    l.rect(x, y, ancho, 22, GRIS["bloque"], GRIS["bloque-oscuro"], radio=11)
    l.texto(x + ancho / 2, y + 15, principio, 11, 700, GRIS["texto"], "middle")


# --------------------------------------------------------------------------- pantallas


def onboarding() -> Lienzo:
    l = Lienzo(
        840,
        860,
        "Wireframe: onboarding y caracterización",
        "Bienvenida y un paso del formulario de caracterización mínima del cuidador.",
    )
    ox, oy = 40, 64
    movil(l, ox, oy, "1a · Bienvenida")
    l.imagen(ox + 24, oy + 80, 312, 160)
    l.texto(ox + 24, oy + 280, "Te damos la bienvenida", 22, 700)
    l.lineas(ox + 24, oy + 300, 312, 3)
    l.rect(ox + 24, oy + 360, 312, 96, GRIS["fondo"], GRIS["bloque-oscuro"], radio=8)
    l.texto(ox + 40, oy + 386, "Antes de empezar", 14, 700)
    for i, item in enumerate(
        ("Toma unos 3 minutos", "No pedimos el nombre del niño o niña", "Puedes cambiar tus respuestas")
    ):
        l.icono(ox + 46, oy + 406 + i * 18, 4)
        l.texto(ox + 58, oy + 410 + i * 18, item, 12, 400, GRIS["texto-suave"])
    l.nota(1, ox + 344, oy + 372)
    l.boton(ox + 24, oy + 640, 312, "Empezar")
    l.texto(ox + 180, oy + 712, "¿Por qué preguntamos esto?", 13, 700, GRIS["accion"], "middle")
    l.nota(2, ox + 300, oy + 708)

    ox = 440
    movil(l, ox, oy, "1b · Paso de caracterización", atras=True)
    l.texto(ox + 24, oy + 88, "Paso 2 de 4 · Sobre tu familia", 13, 700, GRIS["texto-suave"])
    l.rect(ox + 24, oy + 98, 312, 8, GRIS["bloque"], radio=4)
    l.rect(ox + 24, oy + 98, 156, 8, GRIS["accion"], radio=4)
    l.nota(3, ox + 344, oy + 102)
    l.texto(ox + 24, oy + 146, "¿Qué edad tiene el niño o niña", 18, 700)
    l.texto(ox + 24, oy + 170, "que cuidas?", 18, 700)
    l.texto(ox + 24, oy + 194, "Si cuidas a varios, piensa en el menor.", 13, 400, GRIS["texto-suave"])
    for i, opcion in enumerate(("Menos de 1 año", "1 a 2 años", "3 a 4 años", "5 a 6 años", "Prefiero no decirlo")):
        y = oy + 216 + i * 56
        seleccionada = i == 2
        l.rect(
            ox + 24,
            y,
            312,
            48,
            GRIS["marco"],
            GRIS["accion"] if seleccionada else GRIS["bloque-oscuro"],
            radio=8,
            grosor=2 if seleccionada else 1,
        )
        l.icono(ox + 48, y + 24, 9, GRIS["accion"] if seleccionada else GRIS["bloque"])
        l.texto(ox + 68, y + 29, opcion, 15, 700 if seleccionada else 400)
    l.nota(4, ox + 344, oy + 496)
    l.rect(ox + 24, oy + 520, 312, 56, GRIS["fondo"], radio=8)
    l.texto(ox + 36, oy + 544, "Usamos rangos, no fechas exactas,", 12, 400, GRIS["texto-suave"])
    l.texto(ox + 36, oy + 562, "para no identificar al niño o niña.", 12, 400, GRIS["texto-suave"])
    l.boton(ox + 24, oy + 640, 148, "Atrás", primario=False)
    l.boton(ox + 188, oy + 640, 148, "Siguiente")
    l.nota(5, ox + 344, oy + 662)
    return l


def biblioteca() -> Lienzo:
    l = Lienzo(
        840,
        860,
        "Wireframe: biblioteca de micro-módulos",
        "Lista de micro-módulos filtrada por principio TBRI y detalle de un módulo.",
    )
    ox, oy = 40, 64
    movil(l, ox, oy, "2a · Biblioteca", nav="Biblioteca")
    l.rect(ox + 16, oy + 72, 328, 44, GRIS["marco"], GRIS["bloque-oscuro"], radio=22)
    l.icono(ox + 40, oy + 94, 8)
    l.texto(ox + 56, oy + 99, "Buscar en la biblioteca", 14, 400, GRIS["texto-suave"])
    x = ox + 16
    for i, nombre in enumerate(("Todos", "Empoderamiento", "Conexión", "Corrección")):
        x += l.chip(x, oy + 128, nombre, activo=i == 2) + 6
    l.nota(1, ox + 330, oy + 192)
    l.texto(ox + 16, oy + 196, "Conexión · 4 módulos · 2 completados", 13, 700, GRIS["texto-suave"])
    for i, (titulo, minutos, hecho) in enumerate(
        (
            ("Jugar para conectar", "12 min", True),
            ("Contacto visual y voz", "10 min", True),
            ("Compromiso consciente", "15 min", False),
        )
    ):
        y = oy + 212 + i * 140
        l.rect(ox + 16, y, 328, 128, GRIS["marco"], GRIS["bloque-oscuro"], radio=10)
        l.imagen(ox + 28, y + 12, 88, 104)
        etiqueta_principio(l, ox + 128, y + 14, "Conexión")
        l.texto(ox + 128, y + 58, titulo, 15, 700)
        l.lineas(ox + 128, y + 68, 196, 2, alto=7, paso=13)
        l.texto(ox + 128, y + 112, f"{minutos} · texto · infografía", 12, 400, GRIS["texto-suave"])
        if hecho:
            l.icono(ox + 324, y + 24, 9, GRIS["accion"])
            l.texto(ox + 324, y + 28.5, "✓", 11, 700, "#FFFFFF", "middle")
    l.nota(2, ox + 296, oy + 236)
    l.nota(3, ox + 300, oy + 316)

    ox = 440
    movil(l, ox, oy, "2b · Micro-módulo", atras=True, nav="Biblioteca")
    etiqueta_principio(l, ox + 24, oy + 76, "Conexión")
    l.texto(ox + 24, oy + 128, "Compromiso consciente", 22, 700)
    l.texto(ox + 24, oy + 152, "15 min · Lectura con infografía", 13, 400, GRIS["texto-suave"])
    x = ox + 24
    for i, nombre in enumerate(("Texto", "Infografía", "Video", "Resumen")):
        x += l.chip(x, oy + 168, nombre, activo=i == 0) + 6
    l.nota(4, ox + 344, oy + 184)
    l.texto(ox + 24, oy + 232, "Qué vas a aprender", 15, 700)
    l.lineas(ox + 24, oy + 246, 312, 4)
    l.imagen(ox + 24, oy + 318, 312, 150)
    l.texto(ox + 24, oy + 490, "Texto alternativo revisado por el equipo", 11, 400, GRIS["texto-suave"])
    l.nota(5, ox + 324, oy + 486)
    l.lineas(ox + 24, oy + 508, 312, 3)
    l.boton(ox + 24, oy + 616, 312, "Marcar como completado")
    l.nota(6, ox + 344, oy + 638)
    return l


def chat() -> Lienzo:
    l = Lienzo(
        840,
        860,
        "Wireframe: chat con el asistente",
        "Conversación con fuentes enlazadas a la biblioteca y salida de seguridad.",
    )
    ox, oy = 40, 64
    movil(l, ox, oy, "3a · Conversación", nav="Chat")
    l.rect(ox, oy + 56, ANCHO_MOVIL, 40, GRIS["fondo"], radio=0)
    l.icono(ox + 24, oy + 76, 7)
    l.texto(ox + 38, oy + 80, "La IA complementa, no reemplaza, a tu facilitador.", 11, 400, GRIS["texto-suave"])
    l.nota(1, ox + 344, oy + 76)
    l.rect(ox + 120, oy + 112, 224, 52, GRIS["bloque-oscuro"], radio=14)
    l.texto(ox + 136, oy + 135, "Mi hija hace berrinches cuando", 12)
    l.texto(ox + 136, oy + 153, "apago la tele. ¿Qué hago?", 12)
    l.rect(ox + 16, oy + 180, 280, 300, GRIS["bloque"], radio=14)
    l.texto(ox + 32, oy + 204, "Entiendo que es difícil…", 13, 700)
    l.lineas(ox + 32, oy + 216, 248, 2, alto=7, paso=13, color=GRIS["bloque-oscuro"])
    l.texto(ox + 32, oy + 262, "Qué puedes intentar", 12, 700)
    for i in range(3):
        l.texto(ox + 32, oy + 284 + i * 22, f"{i + 1}.", 12, 700)
        l.rect(ox + 48, oy + 276 + i * 22, 210 - i * 30, 7, GRIS["bloque-oscuro"], radio=4)
        l.texto(ox + 264 - i * 30, oy + 284 + i * 22, f"[{i + 1}]", 11, 700, GRIS["accion"])
    l.nota(2, ox + 296, oy + 300)
    l.rect(ox + 32, oy + 352, 248, 40, GRIS["marco"], GRIS["bloque-oscuro"], radio=8)
    l.texto(ox + 44, oy + 377, "▸ Fuentes (2) · Herramientas usadas", 12, 700, GRIS["accion"])
    l.nota(3, ox + 296, oy + 372)
    l.rect(ox + 32, oy + 404, 248, 60, GRIS["marco"], GRIS["accion"], radio=8, grosor=1.5)
    l.texto(ox + 44, oy + 426, "Lee el micro-módulo", 11, 400, GRIS["texto-suave"])
    l.texto(ox + 44, oy + 448, "Transiciones sin lágrimas →", 14, 700, GRIS["accion"])
    l.nota(4, ox + 296, oy + 434)
    l.rect(ox + 16, oy + 496, 160, 32, GRIS["marco"], GRIS["bloque-oscuro"], radio=16)
    l.texto(ox + 96, oy + 517, "¿Te sirvió?  Sí · No", 12, 400, GRIS["texto"], "middle")
    l.rect(ox + 16, oy + 628, 272, TACTIL, GRIS["marco"], GRIS["bloque-oscuro"], radio=22)
    l.texto(ox + 34, oy + 655, "Escribe tu pregunta…", 14, 400, GRIS["texto-suave"])
    l.icono(ox + 318, oy + 650, 20, GRIS["accion"])
    l.texto(ox + 318, oy + 655, "↑", 15, 700, "#FFFFFF", "middle")

    ox = 440
    movil(l, ox, oy, "3b · Fuentes abiertas y señal de riesgo", nav="Chat")
    l.rect(ox + 16, oy + 72, 328, 200, GRIS["marco"], GRIS["bloque-oscuro"], radio=10)
    l.texto(ox + 32, oy + 98, "▾ Fuentes", 13, 700)
    for i, fuente in enumerate(("[1] TBRI Conexión · p. 18", "[2] TBRI Corrección · p. 42")):
        y = oy + 112 + i * 44
        l.rect(ox + 32, y, 296, 36, GRIS["fondo"], radio=6)
        l.texto(ox + 44, y + 23, fuente, 12, 700)
    l.texto(ox + 32, oy + 220, "Herramientas usadas", 12, 700, GRIS["texto-suave"])
    l.texto(ox + 32, oy + 240, "buscar_en_base · recomendar_modulo", 11, 400, GRIS["texto-suave"])
    l.nota(5, ox + 344, oy + 96)
    l.rect(ox + 16, oy + 300, 328, 228, GRIS["marco"], GRIS["texto"], radio=10, grosor=2)
    l.icono(ox + 40, oy + 328, 10, GRIS["texto"])
    l.texto(ox + 58, oy + 333, "Esto es importante", 15, 700)
    l.lineas(ox + 32, oy + 352, 296, 2, alto=7, paso=13)
    l.boton(ox + 32, oy + 392, 296, "Hablar con mi facilitador")
    l.boton(ox + 32, oy + 444, 296, "Llamar a la línea 141", primario=False)
    l.texto(ox + 180, oy + 510, "Otras líneas: 123 · 106", 12, 700, GRIS["accion"], "middle")
    l.nota(6, ox + 344, oy + 316)
    return l


def check_in() -> Lienzo:
    l = Lienzo(
        840,
        860,
        "Wireframe: check-in y práctica en casa",
        "Escala de un clic de estrés o ánimo y registro de práctica semanal.",
    )
    ox, oy = 40, 64
    movil(l, ox, oy, "4a · Check-in de 1 clic", nav="Inicio")
    l.rect(ox + 16, oy + 80, 328, 300, GRIS["marco"], GRIS["bloque-oscuro"], radio=12)
    l.texto(ox + 32, oy + 112, "¿Cómo te sientes hoy con la crianza?", 15, 700)
    l.texto(ox + 32, oy + 134, "Toca una opción. Solo la ve tu facilitador.", 12, 400, GRIS["texto-suave"])
    l.nota(1, ox + 344, oy + 96)
    etiquetas = ("Muy\ntranquilo", "", "Regular", "", "Muy\nestresado")
    for i in range(5):
        cx = ox + 52 + i * 64
        l.rect(cx - 26, oy + 160, 52, 52, GRIS["marco"], GRIS["accion"], radio=26, grosor=1.5)
        l.texto(cx, oy + 192, str(i + 1), 16, 700, GRIS["accion"], "middle")
        for j, linea in enumerate(etiquetas[i].split("\n")):
            if linea:
                l.texto(cx, oy + 232 + j * 14, linea, 11, 400, GRIS["texto-suave"], "middle")
    l.nota(2, ox + 180, oy + 272)
    l.texto(ox + 180, oy + 300, "Ahora no", 13, 700, GRIS["accion"], "middle")
    l.nota(3, ox + 230, oy + 296)
    l.texto(ox + 16, oy + 424, "Tu semana", 15, 700)
    for i in range(7):
        x = ox + 16 + i * 47
        l.rect(x, oy + 440, 40, 40, GRIS["accion"] if i in (0, 1, 3) else GRIS["bloque"], radio=8)
    l.texto(ox + 16, oy + 504, "3 de 7 días", 12, 400, GRIS["texto-suave"])
    l.nota(4, ox + 344, oy + 460)

    ox = 440
    movil(l, ox, oy, "4b · Práctica en casa", atras=True, nav="Progreso")
    l.texto(ox + 24, oy + 96, "Práctica de esta semana", 18, 700)
    l.texto(ox + 24, oy + 118, "Conexión · semana 3", 13, 400, GRIS["texto-suave"])
    for i, (ejercicio, hecho) in enumerate(
        (
            ("Juego de 10 minutos sin pantallas", True),
            ("Nombrar emociones en voz alta", True),
            ("Ritual al dormir", False),
        )
    ):
        y = oy + 140 + i * 64
        l.rect(ox + 16, y, 328, 56, GRIS["marco"], GRIS["bloque-oscuro"], radio=8)
        l.rect(ox + 32, y + 16, 24, 24, GRIS["accion"] if hecho else GRIS["marco"], GRIS["accion"], radio=4)
        if hecho:
            l.texto(ox + 44, y + 33, "✓", 14, 700, "#FFFFFF", "middle")
        l.texto(ox + 68, y + 33, ejercicio, 14)
    l.nota(5, ox + 344, oy + 156)
    l.rect(ox + 16, oy + 352, 328, 160, GRIS["fondo"], GRIS["bloque-oscuro"], radio=10)
    l.texto(ox + 32, oy + 380, "¿Cómo te fue con el módulo?", 14, 700)
    l.texto(ox + 32, oy + 400, "Opcional · 1 minuto", 12, 400, GRIS["texto-suave"])
    l.rect(ox + 32, oy + 412, 296, 64, GRIS["marco"], GRIS["bloque-oscuro"], radio=6)
    l.texto(ox + 44, oy + 436, "Escribe si quieres…", 13, 400, GRIS["texto-suave"])
    l.texto(ox + 32, oy + 498, "No escribas nombres ni datos de contacto.", 11, 400, GRIS["texto-suave"])
    l.nota(6, ox + 344, oy + 368)
    l.boton(ox + 24, oy + 616, 312, "Guardar")
    return l


def dashboard() -> Lienzo:
    l = Lienzo(
        1360,
        900,
        "Wireframe: dashboard del equipo facilitador",
        "Indicadores de adherencia de una cohorte, gráficas con tabla alternativa y lista de participantes asignados.",
    )
    ox, oy, w, h = 40, 64, 1280, 800
    l.texto(ox, oy - 14, "5 · Dashboard del facilitador (escritorio)", 15, 700)
    l.rect(ox, oy, w, h, GRIS["marco"], GRIS["borde"], radio=12, grosor=1.5)
    l.rect(ox, oy, 220, h, GRIS["bloque"], radio=12)
    l.texto(ox + 24, oy + 40, "CrianzApp", 17, 700)
    for i, item in enumerate(("Resumen", "Participantes", "Alertas (2)", "Sesiones", "Exportar")):
        y = oy + 80 + i * 48
        if i == 0:
            l.rect(ox + 12, y, 196, 40, GRIS["bloque-oscuro"], radio=8)
        l.icono(ox + 36, y + 20, 8, GRIS["accion"])
        l.texto(ox + 54, y + 25, item, 14, 700 if i == 0 else 400)
    l.nota(1, ox + 200, oy + 220)

    cx = ox + 252
    l.texto(cx, oy + 44, "Cohorte A · Semana 6 de 12", 22, 700)
    x = cx + 420
    for etiqueta in ("Cohorte A ▾", "Últimas 4 semanas ▾"):
        anchura = 32 + len(etiqueta) * 8
        l.rect(x, oy + 20, anchura, 40, GRIS["marco"], GRIS["bloque-oscuro"], radio=8)
        l.texto(x + 16, oy + 45, etiqueta, 13, 700)
        x += anchura + 12
    l.nota(2, x + 8, oy + 40)

    tarjetas = (
        ("Respuesta a check-ins", "72 %", "RC-19.1"),
        ("Días activos / semana", "3,1", "RC-19.2"),
        ("Completitud de la ruta", "48 %", "RC-19.3"),
        ("Clic en recordatorios", "35 %", "RC-19.4"),
    )
    for i, (titulo, valor, rc) in enumerate(tarjetas):
        x = cx + i * 252
        l.rect(x, oy + 84, 236, 112, GRIS["marco"], GRIS["bloque-oscuro"], radio=10)
        l.texto(x + 16, oy + 112, titulo, 13, 700, GRIS["texto-suave"])
        l.texto(x + 16, oy + 156, valor, 32, 700)
        l.texto(x + 16, oy + 182, f"{rc} · ▲ 4 pts vs. semana anterior", 11, 400, GRIS["texto-suave"])
    l.nota(3, cx + 1000, oy + 96)

    gy = oy + 220
    l.rect(cx, gy, 500, 260, GRIS["marco"], GRIS["bloque-oscuro"], radio=10)
    l.texto(cx + 16, gy + 28, "Adherencia semanal", 15, 700)
    l.texto(cx + 380, gy + 28, "Ver como tabla", 12, 700, GRIS["accion"])
    puntos = [(0, 120), (1, 100), (2, 108), (3, 84), (4, 76), (5, 70)]
    trazo = " ".join(f"{'M' if i == 0 else 'L'}{cx + 48 + px * 84} {gy + 60 + py}" for i, (px, py) in enumerate(puntos))
    for k in range(4):
        l.rect(cx + 40, gy + 70 + k * 44, 440, 1, GRIS["bloque"], radio=0)
    l.piezas.append(f'<path d="{trazo}" fill="none" stroke="{GRIS["accion"]}" stroke-width="3"/>')
    l.piezas.append(
        '<path d="'
        + " ".join(f"{'M' if i == 0 else 'L'}{cx + 48 + px * 84} {gy + 100 + py}" for i, (px, py) in enumerate(puntos))
        + f'" fill="none" stroke="{GRIS["bloque-oscuro"]}" stroke-width="3" stroke-dasharray="6 5"/>'
    )
    l.rect(cx + 16, gy + 44, 24, 3, GRIS["accion"], radio=0)
    l.texto(cx + 46, gy + 50, "Check-ins", 11, 700, GRIS["accion"])
    l.rect(cx + 116, gy + 44, 24, 3, GRIS["bloque-oscuro"], radio=0)
    l.texto(cx + 146, gy + 50, "Días activos", 11, 700, GRIS["texto-suave"])
    for i in range(6):
        l.texto(cx + 48 + i * 84, gy + 246, f"S{i + 1}", 11, 400, GRIS["texto-suave"], "middle")
    l.nota(4, cx + 488, gy + 56)

    hx = cx + 524
    l.rect(hx, gy, 484, 260, GRIS["marco"], GRIS["bloque-oscuro"], radio=10)
    l.texto(hx + 16, gy + 28, "Actividad por participante y día", 15, 700)
    niveles = ("#F0F0F0", "#D0D0D0", "#A8A8A8", "#707070")
    for fila in range(6):
        l.texto(hx + 16, gy + 66 + fila * 30, f"P-{fila + 101}", 11, 400, GRIS["texto-suave"])
        for col in range(14):
            # P-104 es el participante inactivo de la tabla de abajo.
            nivel = 0 if fila == 3 else 1 + (fila * 37 + col * 11 + (fila + 3) * (col + 5) * 7) % 13 % 3
            l.rect(hx + 64 + col * 28, gy + 52 + fila * 30, 24, 24, niveles[nivel], radio=3)
    l.texto(hx + 16, gy + 246, "Seudónimos · grupos menores a 5 se ocultan", 11, 400, GRIS["texto-suave"])
    l.nota(5, hx + 472, gy + 56)

    ty = gy + 284
    l.rect(cx, ty, 1008, 216, GRIS["marco"], GRIS["bloque-oscuro"], radio=10)
    l.texto(cx + 16, ty + 28, "Mis participantes asignados", 15, 700)
    columnas = ("Participante", "Último acceso", "Check-ins", "Módulos", "Estrés (prom.)", "Estado")
    for i, col in enumerate(columnas):
        l.texto(cx + 16 + i * 166, ty + 60, col, 12, 700, GRIS["texto-suave"])
    filas = (
        ("P-101", "hoy", "5/5", "6/12", "2,0", "Al día"),
        ("P-104", "hace 9 días", "1/5", "2/12", "4,5", "⚠ Revisar"),
        ("P-107", "ayer", "4/5", "5/12", "3,0", "Al día"),
    )
    for j, fila in enumerate(filas):
        y = ty + 76 + j * 40
        if j == 1:
            l.rect(cx + 8, y, 992, 36, GRIS["bloque"], radio=6)
        for i, valor in enumerate(fila):
            l.texto(cx + 16 + i * 166, y + 23, valor, 13, 700 if i in (0, 5) else 400)
    l.nota(6, cx + 996, ty + 28)
    return l


PANTALLAS = {
    "01-onboarding.svg": onboarding,
    "02-biblioteca.svg": biblioteca,
    "03-chat.svg": chat,
    "04-check-in.svg": check_in,
    "05-dashboard.svg": dashboard,
}


def salidas() -> dict[Path, str]:
    return {DESTINO / nombre: fabrica().svg() for nombre, fabrica in PANTALLAS.items()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--comprobar", action="store_true")
    args = parser.parse_args(argv)

    desactualizados = []
    for ruta, contenido in salidas().items():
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
        print("Desactualizados (ejecuta `python -m design.wireframes`):", *desactualizados, sep="\n  ")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
