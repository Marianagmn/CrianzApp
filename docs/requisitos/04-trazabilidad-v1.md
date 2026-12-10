# 04. Trazabilidad de requisitos frente a `main` (auditoría para la v1.0.0)

- **Corte:** 2026-12-02, `main` `683aecd` (tras #53 y #54). PR abiertos de Julián: #55 (borrador, contra `main`) y #56–#58 (borradores apilados).
- **Para qué:** decir con evidencia qué requisito de la investigadora ([01](01-requisitos-cliente.md)) está cumplido, cuál está construido pero apagado o a medias, y qué falta, antes de etiquetar la v1.0.0 ([lista de publicación](../cierre/publicacion-v1.md)).
- **Regla:** no se marca nada como cumplido si fuera de las pruebas no funciona. Las cifras son las ya medidas; lo no medido se dice.

**Leyenda:**
- ✅ cumplido en `main` y usable en desarrollo;
- 🟠 construido en `main` pero apagado o inalcanzable fuera de las pruebas hasta un control o pieza pendiente;
- 🟡 depende de un insumo de la investigadora;
- ⏳ falta construirlo (con el PR que lo trae, si existe).

## 1. Contenidos de la web

| ID | Requisito | Estado | Qué hay | Qué falta | Quién |
|---|---|---|---|---|---|
| RC-01 | Servicio y marco TBRI con video | ✅ · 🟡 | Páginas públicas `/` y `/marco-tbri`; hueco accesible para el video | El video (SUP-08) | Investigadora |
| RC-02 | Registro y caracterización mínima | ✅ registro · 🟠 caracterización | Registro, verificación y caracterización multipaso desde YAML | Inscripción del participante: sin ella `/me/onboarding` da 404 fuera de las pruebas ([propuesta](../seguridad/inscripcion-participantes.md), #55); preguntas finales (SUP-05) | Julián · investigadora |
| RC-03 | Consentimiento digital y políticas | ✅ · 🟡 | Consentimiento por finalidad y versión, revocable | Texto aprobado (SUP-17); hoy lleva la etiqueta BORRADOR | Investigadora |
| RC-04 | Transparencia: la IA complementa | ✅ | `/transparencia-ia` y aviso fijo en el chat | — | — |
| RC-05 | Biblioteca de micro-módulos por principio | ✅ · 🟡 | Biblioteca por principio; 3 módulos de ejemplo; lo no publicado da 404 | Flujo editorial RF-17 (#56); módulos reales | Julián · investigadora |
| RC-06 | Formatos y alt-text | ✅ | Cinco formatos; alt-text con visión y revisión humana | Subidas seguras y CSP de video (#56) | Julián |
| RC-07 | Chat integrado | 🟠 | Chat con historial con TTL (ADR-010), `AssistantTurn` sin texto | Controles de S6 (#56) y escalamiento de S9 (#58); hasta entonces 503 y bloqueado en staging/producción | Julián |
| RC-08 | IA acotada que recomienda de la biblioteca | 🟠 | Recomendador que solo propone módulos publicados | Depende de RC-07 | Julián |
| RC-09 | Citas que enrutan al módulo | 🟠 | `[Fuente N]` enlazadas a `/biblioteca/modulo/<slug>` | Depende de RC-07; Ragas sin re-medir (clave y corpus) | Mariana · investigadora |
| RC-10 | Micro-consultas periódicas | 🟠 | Interfaz de check-in de 1 clic, oculta | API `POST /api/v1/checkins` y programación (#57) | Julián |
| RC-11 | Escala de 1 clic de ánimo/estrés | 🟠 | Igual que RC-10 (escala 1–5, SUP-03) | Igual que RC-10 | Julián |
| RC-12 | Registro de práctica en el hogar | 🟠 | Igual que RC-10 | Igual que RC-10 | Julián |
| RC-13 | WhatsApp con enlaces que devuelven al módulo | 🟠 · ⏳ | Aterrizaje `/b/<token>` con medición de clic, sin token en el Referer | Enlaces HMAC, opt-in por canal; **el envío por WhatsApp no está construido** (SUP-09) | Julián · investigadora |
| RC-14 | Panel del equipo facilitador | 🟠 | Tablero con métricas, supresión k = 5 y gráficas accesibles, con fuente sintética | Autorización por rol/cohorte/asignación y auditoría (#57); decisión D3 | Julián · ambos |
| RC-15 | Escalamiento humano por riesgo, estrés o inactividad | 🟠 | Detector de riesgo v2 (recall 1,000 en el conjunto de prueba pequeño del equipo) | `SafetySignal` y cola atendida (#58); protocolo firmado (SUP-18) | Julián · investigadora |
| RC-16 | Simulador de role-play | 🟠 · 🟡 | Simulador guionizado, 6 escenarios, rúbrica (ADR-011) | Red-team, memoria y atomicidad; revisión de escenarios (SUP-12) | Julián · investigadora |
| RC-17 | Gimnasio relacional e insignias | 🟠 | Banco de ítems, corrección en el servidor, insignias SVG y plantillas | Rutas/API y motor de retos diarios | Julián |
| RC-18 | Muro con anonimato y moderación | 🟠 · 🟡 | Feed de solo lectura con avatares anónimos | API, pre-moderación, reportes y rate limit; reglas (SUP-11) | Julián · investigadora |

## 2. Variables del tablero

| ID | Variable | Estado | Nota |
|---|---|---|---|
| RC-19.1 | Respuesta a check-ins | 🟠 | Fórmula lista; sin datos hasta la API de check-ins |
| RC-19.2 | Frecuencia e inicios de sesión | 🟠 | Fórmula lista; telemetría de Julián (#57) |
| RC-19.3 | Completitud de micro-intervenciones | ✅ | `POST /modules/<slug>/completion` |
| RC-19.4 | Interacción con boosters | 🟠 | Clic medido en el aterrizaje; falta el envío |
| RC-20.1 | Asistencia sincrónica | ⏳ | Registro del facilitador (SUP-07, S8 de Julián) |
| RC-20.2 | Retención longitudinal | ✅ | Calculada solo con semanas completas |
| RC-21.1–21.4, 21.6 | SUS, chatbot, UES-SF, WAI-SR, NPS | 🟠 · 🟡 | Motor de instrumentos y cuestionario accesible; falta guardado y programación (#58) y los textos con licencia (SUP-01, SUP-10) |
| RC-21.5 | Sentimiento del micro-feedback | 🟠 | Implementado; **sin cifra válida** hasta tener una muestra real etiquetada |
| RC-22.1 | Volumen por principio | ✅ · 🟡 | Clasificador con macro-F1 0,781 (meta 0,80, no alcanzada); faltan etiquetas de la investigadora |
| RC-22.2 | Tasa de escalamiento | 🟠 | Depende de `SafetySignal` (#58) |
| RC-22.3 | Autonomía de la IA | 🟠 | Estados de turno guardados; depende de RC-07 |
| RC-23 | Adherencia ↔ resultados | ⏳ · 🟡 | Export seudonimizado (#58); instrumentos de resultados sin nombrar (SUP-01) |

## 3. Resumen

- **Cumplidos en `main`:** RC-01, RC-03, RC-04, RC-05, RC-06 (con sus insumos pendientes), RC-19.3 y RC-20.2.
- **Construidos y apagados a la espera de controles de seguridad:** la mayoría (RC-07 a RC-18, RC-19 a RC-22). Es lo esperado por ADR-008: la parte de interfaz e IA va primero y cada pieza se activa cuando su control está fusionado.
- **Sin construir:** envío por WhatsApp (RC-13), asistencia sincrónica (RC-20.1) y export (RC-23).

## 4. Veredicto para la v1.0.0

**Todavía no se puede etiquetar la v1.0.0** según su propia [lista](../cierre/publicacion-v1.md): siguen abiertos los controles de seguridad de Julián (#55–#58 y S11–S16), `PENDIENTES_DE_CONTROLES` tiene cinco entradas, la prueba de usabilidad no se ha aplicado, las demos 1–4 no se han presentado (guiones y plantillas de acta listos) y los textos de la investigadora siguen en borrador.

Lo que sí puede publicarse con honestidad es una **versión preliminar** que congele la base integrada (todo S1–S16 de Mariana y S1–S4 de Julián, solo datos sintéticos, piezas de fase 4 apagadas). Ver §5.

## 5. Mejoras detectadas en esta auditoría

| # | Mejora | Prioridad | Responsable |
|---|---|---|---|
| M1 | Fusionar la inscripción (#55) antes que todo lo demás: desbloquea caracterización, catálogo y check-ins fuera de las pruebas | Alta | Julián (revisa Mariana) |
| M2 | Desapilar #56–#58 contra `main` uno a uno, como se acordó tras #53 | Alta | Julián |
| M3 | Decidir D1–D8 de la inscripción, sobre todo D3 (facilitador por cohorte o por participante) | Alta | Ambos |
| M4 | Marcar `mypy`, `e2e` y `docker` como checks obligatorios en el ruleset de `main` (hoy son 5 de 8) | Media | Mariana (Settings) |
| M5 | Subir el clasificador de principio a macro-F1 ≥ 0,80 con las etiquetas de la investigadora | Media | Mariana |
| M6 | Re-medir Ragas cuando estén la clave y el corpus aprobado | Media | Mariana |
| M7 | Rotar las claves del Avance 3 | Media | Dueñas de las cuentas |
| M8 | Borrar las ramas de #37 y #39–#52 tras la v1.0.0 | Baja | Ambos |

## 6. Ensayo de integración definitivo

Las secciones 1–5 registran el corte de Mariana sobre `main` `683aecd`.
Esta sección evalúa la integración en revisión sobre `e819cc5`, con #55–#58, #64 y Alembic `0022`. La columna
de evidencia describe la ejecución sintética y lo que falta para el piloto.

| RC | Evidencia en el ensayo | Pendiente de aceptación |
|---|---|---|
| 01–04 | Páginas públicas, registro, inscripción, caracterización, consentimiento versionado y transparencia | Video SUP-08, preguntas SUP-05 y consentimientos SUP-17 |
| 05–06 | Biblioteca, revisión independiente, versiones inmutables, carga y descarga de formatos con controles y revisión de alt-text | Módulos y orígenes definitivos, licencias |
| 07–09 | Asistente simulado, historial con TTL, cuotas, recomendación, validación de citas y pruebas de abstención | SUP-18/20, ADR-010, proveedores, rotación y corrida Ragas |
| 10–12 | Ofertas y respuestas idempotentes de estrés, micro-feedback y práctica con períodos del estudio | Validación de ventanas y política de corrección de check-ins |
| 13 | HMAC, expiración, rotación, opt-in revocable, agenda y clic idempotente en adaptador simulado | SUP-09, custodia y entrega real |
| 14 | Asistencia, vista por asignación, corte fijo, supresión complementaria y gráficas que omiten semanas ocultas | Validación de privacidad y alcance para el piloto |
| 15 | Señales de riesgo, estrés e inactividad, cola asignada y auditoría de estados | SUP-18, cobertura de atención y validación del detector |
| 16 | Simulador de guion con aislamiento, TTL y turnos atómicos | SUP-12 y ADR-011 |
| 17 | Retos diarios, corrección del servidor, insignias idempotentes | Evaluación con participantes |
| 18 | Muro seudonimizado, premoderación, reportes y preguntas semanales | SUP-11 y responsables del protocolo |
| 19.1–19.4 | Check-ins, días activos, completitud y clic de booster desde eventos del servidor | Validar definiciones con el protocolo, canal real pendiente |
| 20.1–20.2 | Registro de asistencia y retención longitudinal en semanas completas | Validación de calendario y población |
| 21.1–21.4, 21.6 | Instrumentos versionados, ventanas, cálculo y respuestas registradas | Textos, licencias y aprobación SUP-01/10 |
| 21.5 | Procesamiento sintético del sentimiento | Muestra real etiquetada |
| 22.1–22.3 | Indicadores de turno por principio, escalamiento y autonomía | Etiquetas, meta de clasificador, evaluación de riesgo y Ragas |
| 23 | Permisos de exportación RF-16 revocables y datos codificados | Instrumento de resultados e inferencia con diseño de investigación aprobado |

### Requisitos funcionales

| RF | Ensayo | Condiciones abiertas |
|---|---|---|
| 01–05 | Cuentas, Argon2id, revocación, autorización, consentimientos, caracterización y cohortes | Correo, registro piloto y consentimiento aprobados |
| 06–07, 17 | Biblioteca, prácticas publicadas y flujo editorial controlado | Contenido final y licencias |
| 08–10 | Asistente simulado con citas, mensajes de seguridad y cola auditada | Corpus, validación profesional de guías y tiempos, aprobación del detector y SUP-18 |
| 11–12 | Check-in, telemetría y progreso del servidor | Rectificación de check-ins según política |
| 13 | Registro voluntario separado de señales. Categoría, horario y canal cerrados, confirmación, estados, asignación individual y auditoría. Verificado con datos sintéticos. | Aprobar canal, plazo, cobertura, alternativas y protocolo humano. |
| 14–15 | Tablero acotado y vista individual mínima | Aval del alcance y supresión para el piloto |
| 16, 19 | Exportación seudonimizada y métricas de adherencia en entorno sintético | Esquema y propósitos aprobados, evaluación de calidad de IA y trazabilidad del export fuera de la app |
| 18, 24 | Opt-in, cancelación y entrega simulada | Horas de silencio, frecuencia y proveedor auténtico |
| 20 | Consulta, corrección, retiro y supresión registradas por titular con ticket y plazo interno provisional. Remisión auditada por mantenimiento. | Verificación institucional, resolución efectiva, corrección en fuentes, conservación y propagación a copias o terceros. |
| 21 | Auditoría de inserción y restauración de DB y volumen editorial con firma | Política, responsables y objetivos operativos |
| 22–23 | Muro y simulador guardados, recorridos locales sintéticos | Validaciones y aprobaciones de fase 4 |

### Requisitos no funcionales y objetivos

| Requisito | Verificación y límite |
|---|---|
| SEC-01/02, PRIV-02 | ASVS aplicado por control, alcance por sesión/rol/objeto probado y datos de investigación codificados. Pendientes revisión independiente y evaluación de reidentificación. |
| SEC-03, PRIV-01 | Gitleaks, redacción en logs, corpus y externos desactivados, secretos fuera del historial. Rotación de cuentas externas pendiente. |
| A11Y-01, UX-01 | axe-core en Chromium, teclado y dimensiones de prueba en la suite. Prueba de usabilidad y conformidad completa pendientes. |
| PERF-01, AVAIL-01 | Health checks y latencia de muestra local. Carga, p95 y disponibilidad mensual pendientes de medición válida. |
| REC-01, MAINT-01 | Migraciones en cadena, mínimos privilegios, restauración cifrada y herramientas estáticas. RPO/RTO operativos pendientes de aprobación. |
| OBS-01, RAG-01 | Correlación, redacción del acceso, trazabilidad de fuentes sintéticas. Faltan observabilidad de plataforma y corpus aprobado. |
| OE-4/6/8 | Actividad y adherencia, medidas de uso de IA e instrumentos disponibles para el diseño aprobado. Efecto de la intervención, usabilidad y asociación con resultados siguen por medir. |

Las decisiones técnicas D1–D6 fueron acordadas por el equipo. D7/D8 y los
supuestos institucionales conservan su estado. Consultar el
[estado del plan](../plan/estado.md) y los [ADR](../arquitectura/adr/).
