# Tablero del proyecto

- **Lidera:** Mariana (S1) · **Carga:** Mariana RC-01 a RC-12; Julián RC-13 a RC-23 y los controles de seguridad
- **Dónde:** GitHub Projects del repositorio, vista de tablero

## 1. Qué está como código y qué no

| Qué | Dónde | Cómo cambia |
|---|---|---|
| Etiquetas | [`.github/backlog/etiquetas.json`](../../.github/backlog/etiquetas.json) | PR + sincronizar |
| Hitos (uno por semana) | [`.github/backlog/hitos.json`](../../.github/backlog/hitos.json) | PR + sincronizar |
| Issues de requisitos (RC) | [`.github/backlog/requisitos.json`](../../.github/backlog/requisitos.json) | PR + sincronizar |
| Estado de cada issue (columna, `status:*`, asignado) | GitHub | A mano en el tablero |
| Bugs, decisiones y controles de seguridad nuevos | GitHub, con las [plantillas](../../.github/ISSUE_TEMPLATE/) | A mano |

Los requisitos están como código porque salen de un documento de la investigadora y deben poder rastrearse a él. Si ella pide un cambio, se edita el JSON en un PR (queda la historia) y se sincroniza. Lo que se mueve todos los días, como el estado o el asignado, vive solo en GitHub.

## 2. Sincronizar

```bash
python scripts/github/sincronizar_backlog.py                  # muestra el plan; no usa red
GITHUB_TOKEN=<token> python scripts/github/sincronizar_backlog.py --aplicar
GITHUB_TOKEN=<token> python scripts/github/sincronizar_backlog.py --aplicar --proyecto <n>
```

- El token es *fine-grained*, solo para este repositorio, con permisos de **Issues: read and write**. Para `--proyecto` necesita además **Projects: read and write** en la cuenta. Que dure 7 días.
- El script es idempotente: crea lo que falta y actualiza títulos y cuerpos, pero nunca borra ni cierra nada, y no toca las etiquetas de estado de un issue existente.

## 3. Columnas

| Columna | Entra cuando | Etiqueta |
|---|---|---|
| Backlog | Existe el issue | `status:needs-triage`, `status:needs-client` o `status:needs-research` |
| Listo | Tiene criterio de aceptación y nada lo bloquea | `status:ready` |
| En curso | Alguien abrió la rama | `status:in-progress` |
| En revisión | Hay PR abierto | — |
| Hecho | El PR se fusionó y pasó la CI | `status:done` |

Reglas:

1. Un issue con `status:needs-client` no pasa a Listo.
2. Máximo dos issues En curso por persona.
3. Cada viernes se revisa el tablero (regla 4 del plan): quien tenga más de dos días de retraso cede una tarea compartida.
4. Lo que la investigadora pida después de una demo entra con `cambio-cliente` y se prioriza en la retrospectiva.
