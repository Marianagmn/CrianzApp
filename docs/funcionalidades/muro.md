# Muro de conexión (S13, RC-18) — reglas para firma

> **BORRADOR para firma de la investigadora (SUP-11).** Las reglas de moderación son una propuesta del equipo.

- **Dueños:**
  - Julián (lidera): pre-moderación, reportes, bloqueo, seudónimo, rate limit y sanitización;
  - Mariana: feed, publicar, reacciones, pregunta semanal y avatares anónimos.
- **Código:**
  - modelo: `domain/muro/modelo.py`;
  - web: `presentation/fase4.py` y `templates/muro/`;
  - interacción: `static/js/muro.js`;
  - datos de demo: `sinteticos/muro.py`.
- **Activación:** es fase 4, detrás de bandera (ADR-008). `/muro` solo existe con `create_app(muro=...)`.

## Reglas propuestas

1. **Pre-moderación:** nada se publica sin que un facilitador lo apruebe. `visibles()` es el único camino para armar el feed y solo deja pasar lo aprobado.
2. **Qué se puede publicar:** historias, pequeñas victorias y respuestas a la pregunta de la semana, en texto plano de hasta 500 caracteres. No se admiten enlaces, fotos ni datos que identifiquen a alguien.
3. **Se rechaza:**
   - nombres de niños o niñas, colegios, direcciones o teléfonos;
   - consejos médicos o clínicos;
   - burlas o juicios a otras familias;
   - publicidad.
4. **Si un texto revela un posible riesgo para un niño o una niña:** no se publica y se activa el flujo de escalamiento (SUP-18).
5. **Anonimato opcional:**
   - en modo anónimo se muestra «Anónimo» y un dibujo generado a partir de una semilla al azar **de la publicación**, no de la cuenta, así que dos publicaciones no se pueden enlazar por el dibujo;
   - el alias, si se usa, es un seudónimo del muro (Julián).
6. **Reacciones cerradas:** «Te acompaño», «Me identifico» y «Gracias por compartir». No hay comentarios libres en v1, y nadie ve quién reaccionó.
7. **Reportar:** cualquier persona puede reportar. Un reporte oculta la publicación hasta que la revise un facilitador (Julián).
8. **Pregunta de la semana:** la escribe el equipo facilitador.

## Pruebas

- **Feed:** solo muestra lo aprobado, tanto en el dominio como en e2e (lo pendiente no aparece).
- **Publicaciones inválidas:** se rechazan las vacías, las de más de 500 caracteres, las de tipo desconocido, las anónimas con alias y las reacciones desconocidas.
- **Seguridad y accesibilidad:** el XSS se escapa y la página es accesible (axe en claro y oscuro).
- **E2E:** publicar queda «en revisión» y cada reacción se envía una sola vez.

**Pendiente de Julián:** la API (`POST /api/v1/muro/publicaciones`, `/{id}/reacciones`, `/{id}/reportes`), la cola de moderación, el rate limit y la sanitización. Mientras no exista el blueprint `muro_api`, la pantalla es de solo lectura y lo dice (no ofrece acciones que fallarían).

## Integración sintética S13

`create_app(muro_postgres=True)` habilita el flujo para pruebas aisladas.
Cada cuidador accede al feed de su cohorte con servicio vigente. Los
moderadores se limitan al estudio de su grant, y la cola muestra texto
y estado, sin mostrar cuentas ni participantes. Los reportes ocultan el
contenido hasta revisión. Bloquear impide publicar y oculta el contenido
de la persona en esa cohorte. La pregunta semanal se ofrece por cohorte
y semana de Bogotá. Las reacciones son cerradas e idempotentes.

Los controles automáticos descartan marcas HTML, enlaces, algunos
identificadores y expresiones de riesgo. Los nombres y otros
identificadores en lenguaje natural requieren revisión humana.
Antes del piloto quedan pendientes las reglas de SUP-11 y el protocolo
de contacto/acompañamiento. Staging y producción conservan la guarda.
