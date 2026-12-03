# Inscripción de participantes: cuenta, participante, vínculo, grants y cohorte

- **Estado:** **implementada para datos sintéticos** (migración 0008, `infrastructure/db/inscripcion.py`, `flask estudio …` y consola de operador de la demo). Mariana y Julián acordaron técnicamente D1–D6 en la revisión de #55. D7 (retención) y D8 (custodia, ver [custodia de la identidad](custodia-identidad.md)) siguen abiertas.
- **Uso real bloqueado:** los comandos del operador solo funcionan en desarrollo y pruebas, y las operaciones del estudio en la app solo autorizan en modo sintético (`SeguridadEstudio`). Pasar a datos reales exige el protocolo aprobado, SUP-05, SUP-17 y D7–D8.
- **Decide con:** Mariana (catálogo de cohortes, pantallas y tablero). Las decisiones marcadas como **institucionales** dependen de la investigadora (SUP-05, SUP-17) y no se dan por tomadas.

## 0. Qué quedó implementado

| Pieza | Implementación | Pruebas |
|---|---|---|
| Operación atómica | `study_enroll`: bloquea la cuenta, exige activa y verificada, cohorte existente, operador con `study_operator`; crea participante (UUID aleatorio), vínculo, pertenencia y grant `caregiver`; revoca sesiones; audita. Idempotente | `tests/db/test_inscripcion.py` (6 hilos concurrentes, rechazos sin rastro) |
| Retiro | `study_withdraw`: `active = false`, `withdrawn_at`, cierra la pertenencia, revoca grants del participante y sesiones del titular y de sus facilitadores; no borra respuestas | ídem |
| Traslado (D4) | `study_transfer`: misma cohorte de estudio, conserva el seudónimo, historial en `study_membership`, revoca accesos anteriores y crea el nuevo grant de cuidador | ídem |
| Asignaciones (D3) | `study_assign_facilitator` con alcance de cohorte o de participante; `study_revoke_grant` | ídem |
| Integridad (D5) | FK compuesta a `program_cohort`; disparador que exige la cohorte vigente en grants de participante | ídem y `test_migraciones.py` |
| Privilegios (D6) | Rol `crianzapp_operador` solo con EXECUTE; la app no puede ejecutar ni escribir | ídem; ver [permisos en BD](permisos-bd.md#operador-del-estudio-0008) |
| Demo | `scripts/demo/servir_demo.py` con base desechable marcada y consola de operador | `tests/db/test_demo_operador.py` (recorrido completo sin inserciones directas) |

*El resto del documento conserva la propuesta original (2026-12-02) como registro de la decisión.*

## 1. Situación actual (verificada en `main` `123398e`)

| Pieza | Qué existe | Qué falta |
|---|---|---|
| `study_participant` (0003) | `id`, `study_id`, `cohort_id`, `active`; `UNIQUE (id, study_id, cohort_id)` | **Sin FK a `program_cohort`**: la cohorte es un UUID sin integridad referencial |
| `program_cohort` (0005) | `UNIQUE (id, study_id)`, `code` único, `starts_on`, `weeks` | — (ya admite una FK compuesta) |
| `identity_study_link` (0003) | Uno a uno: `account_id` PK y `participant_id` UNIQUE; la app **no** puede leerla; `study_own_participant()` (SECURITY DEFINER) resuelve la titularidad | Quién y cuándo la escribe |
| `role_grant` (0003) | FK compuesta a `study_participant`; CHECK: `caregiver` **y `facilitator`** exigen `participant_id` | Grant de cuidador al inscribir; asignación del facilitador |
| `OperadorGrants` | `asignar` y `revocar` con el rol dueño, revocan sesiones y auditan `GRANT_ASSIGN` | Operación atómica de inscripción |
| Rutas | `/api/v1/me/onboarding` y `/api/v1/program/sessions` funcionan con PostgreSQL **solo en pruebas**, que insertan con el rol administrador (`tests/db/test_autorizacion.py::aprovisionar`) | Fuera de las pruebas responden 404 a toda cuenta. El servidor de demo tampoco inscribe |

## 2. Propuesta técnica

1. **Operación atómica `inscribir(cuenta, estudio, cohorte, motivo, request_id)`** en la infraestructura, con el rol dueño del esquema (como `OperadorGrants`) y en **una sola transacción**:
   1. bloquear la cuenta (`FOR UPDATE`) y exigir `active` y `verified_at`;
   2. comprobar que la cohorte existe en `program_cohort` **para ese estudio** y que la cuenta no tiene vínculo;
   3. crear `study_participant` con un UUID aleatorio (seudónimo: no derivado de la cuenta ni del correo);
   4. crear `identity_study_link`;
   5. crear el grant `caregiver` (`reason_code = 'enrollment'`);
   6. revocar las sesiones de la cuenta (como cualquier cambio de privilegios, ADR-009);
   7. insertar `audit_event` sin datos personales (`ENROLLMENT`, objeto `participant`).
   
   Idempotente: si la cuenta ya está inscrita en esa cohorte, no crea nada y lo informa; si está en otra, falla (cambiar de cohorte es otra operación).
2. **Integridad:** migración `0008` con `FOREIGN KEY (cohort_id, study_id) REFERENCES program_cohort (id, study_id)` en `study_participant`, añadida `NOT VALID` y luego `VALIDATE`. Las filas sintéticas de 0003 en las pruebas deben crear antes su cohorte en el catálogo (ajustar `aprovisionar`).
3. **Pertenencia a cohortes:** la autorización ya resuelve estudio y cohorte desde el participante en el servidor (no desde la petición). Con la FK, toda cohorte de un participante existe y pertenece a su estudio. Añadir pruebas de que un `cohort_id` de otro estudio se rechaza en la base.
4. **Retiro:** `retirar(participante)` pone `active = false`, revoca los grants vigentes de ese participante y las sesiones, y audita. No borra respuestas (retención: decisión pendiente).
5. **Interfaz de operación:** primero un comando `flask inscribir-sintetico` restringido a desarrollo y pruebas (como `sembrar-programa`), y el servidor de demo lo usa para inscribir las cuentas `demo-N@example.com`. La vía para datos reales (pantalla del facilitador o del equipo) se decide después y requiere los avales.
6. **Fuera del alcance de la app web:** `crianzapp_app` sigue sin `INSERT` en `study_participant`, `identity_study_link` y `role_grant` (`PRIVILEGIOS_APP` lo verifica).

## 3. Decisiones que coordinar con Mariana

| # | Decisión | Opciones | Propuesta de Julián | Afecta a |
|---|---|---|---|---|
| D1 | **Momento de la inscripción** | a) al crear la invitación (la invitación lleva la cohorte); b) después del registro, por operación del equipo | b) para no guardar la cohorte junto al correo antes de que exista la cuenta | Invitaciones (S3), demo |
| D2 | **Requisito de consentimiento** | Inscribir sin consentimiento y bloquear el acceso por finalidad (como hoy) o exigir `research` antes de inscribir | Inscribir y seguir bloqueando por finalidad dentro de cada operación (lo que ya hace S4) | Caracterización, instrumentos |
| D3 | **Asignación del facilitador** | a) por participante (CHECK actual); b) por cohorte (cambiar el CHECK de `role_grant`) | Decidir antes de S8: el tablero agrega por cohorte y el mapa de calor es individual. b) con permiso individual solo si hay asignación | S8, S9 |
| D4 | **Cambio de cohorte** | Prohibido, o retiro + inscripción nueva con nuevo seudónimo, o traslado auditado conservando el seudónimo | Traslado auditado conservando el seudónimo (no rompe las series del tablero) | S8 |
| D5 | **FK de cohorte** | Ahora (0008) o cuando exista la inscripción real | Ahora, junto con la operación atómica | Pruebas de S4 y 0005 |
| D6 | **Quién inscribe con datos reales** | Equipo de investigación, facilitador o admin técnico | Investigadora o facilitador con grant explícito; nunca el admin técnico (T-AGG) | Matriz de permisos |
| D7 | **Retención al retirar** (institucional) | Conservar, seudonimizar o borrar respuestas | Pendiente de la investigadora y del protocolo | S10 (export), S14 (backup) |
| D8 | **Custodia del enlace de identidad** (pendiente desde S4) | Clave en la plataforma, en un gestor de secretos o tabla sin cifrar con rol restringido | Decidir antes de staging (S15) | S14, S15 |

## 4. Pruebas mínimas

- Inscribir crea exactamente participante, vínculo, grant `caregiver` y un `audit_event`, en una transacción (un fallo intermedio no deja restos).
- Cuenta no verificada o inactiva, cohorte inexistente, cohorte de otro estudio y cuenta ya inscrita en otra cohorte → rechazo sin escritura.
- Doble inscripción concurrente de la misma cuenta → un solo participante.
- Tras inscribir: las sesiones anteriores quedan revocadas; con consentimiento `research`, `GET /api/v1/me/onboarding` responde 200 y `PUT` guarda; sin él, 404 como hoy.
- Retirar: `active = false`, grants revocados, el cuidador recibe 404 en sus recursos del estudio.
- `crianzapp_app` no puede insertar en `study_participant`, `identity_study_link` ni `role_grant` (matriz de privilegios).
- El comando sintético falla en staging y producción.


## Observaciones de #55

- Una inscripción retirada conserva el vínculo y el historial. Reintentar la inscripción devuelve `ya_inscrita` y conserva la cuenta retirada. Cualquier nueva participación requiere la decisión de retención D7 y el procedimiento institucional.
- El rol del operador llama `study_account_id(uuid, uuid, text, uuid)` con la cuenta operadora, el estudio y la correlación. La función exige un grant activo, filtra cuentas vinculadas a otros estudios y devuelve el identificador solo si la cuenta es elegible dentro del alcance. Las cuentas verificadas todavía sin estudio entran por el flujo de inscripción o asignación. La auditoría registra resultado y correlación sin correo ni identidad de la cuenta consultada. La firma anterior queda reservada al dueño de esquema para el ingreso inicial de operadores.
- El trigger de alcance comprueba inserciones y cambios de `study_id`, `cohort_id` y `participant_id`. Los grants históricos siguen pudiéndose revocar.
- `cuenta_del_equipo` aplica separación conservadora. Un grant de equipo vencido pero sin revocación explícita sigue excluyendo la inscripción como cuidador. Mantenimiento revisa el historial antes de revocarlo.
- La CLI recibe el UUID de la cuenta en `--operador`. La concesión inicial del operador sigue reservada a mantenimiento.
