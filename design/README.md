# design/

Fuente del sistema de diseño. La documentación está en [`docs/diseno/sistema-de-diseno.md`](../docs/diseno/sistema-de-diseno.md).

| Archivo | Qué es |
|---|---|
| `tokens.json` | Colores (claro y oscuro), tipografía, espacio, forma, movimiento y las parejas de contraste que se exigen |
| `colorimetria.py` | Contraste WCAG, simulación de daltonismo y CIEDE2000, sin dependencias |
| `generar.py` | Genera `tokens.css`, la tabla de contraste y el muestrario SVG |

Para cambiar un color, se edita `tokens.json`, se corre `python -m design.generar` y luego `pytest tests/design`.
