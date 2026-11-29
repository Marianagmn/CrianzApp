# Wireframes v0

- **Dueña:** Mariana · **Semana:** S1 · **Para:** discutir estructura con Julián (S1) y con la investigadora (demo 1, S3)
- **Se generan con** `python -m design.wireframes` desde [`design/wireframes.py`](../../../design/wireframes.py). No se editan los SVG a mano.

Son de baja fidelidad y grises a propósito: muestran qué hay en cada pantalla y en qué orden, no cómo se ve. Los colores y la tipografía salen del [sistema de diseño](../sistema-de-diseno.md) cuando se construyan las plantillas (S2 en adelante). Los números azules remiten a las notas de cada pantalla.

Las pantallas del cuidador se diseñan para el celular primero (360 px) porque es lo que más usan los cuidadores. El dashboard es para escritorio porque lo usa el equipo facilitador en su trabajo.

## 1. Onboarding y caracterización · RC-02 · S4

![Onboarding](01-onboarding.svg)

| # | Decisión | Por qué |
|---|---|---|
| 1 | Antes de preguntar, se dice cuánto toma, qué **no** se pide y que se puede cambiar | Baja la ansiedad y cumple el principio de minimización (SUP-05) |
| 2 | «¿Por qué preguntamos esto?» abre la finalidad de cada dato | Transparencia exigida por el consentimiento informado (RC-03) |
| 3 | Progreso explícito «Paso 2 de 4» | El formulario es corto y conviene que se vea |
| 4 | Una pregunta por pantalla, opciones de 48 px, siempre «Prefiero no decirlo» | Objetivo táctil y ningún campo obligatorio que no haga falta |
| 5 | «Atrás» nunca borra lo respondido | Las preguntas viven en un YAML versionado; cambiar SUP-05 no toca la pantalla |

**Pendiente con la investigadora:** la lista final de preguntas (SUP-05) y si hace falta pedir el rango de edad de cada niño o solo del menor.

## 2. Biblioteca y micro-módulo · RC-05, RC-06 · S5

![Biblioteca](02-biblioteca.svg)

| # | Decisión | Por qué |
|---|---|---|
| 1 | Filtro por principio TBRI con chips y contador «4 módulos · 2 completados» | Es la organización que pidió la investigadora; el contador da sensación de avance |
| 2 | Completado con icono y texto, no solo con color | WCAG 1.4.1 |
| 3 | Duración y formatos visibles en la tarjeta | Ella pidió módulos de 10–15 min; el cuidador decide si le alcanza el tiempo |
| 4 | Formatos como pestañas: texto primero | «Texto estructurado priorizado» (RC-06) |
| 5 | Infografías con texto alternativo que propone el modelo de visión y aprueba una persona | Accesibilidad (WCAG 1.1.1) y la regla de que la IA no publica sola |
| 6 | «Marcar como completado» lo registra el servidor | Alimenta RC-19.3; el cliente no puede inventar el evento |

## 3. Chat con el asistente · RC-04, RC-07 a RC-09 · S6–S7

![Chat](03-chat.svg)

| # | Decisión | Por qué |
|---|---|---|
| 1 | Aviso fijo: la IA complementa, no reemplaza | RC-04, literal de la investigadora |
| 2 | Citas numeradas `[1]` junto a cada estrategia | Corrige la regresión del Avance 3 (faithfulness 0,07 frente a 0,54, [línea base](../../ia/linea-base-avance3.md)) |
| 3 | Fuentes y herramientas usadas plegadas por defecto | Se conserva del Avance 3; quien quiera verificar puede, sin saturar a quien no |
| 4 | Tarjeta que lleva al micro-módulo | RC-08 y RC-09: la respuesta enruta a la biblioteca |
| 5 | Fuente con documento y página | Trazabilidad de cada afirmación |
| 6 | Ante una señal de riesgo, la respuesta cambia por una tarjeta con dos acciones y las líneas 141, 123 y 106 | El detector es determinístico (S9); nunca diagnostica, solo deriva |

La valoración «¿Te sirvió? Sí · No» guarda solo el voto, no el texto de la conversación (ADR-005).

## 4. Check-in y práctica en casa · RC-10 a RC-12 · S7

![Check-in](04-check-in.svg)

| # | Decisión | Por qué |
|---|---|---|
| 1 | Se dice quién ve la respuesta | Confianza y consentimiento; lo ve el facilitador asignado, no el resto |
| 2 | Escala de 1 a 5 con extremos rotulados, un toque y listo | RC-11 «escala de 1 clic»; los números no dependen del color (SUP-03 fija la escala) |
| 3 | «Ahora no» siempre visible | Responder es voluntario; saltar también se mide (RC-19.1) |
| 4 | Semana con los días activos | Retroalimentación de adherencia sin compararse con otros |
| 5 | Ejercicios de la semana como casillas | RC-12; cada casilla es un evento en el servidor |
| 6 | Micro-feedback opcional con aviso de no escribir datos personales | Se analiza el sentimiento en agregado (RC-21.5) y el texto pasa por redacción de datos (S6) |

## 5. Dashboard del facilitador · RC-14, RC-19 · S8

![Dashboard](05-dashboard.svg)

| # | Decisión | Por qué |
|---|---|---|
| 1 | Navegación con alertas pendientes a la vista | Las alertas de escalamiento (S9) no pueden quedar escondidas |
| 2 | Filtro por cohorte y periodo | El facilitador solo ve sus cohortes; el backend lo impone (S4) |
| 3 | Cuatro indicadores con el ID de la variable de la investigadora | Cada número se puede rastrear a su definición ([requisitos](../../requisitos/01-requisitos-cliente.md) §3.1) |
| 4 | Línea continua y discontinua, leyenda directa y «Ver como tabla» | No depende del color y tiene alternativa accesible |
| 5 | Mapa de actividad por seudónimo y día; los grupos de menos de 5 se ocultan | Supresión de celdas pequeñas (k = 5) de Julián |
| 6 | Tabla de asignados con «Revisar» en texto e icono | RC-14 pide seguimiento por participante; solo para facilitadores asignados y con auditoría |

Las gráficas definitivas (S8) usarán los colores de los principios del sistema de diseño, que ya se verificaron con daltonismo simulado.

## Qué no está todavía

Registro, login y consentimiento (S3, con Julián), las páginas públicas (S2), el simulador, el gimnasio y el muro (fase 4, detrás de banderas). Se dibujan en la semana anterior a construirlos.
