# Gobernanza del corpus (M3)

- **Dueña:** Mariana · **Semana:** S6
- **Código:** `infrastructure/knowledge/registro.py`; comandos `flask corpus verificar` y `flask corpus rebuild`.

El corpus no está en el repositorio (SUP-20). Junto a él vive `registro.json`, que dice qué puede citar el asistente:

```json
{"version": 1, "documentos": [
  {"archivo": "tbri/conexion.pdf", "titulo": "Principios de Conexión", "version": "2013",
   "sha256": "<64 hex>", "estado": "aprobado",
   "aprobado_por": "investigadora", "aprobado_en": "2026-01-20"}
]}
```

| Estado | Efecto |
|---|---|
| `aprobado` | Se indexa si su SHA-256 coincide con el archivo. Necesita `aprobado_por` y `aprobado_en` |
| `pendiente` | No se indexa |
| `retirado` | No se indexa. Tras `rebuild` deja de recuperarse y de citarse |
| (sin registrar) | Se ignora y aparece en el informe |

- Un aprobado cuyo archivo cambió o falta **detiene** la reconstrucción: hay que revisarlo y aprobarlo otra vez.
- Las rutas no pueden ser absolutas ni contener `..`.

```bash
flask --app crianzapp:create_app corpus verificar --corpus /ruta/corpus
flask --app crianzapp:create_app corpus rebuild --corpus /ruta/corpus --indice /ruta/indice [--sin-vectores]
```

`rebuild` escribe `manifiesto_indice.json`:
- la huella del índice: SHA-256 de los documentos aprobados con sus checksums, la versión del índice, la fragmentación y el modelo de embeddings;
- la fecha;
- los documentos;
- el número de fragmentos;
- lo excluido.

Con el mismo registro y los mismos archivos, la huella es la misma: la reconstrucción es reproducible. La evaluación cita esa huella.

**Pruebas** (`tests/asistente/test_registro_corpus.py`, con documentos sintéticos):
- solo se indexa lo aprobado;
- retirar un documento lo saca del índice y cambia la huella;
- la reconstrucción es reproducible;
- un aprobado alterado detiene la reconstrucción;
- los registros inválidos se rechazan;
- los comandos de Flask funcionan.
