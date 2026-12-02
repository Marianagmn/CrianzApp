# Capítulo (borrador) — Inteligencia artificial y visualización en CrianzApp

> Autora: Mariana Gordillo. **Borrador técnico** para pasar a la plantilla de la universidad. Las cifras salen de [evaluacion-final.md](../ia/evaluacion-final.md) y se actualizan cuando estén las corridas pendientes. Las citas bibliográficas van en formato APA en la versión final.

## 1. Introducción

CrianzApp usa la IA en **funciones acotadas y verificables**, al servicio del programa de crianza basado en TBRI y nunca como sustituto del acompañamiento humano.

El capítulo describe:
1. un asistente conversacional con recuperación aumentada (RAG) y tool calling;
2. clasificadores para métricas del estudio;
3. un detector de riesgo que prioriza el recall;
4. un simulador de práctica guionizado;
5. el apoyo a la accesibilidad del contenido (alt-text);
6. la visualización de datos del tablero.

Un principio atraviesa todo: **lo que no se puede verificar no llega a la persona**. Las citas se validan contra lo recuperado, el riesgo se detecta sin el LLM, el personaje del simulador no es generado y no se guardan conversaciones.

## 2. Del prototipo al sistema (migración M0–M3)

- **Punto de partida:** el agente del Avance 3, congelado con su línea base.
  - faithfulness 0,068 del agente frente a 0,540 del pipeline fijo;
  - abstención fuera de dominio de 3/3.
- **Migración:** se separó el agente detrás de **puertos** (`AssistantPort`, `IndiceConocimiento`, `ClienteLLM`, `BuscadorWeb`). Así las pruebas corren sin red y la app no carga proveedores si el asistente está apagado.
- **Gobernanza del corpus (M3):** un registro con versión, SHA-256 y aprobación por documento. Solo se indexa lo aprobado, y retirar un documento lo saca del índice de forma reproducible (huella del índice).

## 3. Asistente conversacional

- **Recuperación:** índice híbrido con BM25 sobre raíces en español como señal principal (el modelo de embeddings por defecto es inglés) y vectores Chroma como señal secundaria. Tiene umbrales calibrados para abstenerse fuera de dominio.
- **Citas numeradas:** cada resultado de las tools llega al modelo con un número, y la respuesta debe citar `[Fuente N]` con N existente; si no, se pide una corrección. Esto atiende la causa de la regresión del Avance 3: preguntas con `context_recall = 1` y `faithfulness = 0`.
- **Privacidad:** el historial vive en memoria del servidor con TTL (ADR-010). Solo se persiste `AssistantTurn`, sin texto. Una prueba vuelca la base de datos y los logs y verifica que ni la pregunta ni la respuesta aparecen.
- **Recomendación:** es un paso determinista, no una tool del LLM. Así solo puede recomendar módulos publicados y excluye los ya completados.

## 4. Clasificadores para el estudio

- **Principio TBRI por turno (RC-22.1):** centroides TF-IDF con términos semilla del criterio de etiquetado. Macro-F1 0,781 en validación cruzada estratificada de 5 pliegues sobre 60 preguntas sintéticas. El error principal es entre Conexión y Corrección, y coincide con la proyección PCA.
- **Sentimiento del micro-feedback (RC-21.5):** léxico con negación e intensificadores. **Sin cifra válida todavía**, porque los datos de desarrollo y prueba no son independientes del léxico.

## 5. Seguridad de la IA

- **Detector de riesgo v2:** reglas auditables con normalización de tipeos, expresiones indirectas y coloquiales, agresores distintos del cuidador y guardas de negación y de contexto educativo.
  - En un conjunto de prueba apartado antes de ajustar, el **recall** sube de 0,278 (Avance 3) a 1,000, sin falsas alarmas.
  - El conjunto es pequeño y lo escribió el equipo; la validación con expertos queda como trabajo futuro.
- **Señal al facilitador:** solo la categoría de riesgo, nunca el texto.
- **Simulador (ADR-011):** personaje guionizado con rúbrica TBRI. Elimina por diseño la superficie de prompt injection del role-play, y un riesgo real interrumpe la ficción.

## 6. Accesibilidad asistida por IA

**Alt-text de infografías:**
- el modelo de visión **propone** y una persona **aprueba o corrige**; nunca se publica sola (WCAG 1.1.1);
- se valida el tipo real de la imagen antes de enviarla;
- se mide la **tasa de aceptación sin cambios**.

## 7. Visualización de datos

El tablero sigue un método explícito:
1. **Forma antes que color.**
2. **Paleta de datos validada** con un script: banda de luminosidad, croma, separación para tres tipos de daltonismo y contraste ≥ 3:1, en claro y oscuro. La paleta de marca se rechazó por baja croma.
3. **Un solo eje.**
4. **Identidad nunca solo por color:** forma de marcador, leyenda y etiqueta directa.
5. **Tabla alternativa** en cada gráfica.
6. **Supresión de celdas pequeñas** (k = 5) para proteger la privacidad.

Las gráficas son SVG generados en el servidor (compatibles con una CSP estricta). Se verifican con axe-core y con una prueba geométrica de etiquetas solapadas. La revisión visual de capturas encontró defectos que las pruebas no veían (semanas en curso graficadas como 0 %, decimales con punto), y ahora tienen pruebas.

La **proyección PCA** de consultas y módulos muestra la separabilidad de los principios y respalda la lectura del clasificador.

## 8. Resultados

Ver la tabla de [evaluacion-final.md](../ia/evaluacion-final.md). Pendientes: Ragas del agente con citas numeradas y clasificador zero-shot, que necesitan la clave del proveedor y el corpus aprobado.

## 9. Limitaciones y trabajo futuro

- Todas las evaluaciones nuevas usan datos sintéticos escritos por el equipo. Hacen falta conjuntos de la investigadora y de profesionales.
- El clasificador queda a 0,02 de la meta; falta evaluar el zero-shot y los embeddings en español.
- El simulador sacrifica naturalidad por seguridad; un modo híbrido con filtro de salida es posible (ADR-011).
- La re-medición de faithfulness es el pendiente central.
