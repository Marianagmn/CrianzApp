# Instrumentos de experiencia (S10, RC-21, RC-23)

- **Dueños:**
  - Mariana: motor, interfaz y puntuación;
  - Julián: cuándo se aplica cada escala (pre, post, seguimiento), consentimiento por finalidad, guardado y export seudonimizado (RF-16).
- **Código:**
  - definición: `recursos/instrumentos/<codigo>.yaml`;
  - puntuación: `domain/instruments/escalas.py`;
  - carga: `infrastructure/instrumentos.py`;
  - interfaz: `templates/instrumentos/cuestionario.html` y `static/js/instrumentos.js`.

## Estado de cada escala

| Escala | Requisito | Ítems y rango | Puntuación | Fuente | Licencia | Estado |
|---|---|---|---|---|---|---|
| **SUS** | RC-21.1 | 10 ítems, 1–5 | Brooke: impares (x−1), pares (5−x); la suma × 2,5 da 0–100. El promedio de referencia es 68 | Brooke (1996) | Uso libre con atribución | Textos: adaptación del equipo, **por validar** (SUP-10) |
| **NPS** | RC-21.6 | 1 ítem, 0–10 | Grupo: % promotores (9–10) − % detractores (0–6), de −100 a 100 | Reichheld (2003) | Pregunta estándar | Listo |
| **UES-SF** | RC-21.3 | 12 ítems, 1–5; 4 subescalas de 3 (atención focalizada, usabilidad percibida —**inversa**—, estética, recompensa) | Promedio por subescala y total | O'Brien, Cairns y Hall (2018) | Verificar la versión en español | **Textos pendientes** (los elige la investigadora) |
| **WAI-SR adaptado** | RC-21.4 | 12 ítems, 1–5; meta, tarea, vínculo | Promedio de 1 a 5 (lo que pidió ella) | Hatcher y Gillaspy (2006) | Verificar permiso de uso y de adaptación | **Textos y asignación de ítems pendientes de verificar** |
| **Usabilidad del chatbot** | RC-21.2 | 11 ítems provisionales, 1–5 | % del máximo | Pendiente de SUP-10 («ITA-BUS B / uMARS»). Candidata: BUS-11 (Borsci et al., 2022) | Pendiente | **Pendiente de SUP-10** |

**Por qué hay textos pendientes:**
- No se reproducen ítems de escalas con licencia ni se traducen por cuenta propia: la investigadora elige la versión validada en español.
- El motor ya implementa la estructura y la puntuación. Cuando lleguen los textos, solo cambia el YAML (nueva `version`, `borrador: false`).
- Una prueba exige que todo instrumento con un texto «pendiente» esté marcado como borrador, y la pantalla muestra esa etiqueta.

## Reglas del motor

- **Respuestas:** solo enteros en el rango del instrumento, todas obligatorias y sin campos libres. Cualquier otra cosa se rechaza (`RespuestaInvalida`).
- **Ítems inversos:** se recodifican como `máximo + mínimo − valor` antes de promediar.
- **Puntuación:** se calcula en el servidor a partir de las respuestas. El navegador nunca envía puntajes.

## Contrato propuesto a Julián (guardado y programación)

```
POST /api/v1/instrumentos/<codigo>/respuestas   (X-CSRFToken)
  {"version": "<version del YAML>", "respuestas": {"s01": 4, ...}}
  201 guardado (el servidor puntúa con domain/instruments)
  409 ya respondido en esta etapa (pre, post o seguimiento) · 400 inválido · 403 sin consentimiento de investigación
```

La interfaz (`cuestionario.html` con `data-guardar`) ya envía ese cuerpo y muestra los errores (`tests/e2e/test_cuestionario.py`).

## Pruebas

`tests/instrumentos/test_escalas.py`:
- **SUS:** 50 (todo neutral), 100, 0 y un caso de 85 calculado a mano.
- **NPS:** individual y de grupo (30 calculado a mano).
- **UES-SF:** inversión de la usabilidad percibida.
- **Escala del chatbot:** % del máximo.
- **Rechazos:** fuera de rango, booleanos, texto y campos extra.

## Programación y guardado en S10

En el entorno de pruebas el rol de mantenimiento programa una ventana que
fija la definición exacta del instrumento. El CLI rechaza etapas repetidas
con distinta configuración, ventanas solapadas y cambios de definición
sin un nuevo número de versión. Los cuestionarios con textos pendientes
conservan la etiqueta de borrador.

```sh
flask --app crianzapp estudio programar-instrumento nps --cohorte C-01 --etapa pre \
  --desde 2026-12-07T08:00:00-0500 --hasta 2026-12-14T08:00:00-0500
```

El cuidador inscrito consulta `/instrumentos`. Cada etapa requiere servicio
e investigación vigentes y permite una respuesta. El navegador aporta
`Idempotency-Key` (UUID), versión y respuestas, y el motor puntúa en el
servidor. Un reintento del mismo cuerpo devuelve 200; una clave reutilizada
con otros datos devuelve 409.

## RF-16, exportación de investigación

La investigadora con un grant del estudio solicita un permiso con
`POST /api/v1/research/exports`, cuerpo `{"estudio":"UUID"}` y CSRF.
La solicitud exige autenticación en los últimos quince minutos.
El permiso dura quince minutos, requiere la sesión de la misma investigadora
y admite revocación con `DELETE` y CSRF. Cada descarga revalida el grant,
la pertenencia al enviar y el consentimiento actual. CSV incluye un
seudónimo derivado para el estudio, código de cohorte, instrumento, versión,
etapa, puntajes y respuestas numéricas. Mantener las exportaciones
custodiadas y validar el tratamiento de las copias antes del piloto.
Una rotación de la clave de aplicación cambia los seudónimos de futuras
descargas. La custodia de una clave estable de investigación queda pendiente.
