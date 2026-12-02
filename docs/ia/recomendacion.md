# Recomendación de micro-módulos desde el chat (S7, RC-08, RC-09)

- **Código:**
  - puerto: `application/content/recomendacion.py`;
  - adaptador: `infrastructure/content/recomendador.py`;
  - integración: `Chat.conversar`.

## Decisión: un paso determinista, no una tool del LLM

El plan proponía una tool `recomendar_modulo`. Se implementó como un paso del servicio de chat, después de la respuesta del agente:

| | Tool del LLM | Paso determinista (elegido) |
|---|---|---|
| ¿Puede inventar un módulo? | El modelo escribe el nombre o la ruta | **No:** solo devuelve módulos publicados que vienen de la base de datos |
| Costo | Una o dos llamadas más al LLM por turno | Cero tokens |
| ¿Se puede probar sin red? | Solo con un LLM simulado | Sí, determinista |
| ¿Excluye lo ya visto? | El modelo no conoce la cuenta | Sí: excluye los módulos que la cuenta completó |

**Cómo funciona:**
- Similitud TF-IDF entre la pregunta y el título (que pesa doble), la descripción y el texto de cada módulo **publicado**.
- Si el módulo es del principio del turno, suma 0,05.
- Umbral de 0,08: por debajo no se recomienda nada. Por ejemplo, «¿capital de Francia?» no recibe recomendación.
- Como máximo 2 módulos. En turnos de riesgo (`safety`) no se recomienda nada.

**En la interfaz:**
- El chat muestra «Para profundizar en la biblioteca».
- Los enlaces se construyen en el navegador como `/biblioteca/modulo/<slug>`. Un slug que no cumple el patrón se descarta: una prueba e2e intenta con `javascript:`.
