# Integración S4–S16: consolidación y estabilización de la base

- **Fecha:** 2026-12-02. **Rama:** `integration/s4-s16-base` → `main`, **#53**. **Revisión:** aprobado y fusionado por Mariana (`Marianagmn`) como `123398e`; el árbol de `main` es idéntico a la punta `909bd0b`. Ocho checks en verde en `main`. #37 y #39–#52 se cerraron después con un comentario que enlaza #53, sin fusionarlos por separado; sus ramas se conservan.
- **Qué es:** una sola integración del trabajo acumulado de #37 y #39–#52, con las correcciones necesarias para que la base sea segura y reproducible. **No es la v1.0.0** ni declara terminado el proyecto: lo pendiente está en [inventario de Julián](inventario-julian-s5-s16.md) y en el [estado del plan](estado.md).

## 1. Punto de partida verificado

| Elemento | Estado real |
|---|---|
| `main` | `bae359e` (#36 y #38 por squash), protegido, CI en verde |
| Pila de Mariana | Lineal: `sec/s4-autorizacion-auditoria` (#37, `8a53b04`) ⊂ `feat/s4-onboarding-programa` (#39) ⊂ … ⊂ `feat/s16-cierre` (#52, `402a99d`). Cada rama contiene íntegra a la anterior |
| #37 | Abierto, borrador. La aprobación de Mariana (2026-12-02 05:07 UTC) figura **descartada** por GitHub: «The merge-base changed after approval». Su contenido completo (`05db7cc` … `8a53b04`) está en #39 mediante el merge `a3d0af1`, con los commits originales |
| #38 | Fusionado como `bae359e`; su árbol es **idéntico** al de `6f5ef52`, ancestro de la pila |
| CI de la pila | #43, #50, #52: `e2e` en rojo (fuente); #51, #52: `pytest` en rojo (CSV). El resto, 8/8 |

## 2. Estrategia: un solo merge normal

`main` → `integration/s4-s16-base` → `git merge --no-ff origin/feat/s16-cierre`. Se descartaron las alternativas:

- **Catorce PR en cascada con squash:** repetiría los conflictos de S2 en cada paso, porque cada squash reescribe la base de la rama siguiente.
- **Dos bloques (S4–S6 y S7–S16):** solo se justificaba si una sola fusión era inmanejable. No lo fue: **6 conflictos**, todos en archivos que #38 introdujo y la pila amplió después.
- **Cherry-pick:** duplicaría commits que las ramas posteriores ya contienen.

El merge conserva los 62 commits originales de Mariana y los 8 de Julián (implementados con Codex) con su autoría. Si la fusión final a `main` es por squash, este documento y la descripción del PR conservan la trazabilidad.

### Conflictos

`bae359e` (squash de #38) ≡ `6f5ef52`; la pila parte de `5fa62e6` y contiene `6f5ef52`. Git marcó conflicto donde commits posteriores de Mariana tocaron líneas que #38 añadió. Se revisó la historia de cada archivo desde `6f5ef52` y se tomó la versión de la pila, que solo añade o refina:

| Archivo | Cambio posterior que se conserva |
|---|---|
| `docs/diseno/plantillas.md` | Secciones de onboarding, biblioteca y chat; la CI sí corre e2e |
| `src/crianzapp/presentation/__init__.py` | Navegación de caracterización, biblioteca, chat y tablero |
| `src/crianzapp/static/css/base.css` | Estilos de S4–S13 (482 líneas añadidas, ninguna borrada) |
| `src/crianzapp/templates/identidad/inicio.html` | Enlaces a caracterización, biblioteca y check-in |
| `tests/db/test_pantallas_identidad.py` | Usa la fixture compartida `identidad_app` |
| `tests/e2e/test_accesibilidad.py` | Rutas nuevas y axe falla ante un 5xx |

Resultado comprobado: el árbol del merge es idéntico a `402a99d` y `bae359e` es ancestro. Conflictos semánticos revisados aparte (§4).

## 3. Correcciones de esta integración

| Commit | Hallazgo confirmado | Causa | Solución | Prueba |
|---|---|---|---|---|
| `44af3d4`, `8336f91` | `test_la_fuente_no_provoca_saltos_de_diseno[/transparencia-ia]`: CLS 0,41 > 0,1, intermitente (#43, #50, #52) | Con `font-display: swap`, si el peso 400 llegaba después del primer pintado (caché fría, runner cargado), las métricas nuevas recomponían la navegación y desplazaban `<main>`: CLS 0,370–0,374 en las tres páginas. El 700 no producía saltos | `font-display: optional` y precarga de los dos pesos | Caso nuevo con los `.woff2` retrasados 600 ms en contexto nuevo: falla con el CSS anterior (0,37), pasa con el nuevo (0,000). 15 corridas seguidas y 5 con todos los núcleos saturados, sin fallos. Umbral 0,1 intacto |
| `a006d57` | `FileNotFoundError: evaluation/usabilidad/ejemplo.csv` (#51, #52) | `*.csv` está ignorado salvo `tests/**/fixtures/*.csv`; el ejemplo nunca se versionó y no está en ningún commit | Fixture **inventada** `tests/instrumentos/fixtures/usabilidad_ejemplo.csv`, reconstruida desde las aserciones, con README y cálculo a mano | Pasa desde un clon nuevo. Se añadieron el IC exacto (14,6; 142,0) y el éxito sin ayuda de T3 |
| `384bd61`, `75b41b9` | Asistente, tablero, simulador, muro y booster se activan inyectando argumentos en `create_app`; nada lo impedía en un entorno real | Banderas por argumento sin comprobar el entorno | `create_app` falla cerrado en staging y producción si recibe alguna; `PENDIENTES_DE_CONTROLES` nombra la semana y los controles que faltan | `tests/app/test_funciones_aisladas.py` (16 casos) |
| `384bd61` | `servir_demo.py` migra y siembra datos sintéticos en la base que se le pase; solo lo frenaba el nombre «prueba»/«test» | Sin comprobación del host | Exige base en 127.0.0.1, localhost o ::1 y se niega con `CRIANZAPP_ENTORNO=staging/produccion` | `tests/demo/test_servir_demo.py` (12 casos) |
| `92fcffa` | Con el muro activo (demo 4), publicar, reaccionar y reportar llamaban a `/api/v1/muro/…`, que no existe: «No se pudo enviar» siempre | La interfaz se mostraba sin su backend (S13) | Sin `muro_api.*` registrado, la pantalla es de solo lectura y lo dice | `tests/db/test_muro_solo_lectura.py`, plantilla accesible |
| `bd99e27` | Faltaban los puntos de partida reales y un control de privilegios inesperados | — | Subida desde 0002a (main) y desde 0004 (#37); matriz exacta de privilegios de `crianzapp_app` | `tests/db/test_migraciones.py` (13 casos) |

## 4. Revisión de seguridad y compatibilidad

### Controles que se conservan (verificados en esta rama)

Argon2id; sesiones opacas revocables (ADR-009); cookies `HttpOnly`, `SameSite=Lax` y `__Host-`/`Secure` en HTTPS; CSRF en toda escritura (el registro sin token da 400); CSP con nonce, `X-Frame-Options: DENY`, `nosniff`, `Permissions-Policy`; hosts permitidos (Host ajeno → 400); proxies confiables por red; límites de identidad en PostgreSQL y respuestas neutras (recuperación de cuenta inexistente → 202); RBAC/ABAC con denegación por defecto; consentimiento por finalidad y versión (versión vieja → 409); auditoría de solo `INSERT`; permisos mínimos de PostgreSQL (§5); bases de prueba desechables; bloqueo acotado de Alembic; `X-Request-ID`; gitleaks sin hallazgos en 124 commits.

### Hallazgos y estado

| Área | Hallazgo | Estado en esta base | Semana |
|---|---|---|---|
| Tablero | `presentation/tablero.py` solo exige sesión: cualquier cuenta lo ve; `cohorte` por query sin asignación | Solo arranca en desarrollo y pruebas, con fuente sintética rotulada. **No es seguro para datos reales** | S8 |
| Tablero | Sin supresión complementaria: 13 participantes, bandas 7 / 5 / oculta → la oculta se deduce (= 1) | Verificado con datos sintéticos | S8 |
| Asistente | El agente real se habilita con `create_app(asistente=…)`; faltan rate limit, cuota, redacción, lista blanca, timeouts, circuit breaker, prompt injection, logs y consentimiento en el turno | Bloqueado en staging y producción; dobles de prueba disponibles en pruebas. Ninguna llamada a Groq ni Tavily en esta integración | S6 |
| Asistente / riesgo | `create_app` no pasa `senales` a `Chat`: una señal de riesgo del chat no llegaría a nadie | La guarda del asistente lo nombra | S9 |
| Booster | `/b/<token>` queda completo en el log de acceso de Gunicorn (`%(U)s`), aunque luego redirija sin token | Verificado con el formateador real. Ruta solo con `booster=` inyectado, bloqueado en staging y producción. Recomendaciones en [enlaces firmados](../seguridad/enlaces-firmados.md) | S13 |
| Simulador | Estado en memoria sin tope y no atómico por clave (dos turnos simultáneos pueden saltarse el límite de 6) | Bloqueado en staging y producción | S11 |
| Biblioteca | Consentimiento comprobado fuera de la transacción del `INSERT` | Riesgo bajo, documentado | S5 |
| Muro | Sin API ni moderación | Solo lectura | S13 |
| Inscripción | Ninguna ruta crea participante, vínculo y grant; `/me/onboarding` y `/program/sessions` dan 404 fuera de las pruebas | Coherente con [integración del estudio](../seguridad/integracion-estudio.md): datos de estudio deshabilitados | Transversal |

### Compatibilidad entre módulos

- **OpenAPI:** `openapi-s3-s4.yaml` cubre identidad, consentimiento, caracterización, programa, contenido y asistente. **No** incluye la API del simulador (`/api/v1/simulador/<id>/turnos` y `/pista`), detrás de bandera (S11).
- **Pantallas sin backend:** check-ins, instrumentos y gimnasio tienen plantilla y JS pero **ninguna ruta**: no son alcanzables. El check-in solo aparece si existe `checkins_api.crear`.
- **Rutas de muestrario** (`/_muestrario`, `/_caracterizacion`, `/_muro`) existen solo en `tests/e2e/conftest.py`.
- **Comportamiento por entorno:** en el contenedor (`create_app()` sin argumentos) `/equipo/tablero`, `/practicar`, `/muro` y `/b/<token>` dan 404; `/biblioteca`, `/asistente` y `/caracterizacion` dan 401 sin sesión; el chat responde 503 sin agente.

## 5. Migraciones

- **Cadena:** `0001 → 0002 → {0002a, 0003} → 0004 (merge) → 0005 → 0006 → 0007`. **Una sola cabeza: `0007`.**
- **Rutas probadas en bases desechables:** vacía → 0007; 0001 (S2) → 0007; 0002a (`main` actual) → 0007 conservando el catálogo de consentimientos; 0003 → 0007; 0004 (#37) → 0007. Ningún downgrade sobre bases existentes.
- **Contenedor desde cero** (proyecto Compose aislado, volumen propio retirado al final): migraciones con el rol dueño, app con `crianzapp_app`, cabeza 0007; el rol de la app no crea tablas, no cambia `alembic_version`, no lee `identity_study_link`, no modifica `audit_event` ni `consent_record`, y no hereda permisos sobre tablas nuevas.
- **Privilegios exactos** de `crianzapp_app` fijados en `tests/db/test_migraciones.py::PRIVILEGIOS_APP`: `INSERT` solo en `audit_event` y `assistant_turn`; nada en `identity_study_link`; `SELECT` solo en catálogos y contenido; `UPDATE` únicamente por columna; `EXECUTE` solo en `study_own_participant` y `study_facilitator_consent`.
- **Decisión pendiente (conjunta):** FK `study_participant.cohort_id → program_cohort`. Propuesta en el [inventario](inventario-julian-s5-s16.md#transversales-no-asignados-a-una-semana).

## 6. Pruebas

Local, con PostgreSQL 16.16 (misma imagen que la CI) y Chromium reales, `CRIANZAPP_EXIGIR_POSTGRES=1` y `CRIANZAPP_EXIGIR_E2E=1`:

| Conjunto | Aprobadas | Fallidas | Omitidas | Cobertura |
|---|---|---|---|---|
| pytest sin e2e | 880 | 0 | 16 (corpus TBRI, SUP-20) | 90 % |
| e2e (Playwright + axe-core) | 129 | 0 | 0 | — |
| **Total** | **1009** | **0** | **16** | |

La suite e2e completa se repitió tres veces sin fallos. Referencia anterior de #52: 846 + 125 aprobadas, 2 fallidas, 16 omitidas. Las 36 pruebas nuevas (973 ejecutadas en #52 → 1009) son: 3 casos de fuente retrasada, 16 de la guarda de entornos, 12 del servidor de demo, 2 del muro de solo lectura y 3 de migraciones (dos rutas de subida y la matriz de privilegios). La prueba estática de la fuente se reformuló para la decisión nueva (`optional`) y falla con el CSS anterior.

Controles estáticos: ruff y formato, mypy (46 archivos), bandit, pip-audit de runtime y desarrollo, gitleaks (124 commits y árbol), pre-commit, actionlint 1.7.12 (sin shellcheck instalado) y zizmor 1.33.1: sin hallazgos.

## 7. Clasificación de lo integrado

| Clase | Funcionalidades |
|---|---|
| **Implementada** (backend, persistencia y pruebas con PostgreSQL) | Registro por invitación, verificación, login/logout, recuperación, cambio de contraseña, sesiones, consentimientos, autorización y auditoría (S3–S4); biblioteca y completar (S5, sin flujo editorial); catálogo de cohortes y sesiones (lectura) |
| **Implementada sin acceso fuera de pruebas** | Caracterización y `/program/sessions`: falta la inscripción |
| **Sintética** | Tablero (fuente sintética), muro (publicaciones sintéticas), contenido de ejemplo, datos del generador; demos 1–4 |
| **Parcialmente integrada** | Chat (UI, API, historial y `AssistantTurn`; sin agente → 503); detector de riesgo (sin emisor); recomendación y clasificador (solo con el chat) |
| **Puerto o contrato pendiente** | `EmisorSenales`, `VerificadorEnlaces`, `RegistroClics`, `FuenteTablero` real; contratos HTTP de check-ins, instrumentos y gimnasio |
| **Detrás de bandera y bloqueada en staging/producción** | Asistente, tablero, simulador, muro, booster |
| **Requisito institucional pendiente** | SUP-05 y SUP-17 (textos), SUP-01/SUP-10 (licencias), SUP-11/12 (firmas), SUP-18 (protocolo), SUP-20 (corpus), aval de ética |
| **No implementada** | Flujo editorial y subidas, controles del asistente, API de check-ins, telemetría, autorización del tablero, `SafetySignal`, persistencia de instrumentos, export, motor del gimnasio, API del muro, HMAC, staging, pentests, SBOM y backup |

### Resultados de IA (sin cambios, todos sintéticos)

Clasificador de principio: macro-F1 0,781 en validación cruzada sobre 60 preguntas sintéticas. Detector de riesgo: recall 1,0 en 30 casos sintéticos de prueba. Ragas y zero-shot: pendientes (clave de Groq y corpus). Sentimiento: sin estimación válida. Usabilidad: no aplicada. **Ninguna cifra es clínica ni institucional.**
