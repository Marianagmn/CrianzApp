# Gimnasio relacional e insignias (S12, RC-17, RF-12)

- **Dueños:**
  - Mariana: banco de ítems, corrección, interfaz e insignias;
  - Julián (lidera S12): motor de reglas y retos diarios en el servidor, sin otorgar dos veces y sin ranking.
- **Código:**
  - banco e insignias: `recursos/gimnasio/banco.yaml`;
  - corrección: `domain/gimnasio/banco.py`;
  - interfaz: `templates/gimnasio/` y `static/js/gimnasio.js`.

## Retos

| Tipo | Qué pide | Ítems |
|---|---|---|
| Necesidades vs. conductas | Elegir qué necesidad puede haber detrás de una conducta: hambre o sed, cansancio, conexión, estímulos o control | 8 |
| Verdadero o falso | Afirmaciones sobre regulación, conexión y corrección | 8 |

- Los ítems están en **borrador**, redactados por el equipo con palabras propias y pendientes de la investigadora. El banco tiene `version`.
- **El navegador nunca recibe la respuesta correcta.** `para_el_cliente(item)` solo envía id, tipo, principio y texto; el servidor corrige con `corregir()` y devuelve si acertó y la explicación.

## Insignias (SUP-14, supuesto tipo E)

| Insignia | Criterio | Meta | Forma |
|---|---|---:|---|
| Guardián de la Conexión | Completar 7 retos de conexión | 7 | Círculo (Conexión) |
| Maestro de la Regulación | Completar los módulos de Empoderamiento y responder 5 check-ins | 6 | Cuadrado (Empoderamiento) |
| Primer paso | Responder el primer reto | 1 | Estrella |

- **Diseño:** SVG en línea con el color y la forma de cada principio del sistema de diseño.
- **Bloqueada:** contorno punteado, el texto «Bloqueada · N de M» y una barra de avance. No depende solo del color.
- **Sin ranking:** nadie más ve el progreso de otra persona.

## Contrato propuesto a Julián

```
POST /api/v1/gimnasio/respuestas   (X-CSRFToken)
  {"item": "nc01", "respuesta": "hambre_sed" | true | false}
  200 {"correcta": bool, "explicacion": str, "respuesta_correcta": str, "insignias_nuevas": [str]}
  400 ítem inexistente o respuesta fuera de las opciones (RespuestaInvalida)
```

El motor de reglas decide `insignias_nuevas`: sin otorgar dos veces y sin que el cliente pueda marcar nada como completado. La vista de progreso (`gimnasio/progreso.html`) recibe `insignias`, `obtenidas` y `avances` desde ese motor.

## Pruebas

- `tests/instrumentos/test_banco_gimnasio.py`:
  - el banco tiene los dos tipos y los tres principios;
  - corrección de cada tipo;
  - respuestas falsificadas rechazadas;
  - el cliente no recibe la respuesta.
- `tests/e2e/test_gimnasio.py`:
  - la elección viaja tal cual y la correcta no está en la página;
  - verdadero o falso se envía como booleano;
  - el estado de la insignia va en texto.
- axe en tema claro y oscuro sobre el reto y la vista de progreso.

## Integración de S12

El entorno de pruebas registra `/gimnasio` y `/gimnasio/progreso`. La
migración 0015 guarda la oferta del día con la versión y el ítem exactos,
un intento por persona y día de Bogotá y una sola adjudicación por
insignia. Las respuestas repetidas devuelven la misma corrección sin
anunciar un nuevo premio. Responder cuenta como práctica, con independencia
del acierto. Un intento de otro día u otro ítem no avanza el progreso.

El Guardián cuenta siete actividades de Conexión. Maestro de la
Regulación exige completar los módulos publicados de Empoderamiento
y responder cinco check-ins. Primer paso exige un intento.
El avance se calcula en servidor y solo lo consulta la persona titular
con sesión, participación y consentimiento vigentes. Se conserva el
banco en borrador y la gamificación sin ranking.
