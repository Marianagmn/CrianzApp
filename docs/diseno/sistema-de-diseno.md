# Sistema de diseño v0

- **Dueña:** Mariana · **Semana:** S1 · **Versión:** 0.1.0
- **Fuente única:** [`design/tokens.json`](../../design/tokens.json). Todo lo demás se genera:

```bash
python -m design.generar              # regenera CSS, tabla y muestrario
python -m design.generar --comprobar  # falla si algo está desactualizado (lo corre pytest)
```

![Muestrario del sistema de diseño](img/paleta.svg)

## 1. Por qué así

CrianzApp la usan cuidadores, muchas veces desde el celular y en momentos de estrés, y facilitadores que leen un dashboard. De ahí salen cuatro decisiones:

1. **Calma antes que marca.** Fondo cálido casi blanco (`#FBF8F4`) en vez de blanco puro, un primario verde azulado sobrio y un solo acento cálido. Nada de rojo salvo para errores y seguridad.
2. **Legibilidad como requisito.** Atkinson Hyperlegible (Braille Institute, licencia OFL) distingue mejor las letras que se confunden (`I l 1`, `O 0`). Base de 16 px, interlineado de 1,5 y líneas de máximo 68 caracteres.
3. **Accesibilidad que se prueba.** Cada pareja de color que se usa está declarada y la verifica `pytest`. No basta con decir «cumple AA».
4. **Los principios TBRI tienen color, pero no dependen de él.** Empoderamiento, Conexión y Corrección aparecen en la biblioteca, en el chat y en el dashboard. Su color ayuda, pero siempre va con texto o con un icono (WCAG 1.4.1).

## 2. Tokens

### Color

| Grupo | Tokens | Uso |
|---|---|---|
| Superficies | `fondo`, `superficie`, `superficie-hundida`, `borde`, `borde-fuerte` | `borde` es decorativo; los campos de formulario usan `borde-fuerte` (≥ 3:1) |
| Texto | `texto`, `texto-suave`, `enlace` | Los enlaces van **siempre subrayados** |
| Acción | `primario`, `primario-hover`, `sobre-primario`, `primario-suave`, `acento`, `sobre-acento` | Un solo botón primario por pantalla |
| Estado | `exito`, `aviso`, `peligro`, `info` y su versión `-suave` | El mensaje lleva texto y un icono, no solo color |
| Foco | `foco` | Anillo de 3 px separado 2 px; nunca `outline: none` sin reemplazo |
| Principios TBRI | `principio-{empoderamiento,conexion,correccion}` y sus variantes `-texto` y `-suave` | El color base es para gráficas y marcas; `-texto` para etiquetas sobre `-suave` |

Hay dos temas, claro y oscuro, con los mismos nombres. El oscuro se activa por la preferencia del sistema o con `data-theme="oscuro"` en `<html>`. Con `data-theme="claro"` se fuerza el claro.

### Tipografía, espacio y forma

| Token | Valores |
|---|---|
| `--fuente-tamano-*` | Escala 1,25: `xs` 0,8 · `sm` 0,875 · `base` 1 · `lg` 1,25 · `xl` 1,563 · `2xl` 1,953 · `3xl` 2,441 rem |
| `--espacio-*` | Múltiplos de 4 px: `1` 4 · `2` 8 · `3` 12 · `4` 16 · `5` 24 · `6` 32 · `7` 48 · `8` 64 |
| `--radio-*` | `sm` 4 · `md` 8 · `lg` 16 px · `pildora` |
| `--interaccion-objetivo-tactil` | 44 px de mínimo para todo lo que se toca (WCAG 2.5.8 pide 24; usamos el criterio más estricto de 2.5.5) |
| `--movimiento-*` | 120 y 200 ms; pasan a 0 con `prefers-reduced-motion` |

## 3. Cómo se verifica

| Qué | Cómo | Dónde |
|---|---|---|
| Contraste de texto (4,5:1, criterio 1.4.3), de componentes y gráficas (3:1, 1.4.11) y del foco (3:1, tomado de 2.4.13, que es AAA) | 41 parejas por tema, 82 en total | [`contraste.md`](contraste.md) · `tests/design/test_tokens.py` |
| La fórmula de contraste y de ΔE es correcta | Contra los valores publicados de WCAG y de Sharma, Wu y Dalal (2005) | `tests/design/test_colorimetria.py` |
| Los tres principios se distinguen con daltonismo | Simulación de protanopía, deuteranopía y tritanopía (Machado, Oliveira y Fernandes, 2009) y ΔE2000 mínimo de 10 entre pares | `tests/design/test_tokens.py` |
| El CSS corresponde a los tokens | `python -m design.generar --comprobar` | `tests/design/test_generados.py` |

**Por qué ΔE2000 ≥ 10:** una diferencia de 2 a 3 ya se nota al comparar dos colores lado a lado, pero en una gráfica hay que reconocer la categoría de un vistazo y desde la leyenda. 10 es un umbral conservador. El caso más justo es tritanopía en tema claro (10,3), entre Empoderamiento y Corrección, que tienden a rojizos. Por eso las gráficas del dashboard (S8) usan además una textura o un marcador distinto por principio.

**Lo que esto no prueba:** que una pantalla concreta use bien los tokens. Eso lo cubren las pruebas de Playwright con axe-core desde S2 y la revisión de cada PR.

## 4. Reglas de uso

1. En CSS solo se usan variables (`var(--color-texto)`); un color en hexadecimal fuera de `tokens.css` es un error de revisión.
2. Para un color nuevo: se agrega a los dos temas en `tokens.json`, se declara su pareja en `verificaciones` y se regenera. Si no pasa, no entra.
3. Los estados vacío, cargando y error existen en todos los componentes desde el principio (S2).
4. Nunca se comunica algo solo con color: errores con texto e icono, principios con nombre, gráficas con leyenda directa y tabla alternativa.

## 5. Estado de v1 (S2)

| Qué | Estado |
|---|---|
| Componentes base en Jinja: botón, mensaje, estados vacío/error/cargando, tarjeta, etiqueta de principio, navegación | ✅ Hecho ([plantillas](plantillas.md)) |
| Tema oscuro revisado en pantallas reales (muestrario, 404 y páginas públicas) | ✅ Revisado a mano en S2 |
| Verificación estructural de accesibilidad en cada página | ✅ `tests/presentacion/accesibilidad.py` |
| Campo de formulario | Con las pantallas de registro (S3) |
| Tarjeta de módulo y burbuja de chat | Con la biblioteca (S5) y el chat (S6) |
| Autoalojar Atkinson Hyperlegible | ✅ Hecho: 400 y 700, subconjunto latino, precargadas, `font-display: optional` ([plantillas](plantillas.md)). El CLS se mide en `tests/e2e` (< 0,1), también con la fuente retrasada 600 ms |
| Pruebas de Playwright con axe-core | ✅ Hecho en local: WCAG 2.2 AA en claro y oscuro, 375 px, teclado y CLS. Falta el job de CI (Julián) |

## Referencias

- W3C (2023). *Web Content Accessibility Guidelines (WCAG) 2.2*. https://www.w3.org/TR/WCAG22/
- Machado, G. M., Oliveira, M. M., & Fernandes, L. A. F. (2009). A physiologically-based model for simulation of color vision deficiency. *IEEE Transactions on Visualization and Computer Graphics, 15*(6), 1291–1298. https://doi.org/10.1109/TVCG.2009.113
- Sharma, G., Wu, W., & Dalal, E. N. (2005). The CIEDE2000 color-difference formula: Implementation notes, supplementary test data, and mathematical observations. *Color Research & Application, 30*(1), 21–30. https://doi.org/10.1002/col.20070
- Braille Institute (2019). *Atkinson Hyperlegible*. https://www.brailleinstitute.org/freefont/
