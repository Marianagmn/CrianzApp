# 08. Arquitectura implementada (corte semana 16)

- **Estado.** La línea base de Mariana (S1–S16) y Julián (S1–S4) se integró en #53. La sección 10 describe la persistencia y los controles de la integración definitiva S4–S16, en revisión. Asistente, tablero, simulador, muro y booster usan adaptadores sintéticos en desarrollo y pruebas, bajo `PENDIENTES_DE_CONTROLES` (§9). El [estado del plan](../plan/estado.md) registra los cortes de integración.
- **Para qué:** explicar qué existe hoy, cómo se conecta y quién es dueño de cada parte. El diseño objetivo de octubre está en [03](03-arquitectura-y-api.md); las decisiones, en los [ADR](#7-decisiones).
- **Cómo se mantiene:** cada PR que agrega un módulo, una tabla, una ruta o una decisión actualiza la sección correspondiente. Las tablas de rutas y de tablas salen del código (`app.url_map` y `migrations/`), no de memoria.

## 1. Contexto

```mermaid
flowchart LR
  cuidador([Cuidador/a])
  facilitador([Facilitador/a])
  investigadora([Investigadora])
  editor([Editor/a de contenido])
  admin([Admin técnico])

  subgraph crianzapp[CrianzApp · monolito modular Flask]
    web[Pantallas Jinja + JS progresivo]
    api[API JSON /api/v1 same-origin]
  end

  pg[(PostgreSQL 16)]
  corpus[(Corpus TBRI + índice<br/>fuera del repositorio · SUP-20)]
  groq{{Groq · LLM y visión}}
  tavily{{Tavily · búsqueda web<br/>lista blanca de dominios}}
  correo{{Correo transaccional<br/>sintético hasta producción}}

  cuidador --> web
  facilitador --> api
  investigadora --> api
  editor -.S5–S7.-> web
  admin -->|CLI de Flask| crianzapp
  crianzapp --> pg
  crianzapp -->|solo con el asistente habilitado| groq
  crianzapp -->|solo después de buscar en la base| tavily
  crianzapp --> corpus
  crianzapp --> correo
```

- Todo pasa por **una sola aplicación web** ([ADR-001](adr/ADR-001-monolito-flask.md)). La interfaz es HTML del servidor con JavaScript mínimo ([ADR-002](adr/ADR-002-frontend-jinja.md)).
- Solo hay dos servicios externos de IA, Groq y Tavily. Se activan únicamente cuando se inyecta el asistente; hoy el chat responde 503 ([ADR-010](adr/ADR-010-historial-servidor-ttl.md)).

## 2. Contenedores y despliegue

```mermaid
flowchart TB
  subgraph compose[compose.yaml]
    db[(db<br/>postgres:16 por digest)]
    mig[migraciones<br/>alembic upgrade head<br/>rol dueño del esquema]
    app[app<br/>gunicorn · 1 proceso × 4 hilos<br/>usuario no root · FS de solo lectura<br/>rol crianzapp_app]
  end
  mig -->|antes de app| db
  app --> db
  init[docker/postgres/initdb/10-roles.sh<br/>roles separados] --> db
```

- **Dos roles de base de datos** ([permisos en BD](../seguridad/permisos-bd.md)):
  - el de migraciones es dueño del esquema;
  - `crianzapp_app` recibe permisos tabla por tabla en cada migración. Por ejemplo, solo `INSERT` en `audit_event` y `assistant_turn`, y solo `SELECT` en el catálogo y el contenido.
- **Configuración validada al arranque** (`config.py`). Falla cerrada si falta `SECRET_KEY` o la URL de la BD. En `pruebas`, el nombre de la base debe contener «prueba» o «test».
- **Salud:** `/health/live` (proceso) y `/health/ready` (BD y versión del esquema).

## 3. Capas y dependencias

```mermaid
flowchart TB
  subgraph P[presentation · Flask]
    pub[publico] --- auth[auth + sesiones] --- authz[authz] --- onb[onboarding] --- bib[biblioteca] --- asis[asistente]
    tab[tablero + graficas] --- sim[simulador] --- f4[fase4 · muro y booster]
    seg[seguridad · CSP, CSRF, proxies] --- traz[trazabilidad · request_id, errores] --- salud[salud]
  end
  subgraph A[application · casos de uso y puertos]
    identity --- privacy --- authorization --- audit
    content[content · biblioteca, alt-text] --- assistant[assistant · agente, chat, puertos]
    dashboard[dashboard · métricas k=5] --- booster[booster · aterrizaje]
  end
  subgraph D[domain · reglas puras]
    didentity[identity] --- dauthz[authorization] --- dcontent[content] --- safety
    simulador --- gimnasio --- muro --- instruments
  end
  subgraph I[infrastructure · adaptadores]
    dbx[db · repositorios PostgreSQL] --- knowledge[knowledge · BM25 + Chroma, registro M3]
    llm[llm · Groq texto y visión] --- webx[web · Tavily] --- cred[credenciales · Argon2id] --- yaml[esquema_onboarding]
    reco[content · recomendador léxico] --- inst[instrumentos · YAML] --- simx[simulador · escenarios YAML]
  end
  comp[[aplicacion.py · create_app<br/>única raíz de composición]]
  P --> A --> D
  I -.implementa puertos de.-> A
  comp --> P
  comp --> I
```

**Regla:** `presentation → application → domain`. `infrastructure` implementa los puertos (protocolos) de `application` y solo se conecta en `aplicacion.py`. Las pruebas lo vigilan de tres formas:
- importar `domain` no carga Flask;
- crear la app no carga Groq, Tavily ni el agente;
- mypy estricto en dominio, aplicación y BD.

### Quién es dueño de qué

| Módulo | Dueña/o | Qué hace |
|---|---|---|
| `presentation/publico`, plantillas, `static/` | Mariana | Páginas públicas, sistema de diseño, accesibilidad WCAG 2.2 AA |
| `presentation/auth`, `seguridad`, `trazabilidad`, `salud` | Julián | Sesiones opacas, CSRF, CSP con nonce, errores uniformes, correlación |
| `application/identity`, `privacy`, `audit`, `authorization`; `domain/identity`, `domain/authorization` | Julián | Cuenta, consentimiento por finalidad y versión, auditoría sin contenido, roles y grants con alcance |
| `presentation/authz` | Julián | `@requiere(permiso, alcance)` con denegación por defecto; responde 404 en vez de 403 para no revelar existencia |
| `presentation/onboarding`, `templates/onboarding`, `recursos/onboarding/*.yaml` | Mariana | Caracterización multipaso guiada por el YAML (SUP-05) |
| `infrastructure/db/programa.py`, migración 0005, `sinteticos/` | Mariana | Catálogo de cohortes y sesiones; generador y sembrado sintético |
| `domain/content`, `application/content`, `presentation/biblioteca`, migración 0006 | Mariana (Julián: flujo editorial, subidas y CSP de video) | Micro-módulos por principio, cinco formatos y completado |
| `application/assistant`, `infrastructure/knowledge`, `llm`, `web`, migración 0007 | Mariana (Julián: rate limit, cuota, redacción y lista blanca) | Agente con tool calling, citas `[Fuente N]`, chat, `AssistantTurn` y gobernanza del corpus |
| `infrastructure/content/recomendador.py`, `infrastructure/knowledge/{vectores,clasificador_principios,sentimiento}.py` | Mariana | Recomendación de módulos publicados, principio TBRI por turno y sentimiento del micro-feedback (S7, S10) |
| `domain/safety/riesgo.py` (v2) y puerto `EmisorSenales` | Mariana (Julián: `SafetySignal` y cola) | Detector de riesgo con prioridad en recall; señal con solo la categoría (S9) |
| `application/dashboard`, `presentation/{tablero,graficas}.py`, `templates/tablero` | Mariana (Julián: autorización, auditoría y export) | Métricas RC-19/20/21/22 con supresión k = 5 y gráficas SVG accesibles (S8–S10) |
| `domain/simulador`, `infrastructure/simulador.py`, `recursos/simulador`, `presentation/simulador.py` | Mariana (Julián: red-team) | Role-play guionizado con rúbrica TBRI, detrás de bandera (S11, ADR-011) |
| `domain/muro`, `application/booster.py`, `presentation/fase4.py`, `templates/{muro,booster}` | Mariana (Julián: moderación, HMAC, rate limit) | Feed del muro con solo lo aprobado y aterrizaje de boosters que mide el clic (S13) |
| `domain/gimnasio`, `recursos/gimnasio`, `templates/gimnasio` | Mariana (Julián: motor de reglas y retos diarios) | Banco de ítems, corrección e insignias (S12) |
| `domain/instruments`, `infrastructure/instrumentos.py`, `recursos/instrumentos/*.yaml`, `templates/instrumentos`, `templates/checkin` | Mariana (Julián: API, programación y consentimiento) | Motor de escalas (SUS, NPS, UES-SF, WAI-SR, chatbot) y check-ins de 1 clic (S7, S10) |

## 4. Flujos principales

### 4.1 Registro, sesión y consentimiento (S3)

```mermaid
sequenceDiagram
  actor C as Cuidador/a
  participant UI as Pantalla Jinja + formularios.js
  participant API as /api/v1/auth y /me
  participant DB as PostgreSQL
  C->>UI: /registro (código de invitación)
  UI->>API: POST /auth/register + X-CSRFToken
  API->>DB: identity_account (Argon2id), token de verificación
  C->>UI: /verificar-correo#token
  UI->>API: POST /auth/verify (token del fragmento, que se borra del historial)
  C->>UI: /ingresar
  UI->>API: POST /auth/login
  API->>DB: identity_session (digest del token opaco) · rotación de CSRF
  C->>UI: /consentimientos (aviso por capas)
  UI->>API: POST /me/consents {purpose, version, accepted}
  API->>DB: consent_record (solo inserción, evidencia de la versión)
```

### 4.2 Caracterización (S4)

```mermaid
sequenceDiagram
  actor C as Cuidador/a
  participant UI as /caracterizacion + onboarding.js
  participant Z as authz @requiere(ONBOARDING_*)
  participant DB as PostgreSQL
  UI->>Z: GET /me/onboarding
  Z->>DB: grant vigente + vínculo + consentimiento de investigación
  alt sin vínculo o sin consentimiento
    Z-->>UI: 404 (no revela cuál)
  else permitido
    Z-->>UI: {onboarding: null | {version, answers}}
  end
  C->>UI: responde un paso a la vez (Atrás conserva lo marcado)
  UI->>Z: PUT /me/onboarding {version, answers}
  Z->>Z: Esquema.validar (versión, campos y códigos del YAML)
  Z->>DB: study_onboarding (≤ 4 KiB) + audit_event
```

### 4.3 Biblioteca (S5)

```mermaid
sequenceDiagram
  actor C as Cuidador/a
  participant B as presentation/biblioteca
  participant S as Biblioteca (application)
  participant R as ContenidoPostgres
  C->>B: GET /biblioteca/modulo/slug
  B->>B: sesión (401) y consentimiento de servicio (403)
  B->>S: modulo(slug)
  S->>R: versión con status = 'publicada'
  alt borrador, en revisión, retirado o inexistente
    B-->>C: 404
  else publicado
    B-->>C: bloques por formato (texto escapado; alt revisado; transcripción)
  end
  C->>B: POST /api/v1/content/modules/slug/completion + CSRF
  B->>R: INSERT … ON CONFLICT DO NOTHING (idempotente)
```

### 4.4 Un turno del chat (S6)

```mermaid
sequenceDiagram
  actor C as Cuidador/a
  participant UI as /asistente + chat.js
  participant P as presentation/asistente
  participant Ch as Chat (application)
  participant H as HistorialTTL (memoria)
  participant Ag as AgenteCrianza
  participant T as Tools (base, APA, web)
  participant DB as PostgreSQL
  UI->>P: POST /assistant/messages {message} + CSRF
  P->>P: sesión, consentimiento de servicio, 1–1000 caracteres
  P->>Ch: conversar(cuenta, digest de sesión, mensaje)
  Ch->>H: obtener(digest) — el navegador no envía historial
  Ch->>Ag: responder(mensaje, historial)
  Ag->>Ag: clasificar riesgo → respuesta de seguridad sin LLM
  Ag->>T: buscar_en_base → resultados numerados (fuente: 1..N)
  Ag->>Ag: valida JSON y que cada [Fuente N] exista; si no, corrige
  Ag-->>Ch: respuesta + fuentes citadas + metadatos
  Ch->>DB: assistant_turn (sin texto)
  Ch->>H: agregar (salvo riesgo)
  P-->>UI: {answer, sources citadas, mode, notice} · no-store
```

### 4.5 Recomendación y clasificación por principio (S7)

```mermaid
sequenceDiagram
  participant Ch as Chat (application)
  participant R as RecomendadorLexico
  participant K as ClasificadorCentroides
  participant DB as PostgreSQL
  Ch->>R: recomendar(pregunta, vistos)
  R->>DB: solo versiones publicadas
  R-->>Ch: ≤ 2 módulos no vistos (nunca inventa slugs)
  Ch->>K: principio(pregunta)
  K-->>Ch: empoderamiento | conexión | corrección | ninguno
  Ch->>DB: assistant_turn.principle (la etiqueta, nunca el texto) → RC-22.1
```

- El check-in de 1 clic (RC-10 a RC-12) ya tiene su interfaz (`templates/checkin`, `checkin.js` con `Idempotency-Key`), pero no aparece hasta que exista `POST /api/v1/checkins` (#57).

### 4.6 Tablero del equipo facilitador (S8)

```mermaid
flowchart LR
  F[FuenteTablero<br/>sintética hoy · PostgreSQL en #57] --> M[application/dashboard/metricas<br/>RC-19, 20, 21, 22]
  M -->|celda con n &lt; 5| S[suprimida: None]
  M --> G[presentation/graficas<br/>SVG con geometría en Python]
  G --> T[templates/tablero<br/>figure + tabla equivalente]
```

- Solo se grafican semanas **completas**; una semana en curso no aparece como 0 %.
- Paleta de datos validada para daltonismo (`design/tokens.json`, prefijo `data-`), un solo eje 0–100 % y una tabla con los mismos valores en cada gráfica.
- Una semana oculta corta la línea; si no queda ningún valor publicable, la gráfica muestra el aviso en vez del SVG (#60).

### 4.7 Riesgo y escalamiento (S9)

```mermaid
sequenceDiagram
  actor C as Cuidador/a
  participant Ch as Chat (application)
  participant Ag as AgenteCrianza
  participant D as domain/safety/riesgo (v2)
  participant E as EmisorSenales (puerto)
  C->>Ch: mensaje
  Ch->>Ag: responder(mensaje, historial)
  Ag->>D: clasificar(mensaje)
  alt categoría de riesgo (autolesion, riesgo_adulto, abuso)
    Ag-->>Ch: modo safety: respuesta fija, sin LLM
    Ch->>E: emitir(cuenta, categoría, "chat"): sin el texto del mensaje
    Note over E: hoy el puerto no tiene implementación real.<br/>SafetySignal y la cola: #58 (Julián)
    Ch-->>C: respuesta de seguridad (el mensaje no entra al historial)
  else sin riesgo
    Ag-->>Ch: flujo normal (4.4)
  end
```

### 4.8 Fase 4: simulador, gimnasio, muro y boosters (S11–S13)

| Pieza | Qué hace hoy | Qué falta para encenderla |
|---|---|---|
| Simulador (`domain/simulador/motor.py`, ADR-011) | Escenario → respuesta del cuidador → reacción **guionizada** del niño → retroalimentación con la rúbrica TBRI. Sin LLM: todo texto sale del YAML | Red-team, límite de memoria y atomicidad (Julián); revisión de escenarios (SUP-12) |
| Gimnasio (`domain/gimnasio`) | Banco de ítems, corrección en el servidor, insignias SVG y progreso | Rutas/API y motor de retos diarios (Julián, S12) |
| Muro (`domain/muro`, `presentation/fase4.py`) | Feed de solo lectura con solo lo aprobado y avatares no enlazables | API, pre-moderación, reportes y rate limit (Julián, S13); reglas (SUP-11) |
| Booster (`application/booster.py`) | `/b/<token>` mide el clic (RC-19.4) y redirige 303 sin el token, para que no salga en el `Referer` | Enlaces HMAC, opt-in por canal y el envío (WhatsApp, SUP-09) |

## 5. Modelo de datos

```mermaid
erDiagram
  identity_account ||--o{ identity_session : abre
  identity_account ||--o{ identity_token : recibe
  identity_account ||--o{ consent_record : decide
  consent_version ||--o{ consent_record : "evidencia de"
  identity_account ||--o| identity_study_link : "se vincula (1:1)"
  study_participant ||--o| identity_study_link : seudónimo
  study_participant ||--o| study_onboarding : responde
  identity_account ||--o{ role_grant : recibe
  identity_account ||--o{ audit_event : "actor (opcional)"
  program_cohort ||--o{ program_session : agenda
  content_item ||--o{ content_version : versiona
  identity_account ||--o{ content_completion : completa
  content_item ||--o{ content_completion : ""
  identity_account ||--o{ assistant_turn : "usa (sin texto)"
```

| Migración | Tablas | Dueña/o |
|---|---|---|
| 0001 | Línea base | Julián |
| 0002 / 0002a | `identity_*`, `consent_version`, `consent_record` y la evidencia de la versión | Julián |
| 0003 / 0004 | `study_participant`, `identity_study_link`, `role_grant`, `study_onboarding`, `audit_event`; permisos de integración | Julián |
| 0005 | `program_cohort`, `program_session` | Mariana |
| 0006 | `content_item`, `content_version`, `content_completion` | Mariana |
| 0007 | `assistant_turn` | Mariana |

- **Identidad separada del estudio.** El correo vive en `identity_account`; el estudio usa el seudónimo `study_participant.id`, y el vínculo 1:1 se resuelve con funciones acotadas.
- Columnas, finalidad, clasificación y permisos de cada tabla: [diccionario](../datos/diccionario.md).
- Pendiente conjunto: la FK `study_participant.cohort_id → program_cohort`. La trae #55 en la migración 0008 ([propuesta](../seguridad/inscripcion-participantes.md)).

## 6. Rutas

| Tipo | Rutas |
|---|---|
| Públicas | `/`, `/marco-tbri`, `/transparencia-ia`, `/registro`, `/ingresar`, `/recuperar-clave`, `/verificar-correo`, `/restablecer-clave` |
| Privadas (401 sin sesión) | `/mi-cuenta`, `/consentimientos`, `/caracterizacion`, `/biblioteca`, `/biblioteca/<principio>`, `/biblioteca/modulo/<slug>`, `/asistente` |
| API de identidad (Julián) | `GET /api/v1/auth/csrf`, `POST /api/v1/auth/{register,verify,login,logout,password,recovery,recovery/confirm}`, `GET /api/v1/me`, `GET/POST /api/v1/me/consents` |
| API del estudio (Julián, con `@requiere`) | `GET/PUT /api/v1/me/onboarding`, `GET /api/v1/participants/{id}`, `GET /api/v1/program/sessions` |
| API de producto (Mariana) | `POST /api/v1/content/modules/{slug}/completion`, `POST /api/v1/assistant/messages`, `DELETE /api/v1/assistant/conversation` |
| Equipo (solo con una fuente inyectada) | `/equipo/tablero` (S8) |
| Fase 4 (solo con bandera) | `/practicar`, `/practicar/<id>` y `POST /api/v1/simulador/{id}/{turnos,pista}` (S11); `/muro` (S13); `/b/<token>` y `/recordatorio` (S13) |
| Operación | `/health/live`, `/health/ready` |

- El contrato está en [openapi-s3-s4.yaml](openapi-s3-s4.yaml).
- Una prueba exige que **toda** ruta `/api/v1` del código esté en el contrato, y viceversa.
- Comandos CLI:
  - `verificar`, `asignar-grant`, `revocar-grant`, `purgar-identidad` (Julián);
  - `sembrar-programa`, `sembrar-contenido`, `proponer-alt-text`, `corpus verificar` y `corpus rebuild` (Mariana).

## 7. Decisiones

| ADR | Decisión | Estado | Por qué escala o se sostiene |
|---|---|---|---|
| [001](adr/ADR-001-monolito-flask.md) | Monolito modular Flask | Aceptada (base) | Un equipo de dos y un despliegue. Los límites entre capas y puertos permiten extraer un módulo (por ejemplo, el asistente) si la carga lo pide |
| [002](adr/ADR-002-frontend-jinja.md) | Jinja y JavaScript progresivo, sin SPA | Aceptada (base) | Accesibilidad y CSP estricta más simples. La API JSON ya existe por si llega otro cliente |
| [003](adr/ADR-003-postgresql-chroma.md) | PostgreSQL operativo y Chroma solo para el índice RAG | Propuesta (falta el hosting) | Datos transaccionales con restricciones; el índice se reconstruye desde el corpus (M3) |
| [004](adr/ADR-004-rag-y-gobernanza.md) | Corpus cerrado, aprobación humana y abstención | Requisito | Implementada en M3: `registro.json` con checksum y estado |
| [005](adr/ADR-005-no-transcripciones-por-defecto.md) | No guardar conversaciones | Aceptada (base) | `assistant_turn` sin texto; una prueba revisa la BD y los logs |
| [006](adr/ADR-006-canales-diferidos.md) / [008](adr/ADR-008-alcance-ampliado-por-cliente.md) | Canales diferidos; alcance ampliado detrás de banderas en la fase 4 | Aceptadas | Fase 4 aislada |
| [007](adr/ADR-007-stack-y-herramientas.md) | Stack y herramientas: Python 3.12, uv, pip-compile con hashes, ruff, mypy, bandit, pip-audit, gitleaks | Aceptada | Dependencias reproducibles y con al menos dos semanas de antigüedad |
| [009](adr/ADR-009-sesion-en-servidor.md) | Sesión opaca en el servidor, no JWT | Aceptada (2026-12-02) | Revocación inmediata (cambio de privilegios, logout); el costo es una consulta por petición |
| [011](adr/ADR-011-limites-role-play.md) | Role-play guionizado, sin texto generado por IA | Propuesta | Determinista y auditable; el texto del personaje es fijo |
| [010](adr/ADR-010-historial-servidor-ttl.md) | Historial del chat en memoria con TTL | Propuesta | Sin texto en disco. Con muchos workers se cambia por Redis sin tocar el agente |

Otras decisiones técnicas, registradas en su documento:
- 404 en lugar de 403 para recursos ajenos del estudio ([matriz de permisos](../seguridad/matriz-permisos.md));
- caracterización guiada por un YAML versionado ([integración](../seguridad/integracion-estudio.md));
- citas numeradas `[Fuente N]` ([evaluación](../ia/evaluacion.md));
- alt-text que el modelo propone y una persona aprueba ([alt-text](../ia/alt-text-vision.md));
- contenido como texto plano escapado ([guía editorial](../contenido/guia-editorial.md)).

## 8. Calidad y pruebas

| Capa | Qué se prueba | Dónde |
|---|---|---|
| Dominio y aplicación | Reglas puras: riesgo, esquema, contenido, citas, alt-text, historial | `tests/asistente`, `tests/contenido`, `tests/chat`, `tests/onboarding` |
| Persistencia | Migraciones reversibles, permisos por rol, matriz de autorización A/B, auditoría, «sin texto en BD ni logs» | `tests/db` (PostgreSQL 16 real y desechable) |
| Presentación | Accesibilidad estática de cada página, cabeceras, CSP, errores | `tests/presentacion`, `tests/identidad`, `tests/app` |
| Navegador | axe-core 4.14.1 en tema claro y oscuro, 375 px, teclado, CLS, recorridos JS con la API interceptada | `tests/e2e` (Chromium con Playwright) |
| CI (8 checks) | ruff, pytest con PostgreSQL, mypy, bandit, pip-audit, gitleaks, e2e y docker. Los 8 corren en cada PR; los obligatorios para fusionar están en el ruleset de `main` | `.github/workflows/` |

Línea base en `main` `123398e`: **880 pytest + 129 e2e = 1009 aprobadas**, 0 fallidas, 16 omitidas (necesitan el corpus real, que no se versiona; SUP-20), cobertura **90 %**.

## 9. Banderas y piezas apagadas

`create_app` recibe cada pieza de la fase 4 como argumento (inyección), no como variable global. Si el entorno es `staging` o `produccion` y se inyecta una pieza listada en `PENDIENTES_DE_CONTROLES` (`aplicacion.py`), la app **no arranca** y explica qué control falta:

| Pieza | Control que falta | Semana |
|---|---|---|
| `asistente` | Rate limit, cuota, redacción, lista blanca, timeouts, circuit breaker; `EmisorSenales` con `SafetySignal` | S6, S9 |
| `tablero` | Autorización por rol, cohorte y asignación; auditoría de la vista individual | S8 |
| `simulador` | Red-team, límite de memoria, atomicidad | S11 |
| `muro` | API, moderación, reportes, rate limit | S13 |
| `booster` | HMAC con expiración, opt-in por canal, token fuera de los logs | S13 |

Cada PR que implemente un control retira su entrada con pruebas. Así una pieza a medias nunca llega a un entorno con personas reales.

## 10. Atributos de calidad

| Atributo | Cómo se logra | Límite conocido |
|---|---|---|
| **Privacidad** | Identidad separada del seudónimo; `assistant_turn` sin texto; supresión k = 5; consentimiento por finalidad y versión | La custodia de la clave del enlace de identidad está sin decidir (D8) |
| **Seguridad** | CSP con nonce, CSRF, sesión opaca, 404 en recursos ajenos, roles de BD separados, piezas apagadas por entorno | Controles de S5–S16 en curso (#55–#58) |
| **Accesibilidad** | WCAG 2.2 AA verificada con axe-core en claro y oscuro, 375 px y teclado; gráficas con tabla | Falta una prueba con lectores de pantalla reales |
| **Escalabilidad** | Monolito sin estado salvo el historial del chat; Gunicorn con `WEB_CONCURRENCY` | `HistorialTTL` vive en la memoria de cada worker: con más de uno, una conversación puede perder el contexto entre peticiones (ADR-010 prevé Redis) |
| **Mantenibilidad** | Capas con dependencias en un solo sentido, verificadas por pruebas; contenido, escenarios e instrumentos en YAML versionado | Algunas funciones `registrar` son largas (cierres con muchas rutas). Ver la [auditoría](../auditoria/auditoria-integral.md) |
| **Reproducibilidad** | Dependencias con hash y antigüedad mínima; métricas de IA con línea base congelada | Ragas sin re-medir (clave y corpus) |

Corte de código S15 `4f83b0f`: 1.165 pruebas locales, 138 en navegador, cobertura combinada 89 % y 16 omisiones del corpus privado. Las cifras del corte, junto con los nueve jobs de CI, se detallan en el [capítulo de seguridad y privacidad](../tesis/capitulo-seguridad-y-privacidad.md#resultados).

## 10. Persistencia y operación en revisión

| Flujo | Entrada | Transacción y salida |
|---|---|---|
| Inscripción y retiro | Operador de estudio y consola sintética | Funciones con privilegio delimitado, historial de pertenencia, grants y sesiones revocables |
| Edición y biblioteca | Jinja y API editorial | Transiciones por roles, versión aprobada inmutable, blobs privados y revalidación de consentimiento |
| Interacción y tablero | Sesión, eventos del servidor, check-ins y asistencia | Historial por cohorte, vista individual asignada y corte agregado fijo con supresión complementaria |
| Señales e instrumentos | Asistente simulado, estrés, tarea de inactividad y formularios | Cola con estado y tiempos, puntuación del servidor y permiso temporal de exportación |
| Práctica y comunidad | Simulador guionizado, gimnasio, muro y enlaces firmados | Turnos y retos persistidos, moderación previa y clics idempotentes en canal simulado |

Las migraciones 0008–0022 forman una sola secuencia. Sus tablas y
clasificación están en el [diccionario de datos](../datos/diccionario.md#ampliación-de-esquema-en-revisión). La API JSON se verifica contra
[OpenAPI](openapi-s3-s4.yaml). Los endpoints de salud y las páginas
HTML siguen bajo la misma composición de Flask.

El contenedor ejecuta Gunicorn sin privilegios, con el puerto de la
plataforma y health checks. El proceso de migraciones usa su propio rol.
El plan de Railway prepara un PostgreSQL privado y un volumen editorial.
La ejecución local verificó estos límites de proceso y una restauración
del esquema y sus grants. La validación de hosts, TLS y proxy en
plataforma sigue pendiente. [Preparación de Railway](../operacion/railway.md),
[recuperación](../operacion/respaldo-y-recuperacion.md).


Los instantes se guardan como `timestamptz`. El día, la semana, los cortes y
la interpretación de una hora sin desfase usan `CRIANZAPP_ZONA_HORARIA`.
Los instantes ambiguos o inexistentes requieren un desfase explícito.
El tablero usa la corrección de #60 para cortar series ocultas.
RF-20 incorpora una página propia de seguimiento y remisión auditada.
[Integración y límites](../cierre/integracion-final.md).


La solicitud voluntaria de apoyo usa una tabla y una cola separadas de las
alertas de protección. El servicio de pruebas verifica consentimiento de
servicio y contacto y deriva la gestión al facilitador con grant individual.
[Permisos RF-13](../seguridad/matriz-permisos.md#solicitudes-voluntarias-de-apoyo-rf-13).
