# Estado del plan (corte: 2026-12-02, actualizado hasta S16)

**Alcance de este corte:**
- **Julián**, semanas 1 a 4 completas; S5 a S16 sin empezar ([inventario](inventario-julian-s5-s16.md));
- **Mariana**, semanas 1 a 16 adelantadas con los supuestos vigentes;
- la **demo 1** lista para presentar.

**Integración (2026-12-02):** #37 y #39–#52 entraron en `main` mediante **#53** (squash `123398e`, aprobado y fusionado por Mariana), con las correcciones de CI y seguridad ([registro de la integración](integracion-s4-s16.md)). Se verificó que la punta de cada PR original es ancestro de la punta de #53, cuyo árbol es idéntico a `main`; después se cerraron **sin fusionar por separado**, con un comentario que enlaza #53. Sus ramas se conservan.

**Línea base de desarrollo (`main` `123398e`):** 880 pytest + 129 e2e = **1009 aprobadas**, 0 fallidas, **16 omitidas** (corpus TBRI, SUP-20), cobertura **90 %**, cabeza de Alembic **`0007`**. Ocho checks en verde en `main` ([CI 46914781175](https://github.com/Marianagmn/CrianzApp/actions/runs/46914781175), [Seguridad 46914781176](https://github.com/Marianagmn/CrianzApp/actions/runs/46914781176)). Siguiente paso de Julián: [inscripción de participantes](../seguridad/inscripcion-participantes.md) (prioridad 0) y luego el [inventario S5–S16](inventario-julian-s5-s16.md).

Cada fila enlaza la evidencia. El plan completo está en [plan-de-trabajo.md](plan-de-trabajo.md) y la arquitectura resultante en [08](../arquitectura/08-arquitectura-implementada.md).

**Leyenda:**
- ✅ en `main`;
- 🔵 en un PR abierto, esperando revisión del otro (hoy no hay ninguno);
- 🟡 depende de una acción de una persona (indicada);
- ⏳ es de una semana posterior.

## Resumen

| Semana | Mariana | Julián | Hito |
|---|---|---|---|
| S1 Fundaciones | ✅ | ✅ | 🟡 Enviar los supuestos a la investigadora (Mariana) |
| S2 Esqueleto | ✅ | ✅ | — |
| S3 Cuentas y consentimiento | ✅ #38 | ✅ #36 | 🟡 **Demo 1**: guion, servidor de demo y acta listos ([demo-1](../demos/demo-1.md)) |
| S4 Roles, onboarding y auditoría | ✅ #39 (vía #53) | ✅ #37 (vía #53) | — |
| S5 Biblioteca | ✅ #40 (vía #53) | ⏳ (flujo editorial, subidas, CSP de video) | 🟡 3 micro-módulos reales (investigadora) |
| S6 Chat integrado | ✅ #41 (vía #53) | ⏳ (controles del asistente; el chat queda en 503) | — |
| S7 Recomendación y check-ins | ✅ #43 (vía #53) | ⏳ (API de check-ins y telemetría) | 🟡 **Demo 2**: guion y acta ([demo-2](../demos/demo-2.md)) |
| S8 Tablero | ✅ #44 (vía #53) | ⏳ (autorización, supresión complementaria, asistencia, export) | — |
| S9 Escalamiento | ✅ #45 (vía #53) | ⏳ (`SafetySignal` y cola) | 🟡 Firma del protocolo (SUP-18) |
| S10 Encuestas y sentimiento | ✅ #46 (vía #53) | ⏳ (guardado, programación, export, pentest 1) | 🟡 **Demo 3**: guion y acta ([demo-3](../demos/demo-3.md)) |
| S11 Simulador | ✅ #47 (vía #53) | ⏳ (red-team, memoria y atomicidad) | 🟡 Revisión de los 6 escenarios (SUP-12, [documento](../contenido/escenarios-simulador.md)) |
| S12 Gimnasio | ✅ #48 (vía #53) | ⏳ (motor de reglas y API) | — |
| S13 Muro y boosters | ✅ #49 (vía #53) | ⏳ (API, moderación, HMAC, opt-in) | 🟡 **Demo 4**: guion y acta, firma de SUP-11 y SUP-12 ([demo-4](../demos/demo-4.md)) |
| S14 Endurecimiento | ✅ #50 (vía #53) | ⏳ (pentest 2, SBOM, restauración) | — |
| S15 Usabilidad | ✅ #51 (vía #53) | ⏳ (staging, monitoreo, runbook) | 🟡 Aplicar la prueba con 5–8 personas |
| S16 Cierre | ✅ #52 (vía #53) | ⏳ (capítulos de seguridad) | 🟡 Tag v1.0.0 solo cuando la [lista](../cierre/publicacion-v1.md) esté completa: hoy no lo está |

## S1 · Fundaciones

| Entregable | Quién | Estado | Evidencia |
|---|---|---|---|
| Tag `avance-3-final`, inventario, golden set y línea base | Mariana | ✅ | #2, [línea base](../ia/linea-base-avance3.md) |
| Sistema de diseño v0 con contraste AA | Mariana | ✅ | #3, [sistema de diseño](../diseno/sistema-de-diseno.md) |
| Wireframes | Mariana | ✅ | #4, [wireframes](../diseno/wireframes/README.md) |
| Tablero y backlog como código (RC-01..12) | Mariana | ✅ código · 🟡 sincronizar | #7 y #16. **Falta correr** `scripts/github/sincronizar_backlog.py --aplicar` con un token que pueda crear issues |
| ADR-007 y ADR-008 aceptadas | Ambos | ✅ | #5 |
| Comunicado de supuestos | Mariana | ✅ documento · 🟡 envío | #6. **Falta enviarlo**; lo envía Mariana desde su correo |
| Protección de `main`, pre-commit, CI de calidad y seguridad, CODEOWNERS | Julián | ✅ | #8 a #10, #14, #25 y #26 |
| Procedimiento de secretos | Julián | ✅ documento · 🟡 rotación | #11. **Rotar las claves** de Groq, Google y Tavily del Avance 3 (las dueñas de las cuentas) |
| Modelo de amenazas v1 | Julián | ✅ | #12, [modelo de amenazas](../seguridad/modelo-amenazas.md) |
| Backlog RC-13..23 | Julián | ✅ | #13 |

## S2 · Esqueleto

| Entregable | Quién | Estado | Evidencia |
|---|---|---|---|
| Plantillas base, componentes y estados | Mariana | ✅ | #17 |
| Páginas públicas: inicio, marco TBRI y transparencia | Mariana | ✅ | #18 |
| Playwright y axe-core (WCAG 2.2 AA) | Mariana | ✅ | #19; job `e2e` en la CI |
| Configuración que falla cerrada y `create_app` | Julián | ✅ | #28 y #29 |
| PostgreSQL 16, Alembic, CSP, CSRF, Docker y E2E en la CI | Julián | ✅ | #30 a #34, integrados en #35 |
| ADR-009 (sesión en el servidor) | Julián | ✅ aceptada | #27; Mariana la aprobó el 2026-12-02 |

## S3 · Cuentas y consentimiento · Demo 1

| Entregable | Quién | Estado | Evidencia |
|---|---|---|---|
| Registro, login, logout, recuperación, Argon2id, rate limit, sesiones y consentimiento | Julián | ✅ | #36, [autenticación](../seguridad/autenticacion.md) |
| Pantallas de identidad y consentimiento por capas, marcadas BORRADOR | Mariana | ✅ | #38 (`bae359e`), [plantillas §3.1](../diseno/plantillas.md) |
| Migración M1 del agente | Mariana | ✅ | #20, [asistente](../ia/asistente.md) |
| Demo 1 y acta | Ambos | 🟡 lista para agendar | [Guion](../demos/demo-1.md), [acta (borrador)](../actas/2026-12-demo-1.md), `scripts/demo/servir_demo.py`. El flujo de registro, verificación, ingreso y consentimiento se probó completo contra el servidor de demo el 2026-12-02 |

## S4 · Roles, onboarding y auditoría

| Entregable | Quién | Estado | Evidencia |
|---|---|---|---|
| Roles, `@requiere` con denegación por defecto, `AuditEvent` de solo inserción, identidad separada del seudónimo | Julián | ✅ | #37 (vía #53; la aprobación original quedó descartada al cambiar la base y la revisión se hizo en #53), [matriz de permisos](../seguridad/matriz-permisos.md), [auditoría](../seguridad/auditoria.md) |
| Caracterización multipaso con YAML versionado | Mariana | ✅ (vía #53) | #39. Fuera de las pruebas da 404: falta la inscripción (participante, vínculo y grant), ver [inventario](inventario-julian-s5-s16.md#transversales-no-asignados-a-una-semana) |
| Generador de datos sintéticos | Mariana | ✅ | #21 |
| `Cohort` y `ProgramSession` (migración 0005) con sembrado | Mariana | ✅ (vía #53) | #39 |
| Diccionario de datos v1 | Ambos | ✅ | [diccionario](../datos/diccionario.md) (filas de 0001 a 0007) |

## S5 · Biblioteca

| Entregable | Quién | Estado | Evidencia |
|---|---|---|---|
| `ContentItem`, `ContentVersion`, cinco formatos y completar | Mariana | ✅ (vía #53) | #40 |
| Alt-text con visión y revisión humana | Mariana | ✅ (vía #53) | #40, [alt-text](../ia/alt-text-vision.md) |
| Guía editorial y 3 módulos de ejemplo | Mariana | ✅ (vía #53) | #40, [guía editorial](../contenido/guia-editorial.md) |
| Flujo editorial (RF-17), subidas seguras, nh3 y CSP de video | Julián | ⏳ S5 | Contrato listo en `problemas_para_publicar()` |
| «Listo cuando»: un módulo por principio publicado con el flujo editorial completo | Ambos | ⏳ | Depende del flujo editorial |

## S6 · Chat integrado

| Entregable | Quién | Estado | Evidencia |
|---|---|---|---|
| Chat en la app, historial en el servidor con TTL (ADR-010) | Mariana | ✅ (vía #53) | #41 |
| Citas `[Fuente N]` | Mariana | ✅ código · 🟡 medición | #41. **La corrida real de Ragas** necesita la clave de Groq y el corpus aprobado ([evaluación](../ia/evaluacion.md)) |
| Gobernanza del corpus y `flask corpus rebuild` (M3) | Mariana | ✅ (vía #53) | #41, [gobernanza](../ia/gobernanza-corpus.md) |
| `AssistantTurn` sin texto | Mariana define; Julián confirma ADR-005 | ✅ código · 🟡 confirmación de ADR-005 | #41 |
| Rate limit, cuota, redacción, lista blanca, timeouts y circuit breaker | Julián | ⏳ S6 | El chat queda apagado (503) hasta tenerlos |
| Suite de prompt injection v1 | Julián ataca, Mariana corrige | ⏳ S6 | — |

## S7 a S16 (parte de Mariana, adelantada con los supuestos vigentes)

| Semana | Entregable de Mariana | Estado | Evidencia | Qué falta de otros |
|---|---|---|---|---|
| S7 | Recomendación de módulos (RC-08, RC-09) | ✅ (vía #53) | [recomendación](../ia/recomendacion.md) | — |
| S7 | Clasificador de principio (RC-22.1): macro-F1 0,781 (meta 0,80) | ✅ (vía #53) | [clasificador](../ia/clasificador-principios.md) | Etiquetas y 30 preguntas de la investigadora; corrida zero-shot con clave de Groq |
| S7 | Interfaz de check-in de 1 clic (oculta hasta que exista la API) | ✅ (vía #53) | [métricas](../datos/metricas-adherencia.md) §4 | API `POST /api/v1/checkins` y telemetría (Julián) |
| S8 | Métricas y gráficas del tablero, supresión k = 5 por celda, con fuente sintética | ✅ (vía #53) | [variables](../dashboard/variables.md) | Autorización, supresión complementaria, auditoría, asistencia y export (Julián). **No apto para datos reales** |
| S9 | Detector de riesgo v2 y señal sin texto; RC-22.2 y 22.3 | ✅ (vía #53) | [detector](../ia/detector-riesgo.md) | `SafetySignal` y cola (Julián); casos de expertos |
| S10 | Motor de instrumentos (SUS, NPS, UES-SF, WAI-SR, chatbot) | ✅ (vía #53) | [instrumentos](../instrumentos/README.md) | Textos con licencia (SUP-01, SUP-10); guardado y programación (Julián) |
| S10 | Sentimiento del micro-feedback | ✅ (vía #53) | [sentimiento](../ia/sentimiento.md) | Muestra real etiquetada: **todavía no hay una cifra válida** |
| S11 | Simulador guionizado con 6 escenarios y rúbrica (ADR-011) | ✅ (vía #53) | [simulador](../ia/simulador.md) | Red-team (Julián); revisión de escenarios (investigadora) |
| S12 | Banco del gimnasio, corrección, insignias SVG y progreso | ✅ (vía #53) | [gamificación](../funcionalidades/gamificacion.md) | Motor de reglas y retos diarios (Julián, lidera S12) |
| S13 | Feed del muro (solo lectura sin API), avatares anónimos y reglas para firma | ✅ (vía #53) | [muro](../funcionalidades/muro.md) | Moderación, API y rate limit (Julián, lidera el muro) |
| S13 | Aterrizaje del booster y RC-19.4 | ✅ (vía #53) | [boosters](../funcionalidades/boosters.md) | Enlaces HMAC, token fuera de los logs y opt-in (Julián, [propuesta](../seguridad/enlaces-firmados.md)) |
| S14 | Evaluación final de IA y proyección de embeddings | ✅ (vía #53) | [evaluación final](../ia/evaluacion-final.md) | Ragas y zero-shot: clave de Groq y corpus |
| S15 | Guion de usabilidad, consentimiento de la prueba y análisis SUS (probado con un CSV inventado) | ✅ (vía #53) | [usabilidad](../validacion/usabilidad.md) | Aplicar la prueba (**no aplicada**); staging (Julián) |
| S16 | CHANGELOG, manuales, capítulo de IA, guion de video, retrospectiva y lista de publicación | ✅ (vía #53) | [cierre](../cierre/publicacion-v1.md) | Fusionar todo y crear el tag; capítulos de seguridad (Julián) |

Supuestos usados para adelantar: SUP-02, 03, 04, 06, 13 y 16 (tipo E, por adoptar), más SUP-05, 10 y 17 en borrador.

## Funcionalidades deshabilitadas o sintéticas

`create_app` rechaza en staging y producción las piezas que aún no tienen sus controles (`PENDIENTES_DE_CONTROLES` en `aplicacion.py`). En desarrollo y pruebas siguen disponibles con datos sintéticos o dobles de prueba.

| Pieza | Cómo se activa | Hoy | Se habilita con |
|---|---|---|---|
| Asistente | `create_app(asistente=…)` | 503 «todavía no está disponible»; sin llamadas a Groq ni Tavily | S6 (controles) y S9 (emisor de señales) |
| Tablero | `create_app(tablero=…)` | Solo fuente sintética rotulada; cualquier cuenta autenticada lo ve en desarrollo | S8 |
| Simulador | `create_app(simulador=True)` | Demo 4 | S11 |
| Muro | `create_app(muro=…)` | Solo lectura (sin API) | S13 |
| Booster | `create_app(booster=…)` | Sin implementación del verificador; ningún envío | S13 |
| Check-ins, instrumentos, gimnasio | Rutas inexistentes | Plantillas sin ruta: no alcanzables | S7, S10, S12 |

## Pendientes que bloquean, por responsable

| Responsable | Pendiente | Bloquea |
|---|---|---|
| Ambos | Decisiones D1–D8 de la [inscripción de participantes](../seguridad/inscripcion-participantes.md) (momento, consentimiento, asignación del facilitador por participante o por cohorte, cambio de cohorte, FK, quién inscribe) | Caracterización y catálogo fuera de las pruebas; S7–S10 |
| Ambos | Aceptar o comentar ADR-010 y ADR-011 (Propuesta); ADR-009 queda aceptada al fusionar (la aprobó Mariana en `2493440`) | Decisiones de S6 y S11 |
| Mariana | Enviar el comunicado de supuestos; sincronizar el backlog; agendar la demo 1 | Aceptar ADR-009; hitos con la investigadora |
| Dueñas de las cuentas | Rotar las claves del Avance 3 | Cierre del control de secretos de S1 |
| Investigadora | SUP-05, 08, 17 y 20; 3 micro-módulos | Pasar de borrador a definitivo |
| Ambos | Dónde vive el corpus (SUP-20); FK `study_participant → program_cohort`; inscripción de participantes | Corrida real de Ragas; integridad referencial; caracterización fuera de las pruebas |
| Propietaria del repositorio | Marcar `mypy`, `e2e` y `docker` como checks obligatorios cuando estén en verde en `main` | Hoy solo son obligatorios ruff, pytest, bandit, pip-audit y gitleaks |

## Orden de integración

**Hecho (2026-12-02):** #53 (`integration/s4-s16-base`, con #37 y #39–#52) se fusionó en `main` como `123398e` ([registro](integracion-s4-s16.md)). Se verificó `main` y se cerraron #37 y #39–#52 con un comentario que enlaza #53. Las ramas de esos PR no se han borrado: su limpieza se coordina aparte. Desde aquí, cada entrega va en su propio PR contra `main`.

*Histórico (reemplazado):* la propuesta anterior era fusionar #37 → #38 → #39 → … → #52 uno a uno con squash, cambiando la base del siguiente cada vez. Se descartó porque cada squash reescribe la base de la rama siguiente y repetía los conflictos de S2.
