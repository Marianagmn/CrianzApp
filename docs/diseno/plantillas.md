# Plantillas y componentes

- **Dueña:** Mariana · **Semana:** S2 · **Base:** [sistema de diseño v0](sistema-de-diseno.md)
- **Código:** `src/crianzapp/templates/`, `src/crianzapp/static/css/base.css`, `src/crianzapp/presentation/`

## 1. Cómo se conecta con la aplicación

La capa de presentación no crea la aplicación. La composición (`create_app`, configuración por entorno, base de datos y CSP) la lidera Julián en S2. Desde ahí se conecta con una sola llamada:

```python
from crianzapp.presentation import registrar

app = Flask("crianzapp")  # así Flask encuentra crianzapp/templates y crianzapp/static
registrar(app)  # blueprints, errores 404/500 en HTML y contexto común
```

`registrar` no lee configuración ni secretos. Las pruebas de `tests/presentacion/` usan una app mínima armada así, sin esperar a `create_app`.

## 2. Layout base

Toda página extiende `base.html` y define dos bloques: `titulo` (el `<title>` queda «Título · CrianzApp») y `contenido`, con **un solo** `<h1>`.

| Qué trae el layout | Para qué |
|---|---|
| Atkinson Hyperlegible autoalojada (400 y 700), precargada y con `font-display: swap` | Legibilidad sin depender de un proveedor externo ni abrir la CSP; el texto se ve de inmediato mientras carga |
| `lang="es-CO"` y `color-scheme` | Lectores de pantalla en español; tema claro u oscuro según el sistema |
| Enlace «Saltar al contenido» como primer elemento enfocable | WCAG 2.4.1. Aparece al tabular y lleva el foco a `<main id="contenido">` |
| `<header>`, `<nav aria-label="Principal">`, `<main>` y `<footer>` | Landmarks para navegar por regiones |
| Menú con `aria-current="page"` | La página actual se marca con fondo y subrayado, no solo con color |
| Mensajes *flash* con el componente `mensaje` | Una categoría desconocida cae en «info», no rompe la página |
| Pie con el aviso de la IA (RC-04) y las líneas 123 y 141 | Visibles en todas las páginas |

El menú se arma desde `NAVEGACION` en `presentation/__init__.py`, y **solo muestra los enlaces cuyo endpoint ya existe**. Así crece semana a semana sin romperse: el registro aparece solo cuando exista `identidad.registro` (S3). En las plantillas, `url_si_existe('endpoint')` devuelve la URL o `None`.

## 3. Componentes

En `componentes/estados.html`:

```jinja
{% from "componentes/estados.html" import mensaje, estado_vacio, estado_error, estado_cargando, etiqueta_principio %}
{{ mensaje('exito', 'Se guardó tu check-in.') }}
{{ estado_vacio('Aún no hay módulos', 'Cuando tu facilitador publique módulos, aparecerán aquí.') }}
{{ estado_error('No pudimos cargar la biblioteca', 'Revisa tu conexión e intenta de nuevo.', accion_url=..., accion_texto='Reintentar') }}
{{ estado_cargando() }}
{{ etiqueta_principio('conexion') }}
```

| Componente | Accesibilidad |
|---|---|
| `mensaje(tipo, texto, titulo)` | Icono decorativo (`aria-hidden`) más título en texto. `role="alert"` para peligro y `role="status"` para el resto |
| `estado_vacio` / `estado_error` | Dicen qué pasó y qué hacer, nunca el detalle técnico. El de error usa `role="alert"` |
| `estado_cargando` | `role="status"`, `aria-busy`. El indicador gira, pero se detiene con movimiento reducido |
| `etiqueta_principio` | Cada principio tiene color **y forma**: cuadrado (Empoderamiento), círculo (Conexión) y triángulo (Corrección) |

En CSS hay además `.boton`, `.boton--secundario`, `.boton--inactivo`, `.tarjeta`, `.rejilla`, `.acciones`, `.borrador`, `.medio` y `.visualmente-oculto`. El [muestrario de prueba](../../tests/presentacion/plantillas/muestrario.html) los reúne todos.

## 4. Reglas

1. **Nada en línea.** Ni `<script>`, ni `<style>`, ni `style=""`, ni `onclick`. La CSP de Julián no los permitirá. Lo verifican las pruebas en cada página.
2. **Nada externo.** Ni fuentes, ni scripts, ni imágenes de otro dominio. La única excepción prevista es el dominio aprobado del video (RC-01).
3. **Solo variables de `tokens.css`** en `base.css`. Un color escrito a mano hace fallar `tests/presentacion/test_estilos.py`.
4. **Nunca solo color.** Estados con texto e icono, enlaces subrayados y principios con forma.
5. **Textos provisionales marcados.** Lo que espera la revisión de la investigadora lleva la etiqueta `.borrador`.

## 5. Cómo se verifica

| Qué | Cómo |
|---|---|
| Idioma, título, un `<h1>`, niveles sin saltos, enlace de salto, landmarks, nombres accesibles, `alt`, ids únicos y nada en línea | `tests/presentacion/accesibilidad.py`, sobre el HTML de **cada** página, en cada corrida de pytest |
| Los 404 y 500 no muestran detalles internos | `test_plantillas.py` |
| `base.css` solo usa tokens que existen, foco visible y objetivo táctil de 44 px | `test_estilos.py` |
| Contraste de color | Garantizado por los tokens ([contraste](contraste.md)) y comprobado en el navegador por axe-core |
| **WCAG 2.2 A y AA con axe-core 4.14.1** en tema claro y oscuro, sobre todas las páginas, el muestrario y la 404 | `tests/e2e/test_accesibilidad.py`, en Chromium con Playwright |
| Sin scroll horizontal a 375 px (con emulación de celular táctil) | `tests/e2e` |
| Con el teclado, el primer Tab llega al enlace de salto con anillo visible, y Enter lleva el foco al `<main>` | `tests/e2e` |
| La fuente autoalojada carga y el CLS se mantiene por debajo de 0,1 | `tests/e2e` |

### Pruebas en navegador

```bash
python -m playwright install chromium  # una vez; descarga ~125 MB
python -m pytest tests/e2e             # o todo con python -m pytest
```

Sin Chromium instalado, las pruebas E2E se omiten con el motivo en el resumen y no fallan. Por eso hoy la CI no las corre: hace falta un job que instale el navegador (`python -m playwright install --with-deps chromium`). Ese job se propone a Julián, porque los workflows son suyos.

axe-core va como archivo en `tests/e2e/vendor/` (licencia MPL-2.0), con su origen y SHA-256 en `MANIFEST.json`. Una prueba falla si alguien lo modifica.

## 6. Pendientes de esta capa

- Error 403 y página de sesión vencida, cuando existan la autenticación y los permisos (S3–S4).
- Que la investigadora revise los textos marcados como provisionales (demo 1).
