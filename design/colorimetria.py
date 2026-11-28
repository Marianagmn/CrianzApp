"""Colorimetría para verificar el sistema de diseño sin dependencias.

- Contraste WCAG 2.2 (luminancia relativa, criterios 1.4.3 y 1.4.11).
- Simulación de deficiencias de visión del color (Machado, Oliveira y
  Fernandes, 2009, severidad 1.0) para protanopía, deuteranopía y tritanopía.
- Diferencia de color perceptual CIEDE2000 (Sharma, Wu y Dalal, 2005) en
  CIELAB con iluminante D65.

Se usa para que las parejas texto/fondo pasen AA y para que los colores de
los tres principios TBRI se distingan también con daltonismo.
"""

from __future__ import annotations

import math
from typing import Iterable

RGB = tuple[float, float, float]

# Matrices de Machado et al. (2009), severidad 1.0, sobre RGB lineal.
MATRICES_CVD: dict[str, tuple[RGB, RGB, RGB]] = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}

_BLANCO_D65 = (0.95047, 1.0, 1.08883)


def hex_a_rgb(color: str) -> RGB:
    """'#1F6F78' -> (0.12, 0.43, 0.47) en sRGB 0..1."""
    valor = color.lstrip("#")
    if len(valor) == 3:
        valor = "".join(c * 2 for c in valor)
    if len(valor) != 6:
        raise ValueError(f"Color hexadecimal inválido: {color!r}")
    return tuple(int(valor[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def rgb_a_hex(rgb: RGB) -> str:
    return "#" + "".join(f"{round(_limitar(c) * 255):02X}" for c in rgb)


def _limitar(valor: float) -> float:
    return min(1.0, max(0.0, valor))


def _a_lineal(canal: float) -> float:
    return canal / 12.92 if canal <= 0.04045 else ((canal + 0.055) / 1.055) ** 2.4


def _a_srgb(canal: float) -> float:
    canal = _limitar(canal)
    return canal * 12.92 if canal <= 0.0031308 else 1.055 * canal ** (1 / 2.4) - 0.055


def luminancia_relativa(color: str) -> float:
    """Luminancia relativa WCAG (usa el umbral 0.04045 de sRGB)."""
    r, g, b = (_a_lineal(c) for c in hex_a_rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(primer_plano: str, fondo: str) -> float:
    """Razón de contraste WCAG entre dos colores, de 1 a 21."""
    l1, l2 = sorted((luminancia_relativa(primer_plano), luminancia_relativa(fondo)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def simular_cvd(color: str, tipo: str) -> str:
    """Cómo percibe `color` una persona con la deficiencia `tipo`."""
    matriz = MATRICES_CVD[tipo]
    lineal = [_a_lineal(c) for c in hex_a_rgb(color)]
    simulado = tuple(_a_srgb(sum(m * c for m, c in zip(fila, lineal))) for fila in matriz)
    return rgb_a_hex(simulado)  # type: ignore[arg-type]


def hex_a_lab(color: str) -> RGB:
    r, g, b = (_a_lineal(c) for c in hex_a_rgb(color))
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b

    def f(t: float) -> float:
        return t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29

    fx, fy, fz = (f(v / n) for v, n in zip((x, y, z), _BLANCO_D65))
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e_2000(lab1: RGB, lab2: RGB) -> float:
    """CIEDE2000 con kL = kC = kH = 1."""
    l1, a1, b1 = lab1
    l2, a2, b2 = lab2
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    c_media = (c1 + c2) / 2
    g = 0.5 * (1 - math.sqrt(c_media**7 / (c_media**7 + 25**7)))
    a1p, a2p = a1 * (1 + g), a2 * (1 + g)
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if c1p else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if c2p else 0.0

    dl = l2 - l1
    dc = c2p - c1p
    if c1p * c2p == 0:
        dh = 0.0
    elif abs(h2p - h1p) <= 180:
        dh = h2p - h1p
    elif h2p - h1p > 180:
        dh = h2p - h1p - 360
    else:
        dh = h2p - h1p + 360
    d_h = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh / 2))

    l_media = (l1 + l2) / 2
    cp_media = (c1p + c2p) / 2
    if c1p * c2p == 0:
        hp_media = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hp_media = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hp_media = (h1p + h2p + 360) / 2
    else:
        hp_media = (h1p + h2p - 360) / 2

    t = (
        1
        - 0.17 * math.cos(math.radians(hp_media - 30))
        + 0.24 * math.cos(math.radians(2 * hp_media))
        + 0.32 * math.cos(math.radians(3 * hp_media + 6))
        - 0.20 * math.cos(math.radians(4 * hp_media - 63))
    )
    d_theta = 30 * math.exp(-(((hp_media - 275) / 25) ** 2))
    r_c = 2 * math.sqrt(cp_media**7 / (cp_media**7 + 25**7))
    s_l = 1 + 0.015 * (l_media - 50) ** 2 / math.sqrt(20 + (l_media - 50) ** 2)
    s_c = 1 + 0.045 * cp_media
    s_h = 1 + 0.015 * cp_media * t
    r_t = -math.sin(math.radians(2 * d_theta)) * r_c

    return math.sqrt(
        (dl / s_l) ** 2
        + (dc / s_c) ** 2
        + (d_h / s_h) ** 2
        + r_t * (dc / s_c) * (d_h / s_h)
    )


def diferencia(color1: str, color2: str) -> float:
    """ΔE2000 entre dos colores hexadecimales."""
    return delta_e_2000(hex_a_lab(color1), hex_a_lab(color2))


def menor_diferencia(colores: Iterable[str], tipo: str | None = None) -> float:
    """Menor ΔE2000 entre todos los pares, opcionalmente bajo simulación CVD."""
    lista = [simular_cvd(c, tipo) if tipo else c for c in colores]
    return min(
        diferencia(lista[i], lista[j]) for i in range(len(lista)) for j in range(i + 1, len(lista))
    )
