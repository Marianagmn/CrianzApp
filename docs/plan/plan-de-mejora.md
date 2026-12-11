# Plan de mejora y versiones futuras

- **Fecha:** 2026-12-02. **Base:** [auditoría integral](../auditoria/auditoria-integral.md) (A1–A10, §3–§8) y la matriz de trazabilidad de la v1.0 (PR #59).
- **Estado:** PROPUESTA de Mariana para acordar con Julián y, en lo que toca al estudio, con la investigadora. No reemplaza el [plan de trabajo](plan-de-trabajo.md): usa el margen que dejó adelantar el código.
- **Regla:** ninguna mejora se da por lograda sin su criterio de «listo» (§6). Las metas numéricas son propuestas hasta acordarlas.

## 1. La oportunidad: cuatro meses de margen

Según el [calendario](plan-de-trabajo.md#3-calendario), hoy es la **S1** y la entrega de la v1.0 es la **S16 (5 – 9 abr 2027)**. La parte de Mariana de S1–S16 ya está en `main` y la de Julián va por S10 en PR (#55–#58). El margen alcanza para tres cosas que el plan original no tenía:

1. **Validar antes:** la prueba de usabilidad estaba en S15, una semana antes de la entrega, sin tiempo para corregir lo que encontrara. Se adelanta a febrero.
2. **Diseñar para la adherencia:** la auditoría identificó la retención como el mayor riesgo del estudio (§5). Las funciones que la atacan entran **antes** de la v1.0, no después.
3. **Un piloto pequeño con datos sintéticos primero:** ensayar la operación completa (inscripción, semanas, tablero, escalamiento) antes de tocar datos reales.

## 2. Hoja de ruta por versión

```mermaid
timeline
  title CrianzApp: versiones
  dic 2026 : v0.9.0 preliminar (base integrada)
           : v0.10.0 Demo 1 (correcciones y núcleo seguro)
  ene 2027 : v0.11.0 Adherencia (Mi semana, facilitador visible, PWA, recordatorios)
  feb 2027 : v0.12.0 Lista para staging (controles de S5–S10, usabilidad aplicada)
  mar 2027 : v0.13.0 Fase 4 controlada y ensayo general sintético
  abr 2027 : v1.0.0 Entrega de la tesis
  después  : v1.1 piloto real · v1.2 experimentos · v2.0 plataforma de investigación
```

| Versión | Cuándo | Objetivo | Qué entra | Criterio de salida |
|---|---|---|---|---|
| **0.9.0** | Dic (#59) | Congelar la base integrada | S1–S16 de Mariana, S1–S4 de Julián | Tag y release preliminar |
| **0.10.0** | Antes de la Demo 1 (14 – 18 dic) | Corregir lo que da datos incorrectos y cerrar el núcleo | Inscripción (#55), A1 zona horaria, A2 un worker, #60 gráfica, 8 checks obligatorios | Demo 1 hecha con un recorrido real: registro → inscripción → caracterización → módulo |
| **0.11.0** | Ene (S4–S7) | Que la gente vuelva | «Mi semana», facilitador visible, recordatorio con hora elegida, PWA instalable, audio de módulos, sugerencias en el chat | Embudo E1 medible en el entorno sintético; Demo 2 |
| **0.12.0** | Feb (S8–S10) | Lista para staging | #56–#58 fusionados; usabilidad E2 aplicada y hallazgos de severidad 3–4 corregidos; caché y logs (A6, A9) | Staging arriba con datos sintéticos; Demo 3 |
| **0.13.0** | Mar (S11–S14) | Fase 4 con controles y ensayo general | Controles de S11–S13 (Julián); WhatsApp en modo de prueba; refactorización A3–A4; pentest 2 | Ensayo de 2 semanas con una cohorte sintética completa; Demo 4 |
| **1.0.0** | 5 – 9 abr (S16) | Entrega | [Lista de publicación](../cierre/publicacion-v1.md) completa | Tag `v1.0.0`; tesis y video |
| **1.1** | Tras el aval de ética | Piloto real | Primera cohorte real; textos aprobados; protocolo SUP-18 firmado | Datos del piloto según el protocolo |
| **1.2** | Durante el piloto | Aprender qué funciona | Estudios E4 (hora del recordatorio) y E5 (factorial 2 × 2) | Análisis con la investigadora |
| **2.0** | Futuro | Plataforma reutilizable | Historial compartido, varios cuidadores por hogar, modo sin conexión, otros programas además de TBRI | Decisión de continuidad del proyecto |

## 3. Qué hacer ahora (2 – 18 de diciembre)

Ordenado por impacto. Cada fila es un PR pequeño contra `main`: nada de apilar.

| # | Acción | Responsable | Esfuerzo | Por qué ya |
|---|---|---|---|---|
| 1 | Confirmar los 8 checks obligatorios en el ruleset | Mariana (sudo en GitHub) | 2 min | Está a un clic |
| 2 | Fusionar #59 (0.9.0), #60 (gráfica) y #61 (esta documentación) y crear el tag `v0.9.0` | Julián aprueba; Mariana fusiona | 30 min | Ya están en verde |
| 3 | Actualizar #55 con `main`, marcarlo listo y fusionarlo | Julián; Mariana ya lo aprobó | 1 h | Desbloquea todo lo demás |
| 4 | **A1:** zona horaria del estudio (`CRIANZAPP_ZONA_HORARIA`, `America/Bogota`) en el tablero y en los check-ins | Mariana (tablero), Julián (`config.py`, #57) | 2 h | Evita datos corridos un día |
| 5 | **A2:** Gunicorn con 1 worker y 4 hilos mientras el historial sea local | Julián | 30 min | Evita que el chat pierda el contexto |
| 6 | Desapilar #56 → #57 → #58 contra `main`, uno por semana | Julián, con revisión de Mariana | 3 semanas | Repite la lección de #53 |
| 7 | Enviar a la investigadora el comunicado de supuestos y el documento de escenarios (SUP-12) | Mariana | 1 h | Sus respuestas tardan; todo lo demás depende de ellas |
| 8 | Proponerle a la investigadora los estudios E1–E7 y la pantalla «Mi semana» | Mariana | Reunión de 30 min (Demo 1) | Si se aceptan, entran en el protocolo de ética |
| 9 | Ensayar la Demo 1 con `servir_demo.py` y la inscripción de #55 | Ambos | 1 h | El recorrido real reemplaza a los atajos de prueba |

## 4. Líneas de trabajo (enero – abril)

### 4.1 Corrección y calidad técnica

| Mejora | Origen | Versión | Responsable |
|---|---|---|---|
| Partir los `registrar` en blueprints por recurso; `agente.responder` en pasos | A3 | 0.13 | Cada quien su módulo |
| Dividir `base_local.py` en lectura, troceo e índice | A4 | 0.13 | Mariana |
| Consulta directa de módulos vistos | A5 | 0.11 | Mariana |
| Estáticos con hash y caché larga | A6 | 0.12 | Mariana |
| Un solo comando de verificación de tipos, local igual a CI | A7 | 0.10 | Mariana |
| Logs JSON con `request_id`, latencia y errores por ruta | A9 | 0.12 | Julián |
| Excepciones de tipo correctas | A10 | 0.10 | Ambos |
| Prueba de carga básica (50 usuarios simultáneos en staging) | Nuevo | 0.12 | Julián |
| Prueba con lector de pantalla real (NVDA y TalkBack) | Auditoría §0 | 0.12 | Mariana |

### 4.2 Producto y adherencia (Mariana)

| Mejora | Variable que debería mover | Versión |
|---|---|---|
| **«Mi semana»**: inicio con una sola acción sugerida (módulo, práctica o check-in de la semana del programa) | RC-19.3, RC-20.2 | 0.11 |
| **Facilitador visible**: nombre, foto y mensaje semanal; «tu facilitadora vio tu práctica» | RC-19.1, RC-20.2 | 0.11 (la vista del facilitador depende de #57) |
| **Primer valor en menos de 2 minutos**: un módulo corto antes de la caracterización completa | Embudo E1 | 0.11, si la investigadora lo acepta (cambia el orden de RC-02) |
| **Recordatorio con hora elegida** (web; WhatsApp en 0.13) | RC-19.4, RC-19.2 | 0.11 |
| **PWA instalable**: manifiesto, ícono y `theme-color` | RC-19.2 | 0.11 |
| **Audio en cada módulo** (voz aprobada por la investigadora) | RC-19.3 | 0.11 |
| **Sugerencias de preguntas** al abrir el chat, una por principio | RC-22.1 | 0.11 |
| **Tarjetas «para la nevera»** descargables por principio | RC-12 | 0.12 |
| **Progreso sin rachas** e insignias ligadas a la práctica en casa | RC-12, RC-20.2 | 0.11 (ajuste del gimnasio) |
| Página pública con video y preguntas frecuentes | Reclutamiento | Cuando llegue el video (SUP-08) |

### 4.3 IA (Mariana)

| Mejora | Hoy | Meta propuesta | Depende de |
|---|---|---|---|
| Clasificador de principio | Macro-F1 0,781 | ≥ 0,80 con etiquetas de la investigadora | 30 preguntas etiquetadas |
| Detector de riesgo | Recall 1,000 en un conjunto pequeño escrito por el equipo | Recall ≥ 0,95 en un conjunto de expertos, sin bajar la precisión de forma que satura la cola | Casos de expertos (SUP-18) |
| Re-medir Ragas | Pendiente | Al menos la línea base del Avance 3 en fidelidad y relevancia | Clave de Groq y corpus aprobado |
| Sentimiento del micro-feedback | Sin cifra válida | Primera cifra con una muestra real etiquetada | Piloto |
| Evaluación continua | Manual | Corrida programada mensual del golden set, con resultado en el PR | Presupuesto de tokens |

### 4.4 Seguridad y operación (Julián)

Según su [inventario S5–S16](inventario-julian-s5-s16.md): #56–#58 (S5–S10); controles de S11–S13 (red-team del simulador, API y motor del gimnasio, moderación del muro, HMAC y opt-in de boosters); S14 (pentest 2, SBOM, restauración probada); S15 (staging, monitoreo, runbook); D7 y D8 con la institución.

### 4.5 Investigación (con la investigadora)

| Estudio | Cuándo | Para qué versión |
|---|---|---|
| E1 Embudo de entrada | Desde 0.11 en sintético; real en 1.1 | Detecta dónde se pierde la gente |
| E2 Usabilidad (5–8 personas, SUS) | **Feb**, adelantada desde S15 | Corrige antes de la v1.0 |
| E3 Benchmark heurístico frente a 2–3 apps parentales | Ene | Capítulo de diseño de la tesis |
| E6 Diario de 2 semanas | Durante el piloto (1.1) | Uso en la vida real |
| E4 Hora del recordatorio (micro-aleatorizado) | 1.2 | Optimización de boosters |
| E5 Componentes 2 × 2 (chat × contacto del facilitador) | 1.2, si hay cohortes suficientes | OE-5 y OE-8 |
| E7 Alianza digital y adherencia | 1.1 | OE-6 y OE-8 |

### 4.6 Tesis y difusión

- **Capítulo de IA:** separar lo medido de lo pendiente con la misma honestidad de la auditoría.
- **Capítulo de diseño:** el sistema de diseño, la accesibilidad verificada y el benchmark E3.
- **Contribución metodológica:** una definición operativa y reproducible de adherencia digital (RC-19 y RC-20), que es justo lo que la literatura echa en falta (auditoría §5.1).
- **Video y presentación:** mostrar un recorrido real, no capturas.
- **Artículo:** después del piloto, un artículo corto sobre el diseño de la plataforma y la medición de adherencia sin guardar conversaciones.

## 5. Indicadores de éxito

Metas **propuestas**: se fijan con la investigadora antes del piloto y no se ajustan después de ver los datos.

| Indicador | Cómo se mide | Meta propuesta |
|---|---|---|
| Usabilidad (SUS) | E2 | ≥ 68, el promedio de referencia de la escala |
| Llegar al primer módulo | E1: invitaciones con al menos un módulo completado | A acordar después del ensayo sintético |
| Retención longitudinal | RC-20.2 | A acordar. Referencia: la retención mediana en apps de bienestar fue del 3,9 % a 15 días; un programa con facilitación debería superarla con holgura |
| Respuesta a check-ins | RC-19.1 | A acordar |
| Calidad de la IA | Clasificador, detector y Ragas (§4.3) | Las de §4.3 |
| Salud técnica | CI, cobertura, accesibilidad | 8/8 checks; cobertura ≥ 90 %; 0 violaciones de axe |

## 6. Definición de «listo» para cada mejora

1. PR pequeño contra `main` con pruebas y la documentación del cambio en el mismo PR.
2. 8 checks en verde y aprobación del otro integrante.
3. Si cambia una ruta, una tabla, un módulo o una decisión: actualizar la [arquitectura](../arquitectura/08-arquitectura-implementada.md), el [diccionario](../datos/diccionario.md) o un ADR.
4. Si toca a participantes: texto revisado por la investigadora o marcado BORRADOR.
5. Si promete una métrica: cifra medida o «pendiente» con su causa.

## 7. Riesgos del plan

| Riesgo | Señal temprana | Mitigación |
|---|---|---|
| Las respuestas de la investigadora tardan | Supuestos sin respuesta en la Demo 1 | Agenda fija de demos con decisiones cerradas («hicimos X, ¿lo dejamos?»); los textos siguen como BORRADOR sin bloquear |
| Se vuelven a apilar PR | Un PR con base distinta de `main` | Regla: un PR a la vez por persona y por área; se fusiona antes de abrir el siguiente |
| Funciones de adherencia que no ayudan | E1 y E2 no muestran cambio | Todo lo de 0.11 es pequeño y reversible; se retira lo que no sirve |
| Sobrecarga del facilitador | Mensajes semanales sin enviar | Plantillas de mensaje y tablero que muestre solo lo accionable |
| El aval de ética llega tarde | Sin fecha a mitad de enero | La v1.0 se entrega con datos sintéticos y el piloto pasa a 1.1, como ya prevé el plan |
| Cuota de la API de IA | Evaluaciones fallidas por límite | Corridas espaciadas, LLM simulado en CI y presupuesto acordado |

## 8. Seguimiento del ensayo

Estado actualizado de A1–A10 y evidencias en la
[revisión de la auditoría](../auditoria/auditoria-integral.md#10-revisión-de-a1a10-en-el-ensayo).
Las propuestas opcionales conservan su priorización histórica. #59–#63
entraron en `main` hasta `e819cc5`. La revisión de #55–#58 y #64 se concentra
en el [PR de integración definitiva](../cierre/integracion-final.md).
