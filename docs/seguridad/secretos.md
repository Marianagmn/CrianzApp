# Gestión y rotación de secretos

- **Custodia y rotación:** Julián · **Inventario de servicios:** Mariana, en [`docs/ia/servicios-externos.md`](../ia/servicios-externos.md) (fuente; aquí no se repite)
- **Riesgo que cubre:** R-11 (compromiso de proveedor, dependencia o secretos) de [`04-datos-privacidad-ia-seguridad.md`](../arquitectura/04-datos-privacidad-ia-seguridad.md) §6
- **Regla de este archivo:** el repositorio es **público**. Aquí nunca va el valor de una clave, ni un prefijo, ni los últimos caracteres, ni capturas de las consolas. Solo nombres de variables, estados y fechas.

## 1. Credenciales del proyecto

Qué servicio usa cada variable y qué se rompe si falta está en el inventario de Mariana (§1). Esta tabla agrega lo que necesita la custodia:

| Variable | Proveedor | Cuenta dueña | Entornos donde vive hoy | Quién depende | Mínimo privilegio |
|---|---|---|---|---|---|
| `GROQ_API_KEY` | Groq | **Por confirmar** | `.env` local de Mariana; copias locales del repo del Avance 3 en la máquina de Julián; Render | Agente (runtime) y taller multimodal; evaluación | Una clave por persona y por entorno. La cuota es por organización, así que separar claves no da más tokens pero sí permite revocar una sin tumbar las demás |
| `GOOGLE_API_KEY` | Google AI Studio (Gemini) | **Por confirmar** | `.env` local de Mariana; copias locales del repo del Avance 3 en la máquina de Julián | Solo evaluación (juez de Ragas) | Restringida a la *Generative Language API*. No va a runtime ni a staging |
| `TAVILY_API_KEY` | Tavily | **Por confirmar** | `.env` local de Mariana; Render | Tool `buscar_en_web` (runtime) | Una clave por persona y por entorno |

CrianzApp todavía no usa ninguna de las tres: la aplicación llega en S2, y la CI (`.github/workflows/`) corre sin secretos. Railway se revisa en la rotación: `railway.json` no declara variables, pero el panel puede tener alguna cargada.

## 2. Reglas

1. **Dónde vive un secreto:** en el `.env` local de cada persona (ignorado por Git) y, desde S15, en las variables de Railway para staging. En ningún otro lugar: ni en el repositorio, ni en issues, PRs, chats, correos o transcripciones de sesiones con asistentes.
2. **Cómo se comparte:** no se comparte. Cada persona genera la suya en la consola del proveedor, desde la cuenta del proyecto. Si alguna vez hay que pasar una, se usa un gestor de contraseñas con bóveda compartida, nunca un mensaje.
3. **Nombres en las consolas:** cada clave lleva un nombre que dice de quién es y para qué (`crianzapp-dev-mariana`, `crianzapp-eval-mariana`, `crianzapp-staging`). Así se puede revocar exactamente la que se expuso.
4. **El navegador nunca recibe una clave:** todas las llamadas salen del servidor (servicios externos §3).
5. **Toda exposición es real:** una clave que apareció en un lugar no listado en la regla 1 se considera comprometida y se rota, aunque «nadie la haya visto».
6. **Detección:** gitleaks en `pre-commit` y en la CI sobre todo el historial; secret scanning y push protection de GitHub cuando Mariana los active ([gobierno del repositorio](gobierno-repositorio.md)).

## 3. Procedimiento de rotación

Para cada clave, en este orden. Lo hace la persona dueña de la cuenta del proveedor, en la consola oficial.

1. **Identificar** la clave expuesta en la consola: nombre, fecha de creación y último uso, si el proveedor lo muestra.
2. **Revisar el uso** del período de exposición (consumo y solicitudes en el panel del proveedor). Si hay consumo que no reconoces, se registra como incidente (§5) antes de seguir.
3. **Crear la clave nueva** con el nombre de la regla 3 y, en Google, con la restricción de API.
4. **Cargarla** en los `.env` locales que la necesiten y, si siguen activos, en Render o Railway. Si un servicio del Avance 3 ya no se usa, se apaga en lugar de actualizarlo.
5. **Revocar la vieja** en la consola (borrarla o desactivarla).
6. **Verificar** las dos cosas, como dice [§4](#4-verificación): la nueva funciona y la vieja ya no.
7. **Registrar** el resultado en [§6](#6-registro) en un PR: fecha, estado y quién lo hizo. Sin valores ni capturas.

Groq borra las claves de inmediato y sin papelera, así que hay que tener la nueva cargada antes de revocar. Tavily permite tener la nueva y la vieja activas a la vez para cambiar sin cortes.

## 4. Verificación

Una rotación solo cuenta como hecha cuando se cumplen **las cuatro** condiciones. Un código HTTP por sí solo no basta: cada proveedor responde distinto, y un error puede venir de otra causa (cuota, restricción de API, red).

| # | Condición | Cómo se comprueba |
|---|---|---|
| 1 | La clave vieja ya no figura como activa | Consola del proveedor |
| 2 | La clave vieja es rechazada como **inválida** | Petición de solo lectura con la respuesta de clave inválida que documenta el proveedor (tabla siguiente) |
| 3 | La clave nueva funciona | La misma petición responde 200 |
| 4 | La integración funciona | El servicio que la usa responde con la clave nueva (chat local del Avance 3, o una corrida mínima de Ragas para Google) |

| Proveedor | Petición de verificación | Clave inválida (revocada) | Lo que **no** prueba la revocación |
|---|---|---|---|
| Groq | `GET https://api.groq.com/openai/v1/models` con `Authorization: Bearer` | HTTP 401, error `invalid_api_key` | 429 (cuota de la organización agotada) |
| Google AI Studio | `GET https://generativelanguage.googleapis.com/v1beta/models` con `x-goog-api-key` | HTTP 400, razón `API_KEY_INVALID` (Google no usa 401 para esto) | 403 (la clave existe pero la API está restringida o deshabilitada) |
| Tavily | `POST https://api.tavily.com/search` con `Authorization: Bearer` y `{"query": "prueba", "max_results": 1}` (gasta 1 crédito) | HTTP 401 | 429 o 432 (límite de plan o de uso) |

Si la clave vieja todavía responde 200 justo después de revocarla, espera unos minutos y repite. No se registra como revocada hasta que falle con la respuesta de la tabla.

### Cómo hacer la petición sin exponer la clave

En tu terminal, nunca en un chat. `read -s` no muestra lo que escribes ni lo guarda en el historial, y la cabecera se pasa por un descriptor en vez de por la línea de comandos, así que no aparece en `ps`:

```bash
read -rsp "Clave (no se muestra): " CLAVE; echo

# Groq
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' \
  -H @<(printf 'Authorization: Bearer %s\n' "$CLAVE") \
  https://api.groq.com/openai/v1/models

# Google AI Studio
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' \
  -H @<(printf 'x-goog-api-key: %s\n' "$CLAVE") \
  https://generativelanguage.googleapis.com/v1beta/models

# Tavily
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' \
  -H @<(printf 'Authorization: Bearer %s\n' "$CLAVE") \
  -H 'Content-Type: application/json' \
  -d '{"query": "prueba", "max_results": 1}' \
  https://api.tavily.com/search

unset CLAVE
```

Si una clave vieja da un código distinto del esperado, quita `-o /dev/null` para ver el motivo; los mensajes de error de los tres proveedores no repiten la clave. A Julián solo se le reporta el código y la fecha, nunca la salida completa de una petición con la clave válida.

## 5. Ante una exposición futura

| Cuándo | Qué hacer | Quién |
|---|---|---|
| Al detectarla | Avisar a Julián por un canal privado, sin pegar la clave | Quien la detecte |
| El mismo día | Rotar con el §3 completo, empezando por revocar si hay uso sospechoso | Dueño de la cuenta, con Julián |
| Si llegó a un commit | No reescribir el historial compartido sin acuerdo de los dos: la revocación es la corrección. Si además hay que limpiar el historial, se planifica en un issue privado (aviso de seguridad), porque obliga a los dos a volver a clonar | Julián y Mariana |
| Si llegó a un issue, un PR o un comentario | Editar o borrar el texto en GitHub **además** de rotar: GitHub y los buscadores pueden haberlo guardado | Autor del texto |
| Después | Registrar en §6 qué pasó, la causa y el control que faltó | Julián |

## 6. Registro

Estado de las claves del Avance 3, que quedaron en texto plano en chats y transcripciones de sesiones de trabajo (plan S1). Se actualiza en un PR con cada avance; una fila pasa a **Rotada** solo cuando se cumplen las cuatro condiciones del §4.

| Credencial | Cuenta dueña | Nueva creada y cargada | Vieja revocada (consola) | Vieja rechazada (§4) | Nueva e integración OK (§4) | Estado | Fecha | Quién |
|---|---|---|---|---|---|---|---|---|
| Groq, clave 1 expuesta | Por confirmar | — | — | — | — | **Pendiente** | — | — |
| Groq, clave 2 expuesta | Por confirmar | — | — | — | — | **Pendiente** | — | — |
| Google AI Studio | Por confirmar | — | — | — | — | **Pendiente** | — | — |
| Tavily | Por confirmar | — | — | — | — | **Pendiente** | — | — |

| Entorno | Qué hay que hacer | Estado |
|---|---|---|
| `.env` local de Mariana | Reemplazar por sus claves nuevas | Pendiente |
| Copias locales del repo del Avance 3 (Julián) | Reemplazar o borrar el `.env` de cada copia | Pendiente |
| Render (servicio del Avance 2/3) | Actualizar Groq y Tavily, o apagar el servicio | Pendiente |
| Railway | Revisar qué variables tiene; actualizar o apagar | Pendiente |
| CrianzApp (repo y CI) | No usa claves; gitleaks no encuentra secretos en el historial (local, 2026-11-28) | Verificado en local; falta la ejecución en CI |
