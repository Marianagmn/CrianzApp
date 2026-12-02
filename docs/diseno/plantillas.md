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
| Atkinson Hyperlegible autoalojada (400 y 700), ambas precargadas y con `font-display: optional` | Legibilidad sin depender de un proveedor externo ni abrir la CSP. El texto se ve de inmediato y nunca cambia de fuente a mitad de lectura: con `swap`, una fuente que llegaba tarde recomponía la navegación (CLS ≈ 0,4, intermitente en la CI). Si la fuente no llega en ~100 ms, esa página usa la del sistema y la siguiente ya la toma de la caché |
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

## 3.1 Formularios (S3)

Los formularios de identidad siguen el contrato de Julián ([autenticación](../seguridad/autenticacion.md)): la página es Jinja y la escritura va por JSON a la API, en el mismo origen, con `X-CSRFToken`.

```jinja
{% from "componentes/formularios.html" import campo, resumen_errores, mensaje_resultado %}
<form data-api="/api/v1/auth/login" data-exito="/mi-cuenta" data-error401="El correo o la contraseña no coinciden." novalidate>
  {{ resumen_errores() }}
  {{ campo("email", "Correo electrónico", tipo="email", autocomplete="username") }}
  {{ campo("password", "Contraseña", tipo="password", autocomplete="current-password") }}
  <button class="boton" type="submit">Ingresar</button>
</form>
```

| Pieza | Qué hace |
|---|---|
| `campo(...)` | `<label>` visible, ayuda y error asociados con `aria-describedby`, `autocomplete` correcto para gestores de contraseñas, y `minlength`/`maxlength` iguales a los del servidor. `enviar=False` para campos que no van a la API, como la confirmación de contraseña |
| `resumen_errores()` | Aparece al fallar, recibe el foco y enlaza a cada campo con error (WCAG 3.3.1 y 3.3.3). Cada campo marca `aria-invalid` y muestra su error con texto e icono |
| `mensaje_resultado()` | Respuestas **neutras** (registro y recuperación): nunca dicen si una cuenta existe |
| `static/js/formularios.js` | Módulo propio, compatible con la CSP: valida con las reglas del servidor antes de gastar un intento, envía JSON con CSRF, traduce `error.code` a mensajes claros, actualiza el token tras el login y solo navega a rutas internas (`data-exito`) |
| `data-token` | En «confirmar correo» y «restablecer contraseña», toma el token del fragmento con `tomarTokenDeEnlace`, lo borra del historial antes de cualquier solicitud y lo envía solo en el cuerpo |
| `data-errorNNN` | Mensaje propio para un código HTTP de ese formulario (p. ej. `data-error401` en el login) |

### Pantallas de identidad

| Ruta | Plantilla | Notas |
|---|---|---|
| `/registro` | `identidad/registro.html` | Pide el código de invitación (RF-01, HU-01) |
| `/ingresar` | `identidad/login.html` | Error genérico: no revela qué dato falló |
| `/recuperar-clave` | `identidad/recuperar.html` | Respuesta neutra |
| `/verificar-correo` | `identidad/verificar.html` | Botón explícito: un enlace no confirma solo, por si lo abre un previsualizador de correo |
| `/restablecer-clave` | `identidad/restablecer.html` | Avisa que cierra todas las sesiones |
| `/mi-cuenta` | `identidad/inicio.html` | Estado de consentimientos, cambio de contraseña y cierre de sesión |
| `/consentimientos` | `identidad/consentimientos.html` | Aviso por capas (RC-03): resumen en lenguaje sencillo por finalidad (`_finalidades.html`), texto completo de la versión publicada en un `<details>`, y aceptar o retirar cada una por separado. Marcado BORRADOR (SUP-17) |

Sin sesión, las pantallas privadas responden 401 con una página que invita a ingresar. La API sigue respondiendo JSON. El menú muestra «Ingresar» o «Mi cuenta» según la sesión.

## 3.2 Caracterización multipaso (S4, RC-02, wireframe 1b)

| Ruta | Plantilla | Notas |
|---|---|---|
| `/caracterizacion` | `onboarding/caracterizacion.html` | Privada (401 sin sesión), `Cache-Control: no-store`. Se enlaza desde «Mi cuenta» |

- **Las preguntas salen del esquema**, no de la plantilla: `recursos/onboarding/caracterizacion.yaml` define códigos y versión; `onboarding/_preguntas.html` solo da el texto de cada código. Una prueba exige que coincidan exactamente.
- **Un `<fieldset>` con `<legend>` por pregunta**, solo opciones cerradas (radios de 48 px) y siempre «Prefiero no decirlo». Sin JavaScript se ven todas juntas.
- `static/js/onboarding.js` muestra un paso a la vez con «Paso N de 4» (`aria-live`), lleva el foco a la pregunta, no avanza sin respuesta y «Atrás» conserva lo marcado. Lee las respuestas guardadas con `GET /api/v1/me/onboarding` y guarda con `PUT` (`version` + `answers`, `X-CSRFToken`).
- Errores: 409 `onboarding_version` pide recargar; 404 explica que falta el vínculo con un grupo o el consentimiento de investigación (la API no distingue cuál, a propósito).
- Mientras `draft: true`, la página muestra la etiqueta de borrador SUP-05.
- En `tests/e2e` la ruta de prueba `/_caracterizacion` sirve la misma plantilla sin sesión, e intercepta la API con `page.route`.

## 3.3 Biblioteca (S5, RC-05, RC-06)

| Ruta | Plantilla | Notas |
|---|---|---|
| `/biblioteca` | `biblioteca/indice.html` | Los tres principios en orden, con sus módulos publicados y «Completado» en texto |
| `/biblioteca/<principio>` | `biblioteca/principio.html` | Estado vacío si todavía no hay módulos |
| `/biblioteca/modulo/<slug>` | `biblioteca/modulo.html` | Un bloque por formato. Botón «Marcar como completado» (`formularios.js`, `POST /api/v1/content/modules/<slug>/completion`) |

- Las tres pantallas son privadas (401 sin sesión) y con `no-store`. Sin el consentimiento de servicio responden 403 con `sin_servicio.html`, que enlaza a los consentimientos.
- El contenido es texto plano escapado por Jinja: un `<script>` en el contenido se muestra como texto (prueba XSS).
- Cada formato lleva su alternativa:
  - infografía con `alt` revisado;
  - video en `iframe` con `title`, `sandbox` y transcripción en un `<details>`;
  - descargable con tipo y tamaño en el enlace.
- En `tests/e2e` las rutas de prueba `/_biblioteca` y `/_modulo` muestran los ejemplos sin sesión, para axe en tema claro y oscuro y para el ancho de 375 px.

## 3.4 Chat del asistente (S6, RC-07)

| Ruta | Plantilla | Notas |
|---|---|---|
| `/asistente` | `asistente/chat.html` + `static/js/chat.js` | Privada, `no-store` y con consentimiento de servicio. Sin asistente habilitado muestra «todavía no está disponible» y no carga el JS |

- **Texto seguro:** todo se pinta con `textContent`. El HTML del modelo se ve como texto (prueba e2e con `<img onerror>`).
- **Fuentes:** las citas `[Fuente N]` se acompañan de una tabla («Fuentes citadas») con `caption` y encabezados.
- **Teclado:** Enter envía y Mayús+Enter hace un salto de línea.
- **Estado y errores:** el estado se anuncia con `role=status`. Si hay un error, la pregunta queda en el campo y se explica (400, 401, 403, 429, 503).
- **Nueva conversación:** el botón olvida el historial en el servidor ([ADR-010](../arquitectura/adr/ADR-010-historial-servidor-ttl.md)).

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

Sin Chromium instalado, las pruebas E2E se omiten en local con el motivo en el resumen. En la CI, el job `e2e` (de Julián) instala Chromium y fija `CRIANZAPP_EXIGIR_E2E=1`: ahí fallan en lugar de omitirse.

axe-core va como archivo en `tests/e2e/vendor/` (licencia MPL-2.0), con su origen y SHA-256 en `MANIFEST.json`. Una prueba falla si alguien lo modifica.

## 6. Pendientes de esta capa

- Que la investigadora revise los textos marcados como provisionales (demo 1).
