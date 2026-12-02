# Sentimiento del micro-feedback (S10, RC-21.5)

- **Código:**
  - `infrastructure/knowledge/sentimiento.py`;
  - evaluación: `evaluation/sentimiento/`.
- **Qué clasifica:** el comentario opcional, de hasta 280 caracteres, al terminar un módulo. Lo clasifica en positivo, neutral o negativo.
- **Qué se guarda:** en el tablero solo aparecen **conteos** con supresión k = 5. El comentario nunca se muestra uno por uno.

## Decisión: léxico, no un transformer (por ahora)

| | Léxico con negación (elegido) | Transformer en español (familia RoBERTuito) |
|---|---|---|
| Runtime | Python puro | torch, más de 1 GB, y descarga del modelo |
| ¿Se puede auditar? | Sí, palabra por palabra | No directamente |
| Comentarios cortos y concretos | Adecuado | Mejor con lenguaje variado e ironía |

**Reglas del léxico:**
- una negación en las 3 palabras anteriores invierte la polaridad («no me sirvió»);
- un intensificador la multiplica por 1,5;
- hay frases fijas negativas («para nada», «no carga») y neutras («más o menos», «regular»).

## Evaluación: todavía no hay una cifra válida

En los conjuntos sintéticos de desarrollo (30) y prueba (24) la macro-F1 es 1,00 en ambos. **Esa cifra no es una estimación válida:**
- el léxico y los dos conjuntos los escribió la misma persona en la misma sesión, así que la prueba no es independiente;
- son pocos comentarios.

La prueba en `tests/` solo funciona como regresión (macro-F1 ≥ 0,9). La medición real exige:
1. una muestra de comentarios reales del piloto, o escritos por la investigadora sin ver el léxico;
2. dos personas que etiqueten de forma independiente, con su acuerdo (kappa);
3. reportar la matriz de confusión. Si la macro-F1 queda por debajo de 0,75, se evalúa el transformer.
