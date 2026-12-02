# Estado del plan (corte: 2026-12-02, actualizado hasta S16)

**Alcance de este corte:**
- **Julián**, semanas 1 a 4 completas;
- **Mariana**, semanas 1 a 6 completas;
- la **demo 1** lista para presentar.

Cada fila enlaza la evidencia. El plan completo está en [plan-de-trabajo.md](plan-de-trabajo.md) y la arquitectura resultante en [08](../arquitectura/08-arquitectura-implementada.md).

**Leyenda:**
- ✅ en `main`;
- 🔵 en un PR abierto, esperando revisión del otro (#37 → #41, en ese orden);
- 🟡 depende de una acción de una persona (indicada);
- ⏳ es de una semana posterior.

## Resumen

| Semana | Mariana | Julián | Hito |
|---|---|---|---|
| S1 Fundaciones | ✅ | ✅ | 🟡 Enviar los supuestos a la investigadora (Mariana) |
| S2 Esqueleto | ✅ | ✅ | — |
| S3 Cuentas y consentimiento | 🔵 #38 | ✅ #36 | 🟡 **Demo 1**: guion, servidor de demo y acta listos ([demo-1](../demos/demo-1.md)) |
| S4 Roles, onboarding y auditoría | 🔵 #39 | 🔵 #37 (aprobado; se integra en #39) | — |
| S5 Biblioteca | 🔵 #40 | ⏳ | 🟡 3 micro-módulos reales (investigadora) |
| S6 Chat integrado | 🔵 #41 | ⏳ | — |
| S7 Recomendación y check-ins | 🔵 #43 | ⏳ | 🟡 **Demo 2**: guion y acta ([demo-2](../demos/demo-2.md)) |
| S8 Tablero | 🔵 #44 | ⏳ | — |
| S9 Escalamiento | 🔵 #45 | ⏳ | 🟡 Firma del protocolo (SUP-18) |
| S10 Encuestas y sentimiento | 🔵 #46 | ⏳ | 🟡 **Demo 3**: guion y acta ([demo-3](../demos/demo-3.md)) |
| S11 Simulador | 🔵 #47 | ⏳ | 🟡 Revisión de los 6 escenarios (SUP-12, [documento](../contenido/escenarios-simulador.md)) |
| S12 Gimnasio | 🔵 #48 | ⏳ | — |
| S13 Muro y boosters | 🔵 #49 | ⏳ | 🟡 **Demo 4**: guion y acta, firma de SUP-11 y SUP-12 ([demo-4](../demos/demo-4.md)) |
| S14 Endurecimiento | 🔵 #50 | ⏳ (pentest 2, SBOM, restauración) | — |
| S15 Usabilidad | 🔵 #51 | ⏳ (staging, monitoreo, runbook) | 🟡 Aplicar la prueba con 5–8 personas |
| S16 Cierre | 🔵 #52 | ⏳ (capítulos de seguridad) | 🟡 Tag v1.0.0 tras fusionar ([lista](../cierre/publicacion-v1.md)) |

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
| Pantallas de identidad y consentimiento por capas, marcadas BORRADOR | Mariana | 🔵 | #38, [plantillas §3.1](../diseno/plantillas.md) |
| Migración M1 del agente | Mariana | ✅ | #20, [asistente](../ia/asistente.md) |
| Demo 1 y acta | Ambos | 🟡 lista para agendar | [Guion](../demos/demo-1.md), [acta (borrador)](../actas/2026-12-demo-1.md), `scripts/demo/servir_demo.py`. El flujo de registro, verificación, ingreso y consentimiento se probó completo contra el servidor de demo el 2026-12-02 |

## S4 · Roles, onboarding y auditoría

| Entregable | Quién | Estado | Evidencia |
|---|---|---|---|
| Roles, `@requiere` con denegación por defecto, `AuditEvent` de solo inserción, identidad separada del seudónimo | Julián | 🔵 aprobado | #37, [matriz de permisos](../seguridad/matriz-permisos.md), [auditoría](../seguridad/auditoria.md) |
| Caracterización multipaso con YAML versionado | Mariana | 🔵 | #39 |
| Generador de datos sintéticos | Mariana | ✅ | #21 |
| `Cohort` y `ProgramSession` (migración 0005) con sembrado | Mariana | 🔵 | #39 |
| Diccionario de datos v1 | Ambos | ✅ y 🔵 | [diccionario](../datos/diccionario.md) (filas de 0005 a 0007 en los PR) |

## S5 · Biblioteca

| Entregable | Quién | Estado | Evidencia |
|---|---|---|---|
| `ContentItem`, `ContentVersion`, cinco formatos y completar | Mariana | 🔵 | #40 |
| Alt-text con visión y revisión humana | Mariana | 🔵 | #40, [alt-text](../ia/alt-text-vision.md) |
| Guía editorial y 3 módulos de ejemplo | Mariana | 🔵 | #40, [guía editorial](../contenido/guia-editorial.md) |
| Flujo editorial (RF-17), subidas seguras, nh3 y CSP de video | Julián | ⏳ S5 | Contrato listo en `problemas_para_publicar()` |
| «Listo cuando»: un módulo por principio publicado con el flujo editorial completo | Ambos | ⏳ | Depende del flujo editorial |

## S6 · Chat integrado

| Entregable | Quién | Estado | Evidencia |
|---|---|---|---|
| Chat en la app, historial en el servidor con TTL (ADR-010) | Mariana | 🔵 | #41 |
| Citas `[Fuente N]` | Mariana | 🔵 código · 🟡 medición | #41. **La corrida real de Ragas** necesita la clave de Groq y el corpus aprobado ([evaluación](../ia/evaluacion.md)) |
| Gobernanza del corpus y `flask corpus rebuild` (M3) | Mariana | 🔵 | #41, [gobernanza](../ia/gobernanza-corpus.md) |
| `AssistantTurn` sin texto | Mariana define; Julián confirma ADR-005 | 🔵 | #41 |
| Rate limit, cuota, redacción, lista blanca, timeouts y circuit breaker | Julián | ⏳ S6 | El chat queda apagado (503) hasta tenerlos |
| Suite de prompt injection v1 | Julián ataca, Mariana corrige | ⏳ S6 | — |

## S7 a S16 (parte de Mariana, adelantada con los supuestos vigentes)

| Semana | Entregable de Mariana | Estado | Evidencia | Qué falta de otros |
|---|---|---|---|---|
| S7 | Recomendación de módulos (RC-08, RC-09) | 🔵 | [recomendación](../ia/recomendacion.md) | — |
| S7 | Clasificador de principio (RC-22.1): macro-F1 0,781 (meta 0,80) | 🔵 | [clasificador](../ia/clasificador-principios.md) | Etiquetas y 30 preguntas de la investigadora; corrida zero-shot con clave de Groq |
| S7 | Interfaz de check-in de 1 clic | 🔵 | [métricas](../datos/metricas-adherencia.md) §4 | API `POST /api/v1/checkins` y telemetría (Julián) |
| S8 | Métricas y gráficas del tablero, supresión k = 5 | 🔵 | [variables](../dashboard/variables.md) | Autorización, auditoría, asistencia y export (Julián) |
| S9 | Detector de riesgo v2 y señal sin texto; RC-22.2 y 22.3 | 🔵 | [detector](../ia/detector-riesgo.md) | `SafetySignal` y cola (Julián); casos de expertos |
| S10 | Motor de instrumentos (SUS, NPS, UES-SF, WAI-SR, chatbot) | 🔵 | [instrumentos](../instrumentos/README.md) | Textos con licencia (SUP-01, SUP-10); guardado y programación (Julián) |
| S10 | Sentimiento del micro-feedback | 🔵 | [sentimiento](../ia/sentimiento.md) | Muestra real etiquetada: **todavía no hay una cifra válida** |
| S11 | Simulador guionizado con 6 escenarios y rúbrica (ADR-011) | 🔵 | [simulador](../ia/simulador.md) | Red-team (Julián); revisión de escenarios (investigadora) |
| S12 | Banco del gimnasio, corrección, insignias SVG y progreso | 🔵 | [gamificación](../funcionalidades/gamificacion.md) | Motor de reglas y retos diarios (Julián, lidera S12) |
| S13 | Feed del muro, avatares anónimos y reglas para firma | 🔵 | [muro](../funcionalidades/muro.md) | Moderación, API y rate limit (Julián, lidera el muro) |
| S13 | Aterrizaje del booster y RC-19.4 | 🔵 | [boosters](../funcionalidades/boosters.md) | Enlaces HMAC y opt-in (Julián) |
| S14 | Evaluación final de IA y proyección de embeddings | 🔵 | [evaluación final](../ia/evaluacion-final.md) | Ragas y zero-shot: clave de Groq y corpus |
| S15 | Guion de usabilidad, consentimiento de la prueba y análisis SUS | 🔵 | [usabilidad](../validacion/usabilidad.md) | Aplicar la prueba; staging (Julián) |
| S16 | CHANGELOG, manuales, capítulo de IA, guion de video, retrospectiva y lista de publicación | 🔵 | [cierre](../cierre/publicacion-v1.md) | Fusionar todo y crear el tag; capítulos de seguridad (Julián) |

Supuestos usados para adelantar: SUP-02, 03, 04, 06, 13 y 16 (tipo E, por adoptar), más SUP-05, 10 y 17 en borrador.

## Pendientes que bloquean, por responsable

| Responsable | Pendiente | Bloquea |
|---|---|---|
| Julián | Revisar y aprobar #38 → #39 → #40 → #41 (la base de cada uno es el anterior) | Fusionar S3 a S6 de Mariana |
| Mariana | Enviar el comunicado de supuestos; sincronizar el backlog; agendar la demo 1 | Aceptar ADR-009; hitos con la investigadora |
| Dueñas de las cuentas | Rotar las claves del Avance 3 | Cierre del control de secretos de S1 |
| Investigadora | SUP-05, 08, 17 y 20; 3 micro-módulos | Pasar de borrador a definitivo |
| Ambos | Dónde vive el corpus (SUP-20); FK `study_participant → program_cohort` | Corrida real de Ragas; integridad referencial del estudio |

## Orden de fusión recomendado

1. **#37** (Julián, S4) a `main` con squash. Ya está aprobado.
2. **#38** (S3): si hay conflictos con `main`, Mariana actualiza su rama. Necesita la aprobación de Julián.
3. **#39 → #40 → … → #51 → #52**, en ese orden: cuando entra uno, se cambia la base del siguiente a `main`, se actualiza la rama y se aprueba.
