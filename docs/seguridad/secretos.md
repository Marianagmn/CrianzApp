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

## 5. Ante una exposición futura

| Cuándo | Qué hacer | Quién |
|---|---|---|
| Al detectarla | Avisar a Julián por un canal privado, sin pegar la clave | Quien la detecte |
| El mismo día | Rotar con el §3 completo, empezando por revocar si hay uso sospechoso | Dueño de la cuenta, con Julián |
| Si llegó a un commit | No reescribir el historial compartido sin acuerdo de los dos: la revocación es la corrección. Si además hay que limpiar el historial, se planifica en un issue privado (aviso de seguridad), porque obliga a los dos a volver a clonar | Julián y Mariana |
| Si llegó a un issue, un PR o un comentario | Editar o borrar el texto en GitHub **además** de rotar: GitHub y los buscadores pueden haberlo guardado | Autor del texto |
| Después | Registrar en §6 qué pasó, la causa y el control que faltó | Julián |
