# Controles de seguridad de la semana 1 (borradores de issue)

- **Carga:** Julián (plan S1: «Julián carga RC-13..23 y los de seguridad») · **Revisa:** Mariana
- **Formato:** el de la plantilla [`control-seguridad`](../../.github/ISSUE_TEMPLATE/control-seguridad.md), más el Given/When/Then que pide [`06-como-empezar.md`](../arquitectura/06-como-empezar.md) §5
- **Estado:** borradores. Todavía no existen como issues: los números se asignan al crearlos y entonces se actualizan los PR que hoy citan el control por su ID (`CTRL-S1-xx`).

## Dónde viven los controles: decisión pendiente con Mariana

Las dos fuentes no dicen lo mismo:

| Fuente | Dice |
|---|---|
| PR #7 («Para Julián») | «Agregar RC-13 a RC-23 **y los controles de seguridad al mismo JSON**» |
| [`docs/plan/tablero.md`](../plan/tablero.md) §1 (en `main`) | «Bugs, decisiones y **controles de seguridad nuevos**: GitHub, con las plantillas, **a mano**» |

**Recomendación: seguir `tablero.md`.** Los controles se crean a mano con la plantilla, y el JSON queda solo para los RC. Por qué:

1. El JSON existe para rastrear los RC hasta un documento de la investigadora. Los controles salen del [modelo de amenazas](modelo-amenazas.md) §11.2, que ya es su fuente versionada y trazable (R-xx → control → semana → verificación).
2. `sincronizar_backlog.py` genera todos los issues con `type:requirement` y el cuerpo de la plantilla de funcionalidad. Meter controles ahí exige cambiar el script de Mariana o duplicarlo.
3. Algunos hallazgos de seguridad no deben quedar en un archivo público versionado mientras estén abiertos (SECURITY.md); un issue manual se puede redactar sin detalles explotables.

**Alternativa si Mariana prefiere el JSON:** un `controles.json` aparte, que el mismo script lea con la plantilla de control. Es un cambio a su script que haría ella o que se acordaría en un PR, nunca un segundo sistema.

Mientras se decide, estos borradores no bloquean nada: los PR de S1 los citan por su ID.

---

## CTRL-S1-01 · Proteger la rama `main`

**Título:** `[sec] Proteger main: PR, aprobación independiente y CI obligatoria`
**Etiquetas:** `type:security`, `priority:P0`, `module:infra`, `owner:julian`, `status:blocked` · **Hito:** S1 · **Rama/PR:** `sec/gobernanza-repositorio`

**Amenaza:** R-24 de `modelo-amenazas.md` (cambios sin revisión en el repo o en la CI) · STRIDE: manipulación · **ASVS:** no aplica (control de proceso)

### Riesgo

Probabilidad: Media · Impacto: Alto. Hoy la API de GitHub devuelve `protected: false` y los 7 PR de S1 se fusionaron sin una aprobación formal.

### Control propuesto

Ruleset en `main` aplicado en dos fases ([`gobierno-repositorio.md`](gobierno-repositorio.md) §3–§4), por Mariana como administradora:

- **Fase 1, ya:** PR obligatorio, 1 aprobación de alguien distinto del autor del último push, descartar aprobaciones obsoletas, conversaciones resueltas, sin force push ni borrado, y solo squash. Sin exigir *code owner review* (bloquearía en un equipo de dos).
- **Fase 2, con #9 y #10 en `main` y sus checks en verde sobre `main`:** los checks `ruff`, `pytest`, `bandit`, `pip-audit` y `gitleaks` pasan a ser obligatorios.

- **Given** la fase 1 aplicada · **When** alguien intenta hacer push directo a `main` o fusionar un PR sin la aprobación del otro integrante · **Then** GitHub lo rechaza.
- **Given** la fase 2 aplicada · **When** un PR tiene un check en rojo · **Then** no se puede fusionar.

### Cómo se verifica

- [x] Fase 1: `GET /repos/Marianagmn/CrianzApp/rules/branches/main` muestra `pull_request`, `non_fast_forward` y `deletion` (2026-12-01)
- [x] Fase 2: además `required_status_checks` con los 5 checks (2026-12-01)
- [x] Evidencia en `docs/seguridad/gobierno-repositorio.md` §1

**Depende de:** permiso de administración de Mariana (fase 1); CTRL-S1-03 y CTRL-S1-04 integrados en `main` (fase 2).

## CTRL-S1-02 · pre-commit con ruff y gitleaks

**Título:** `[sec] pre-commit con ruff y gitleaks`
**Etiquetas:** `type:security`, `priority:P0`, `module:infra`, `owner:julian`, `status:in-progress` · **Hito:** S1 · **Rama/PR:** `sec/pre-commit`

**Amenaza:** R-11 (secretos) · STRIDE: divulgación · **ASVS:** no aplica (control de desarrollo)

### Riesgo

Probabilidad: Media · Impacto: Alto. Un secreto que llega a un commit de un repo público cuenta como expuesto.

### Control propuesto

`.pre-commit-config.yaml` con ruff (lint y formato) y gitleaks sobre lo preparado, fijados al SHA de su tag; Python 3.12 y dependencias con hashes; instrucciones en CONTRIBUTING.

- **Given** un clon con `pre-commit install` · **When** se intenta commitear un secreto o código que no pasa ruff · **Then** el commit se bloquea y gitleaks no muestra el valor.

### Cómo se verifica

- [x] `pre-commit run --all-files` en verde (local, 2026-11-28)
- [x] Prueba negativa en un repo temporal con un secreto sintético → código 1 (local)
- [x] Integrado en `main` (#8)

## CTRL-S1-03 · CI de calidad

**Título:** `[sec] CI: ruff y pytest en cada PR`
**Etiquetas:** `type:security`, `priority:P0`, `module:infra`, `owner:julian`, `status:in-progress` · **Hito:** S1 · **Rama/PR:** `sec/ci-calidad`

**Amenaza:** R-24 · **ASVS:** no aplica

### Riesgo

Probabilidad: Media · Impacto: Alto. Sin CI, un cambio que rompe la línea base del Avance 3 o el sistema de diseño puede llegar a `main`; Mariana necesita la CI antes de traer los tests del chatbot (S3).

### Control propuesto

Workflow «CI» con los jobs `ruff` y `pytest` en Python 3.12, permisos de solo lectura, sin secretos y con acciones fijadas a SHA.

- **Given** un PR · **When** introduce un error de lint, de formato o una prueba que falla · **Then** el check correspondiente queda en rojo.

### Cómo se verifica

- [x] Ejecución real en verde en GitHub Actions sobre `sec/pre-commit`: [run 46220467800](https://github.com/Marianagmn/CrianzApp/actions/runs/46220467800), `ruff` y `pytest` (162 pruebas), PR #9
- [x] actionlint y zizmor sin hallazgos (local)
- [x] En verde sobre `main` ([CI](https://github.com/Marianagmn/CrianzApp/actions/runs/46680868959), [Seguridad](https://github.com/Marianagmn/CrianzApp/actions/runs/46680869067), `def47e8`)

## CTRL-S1-04 · CI de seguridad

**Título:** `[sec] CI: bandit, pip-audit y gitleaks sobre todo el historial`
**Etiquetas:** `type:security`, `priority:P0`, `module:infra`, `owner:julian`, `status:in-progress` · **Hito:** S1 · **Rama/PR:** `sec/ci-seguridad`

**Amenaza:** R-11 · OWASP LLM03 (cadena de suministro) · **ASVS:** no aplica

### Riesgo

Probabilidad: Media · Impacto: Alto.

### Control propuesto

Workflow «Seguridad» con `bandit` (SAST de scripts, design y src), `pip-audit` (dependencias con hashes) y `gitleaks` (binario verificado por SHA-256, historial completo). Corre también cada lunes.

- **Given** un PR o la ejecución semanal · **When** hay un hallazgo de SAST, una dependencia con CVE o un secreto en cualquier commit · **Then** el check falla.

### Cómo se verifica

- [x] Ejecución real en verde en GitHub Actions sobre `sec/pre-commit`: [run 46220477982](https://github.com/Marianagmn/CrianzApp/actions/runs/46220477982), `bandit`, `pip-audit` y `gitleaks` (36 commits de todas las ramas, sin hallazgos), PR #10
- [x] Pruebas negativas (shell=True, urllib3 1.24.1, secreto sintético borrado del historial) → código 1 (local, en directorios temporales)
- [x] En verde sobre `main` ([CI](https://github.com/Marianagmn/CrianzApp/actions/runs/46680868959), [Seguridad](https://github.com/Marianagmn/CrianzApp/actions/runs/46680869067), `def47e8`)

## CTRL-S1-05 · Rotar las claves del Avance 3

**Título:** `[sec] Rotar las claves de Groq, Google y Tavily del Avance 3`
**Etiquetas:** `type:security`, `priority:P0`, `module:assistant`, `owner:julian`, `status:blocked` · **Hito:** S1 · **Rama/PR:** `sec/gestion-secretos`

**Amenaza:** R-15 · STRIDE: suplantación · **ASVS:** no aplica

### Riesgo

Probabilidad: Alta (la exposición ya ocurrió) · Impacto: Alto.

### Control propuesto

Rotación con el procedimiento de [`secretos.md`](secretos.md) §3 y verificación de las cuatro condiciones de §4 para cada clave. **El issue no lleva detalles de dónde quedaron las claves ni ningún fragmento de ellas.**

- **Given** cada clave expuesta · **When** se rota · **Then** la consola ya no la muestra activa, el proveedor la rechaza como inválida y la nueva funciona en la integración.

### Cómo se verifica

- [ ] Registro de `secretos.md` §6 con las cuatro claves en «Rotada»
- [ ] Mariana confirma que su entorno funciona con las claves nuevas

**Depende de:** acción manual de la persona dueña de cada cuenta.

## CTRL-S1-06 · Modelo de amenazas v1

**Título:** `[sec] Modelo de amenazas v1: STRIDE + OWASP LLM Top 10`
**Etiquetas:** `type:security`, `type:documentation`, `priority:P1`, `module:infra`, `owner:julian`, `status:in-progress` · **Hito:** S1 · **Rama/PR:** `docs/modelo-amenazas`

**Amenaza:** todas (R-01..R-26) · **ASVS:** objetivo nivel 2 (SECURITY.md)

### Control propuesto

`docs/seguridad/modelo-amenazas.md` con activos, actores, flujos, límites de confianza, STRIDE, OWASP LLM Top 10 2025, matriz de riesgos con controles, responsables, semanas y verificación.

- **Given** la arquitectura objetivo · **When** se planifica una semana · **Then** cada componente nuevo tiene sus riesgos y controles con dueño y prueba.

### Cómo se verifica

- [x] Mariana revisa §10 (aprobación de #12, 2026-11-30)
- [x] Ningún control figura como implementado sin una prueba

## CTRL-S1-07 · CODEOWNERS y reglas de revisión

**Título:** `[sec] CODEOWNERS compatible con el flujo de dos integrantes`
**Etiquetas:** `type:security`, `priority:P1`, `module:infra`, `owner:julian`, `status:in-progress` · **Hito:** S1 · **Rama/PR:** `sec/gobernanza-repositorio`

**Amenaza:** R-24 · **ASVS:** no aplica

### Control propuesto

CODEOWNERS asigna la revisión según las áreas del plan §2; la regla de `main` exige una aprobación independiente y no la del propietario del código, para que nadie tenga que aprobar su propio PR.

- **Given** un PR que toca un área con un solo dueño, abierto por ese dueño · **When** se pide revisión · **Then** la aprueba el otro integrante y el PR no queda bloqueado.

### Cómo se verifica

- [x] La pestaña de CODEOWNERS de GitHub no muestra errores (`/codeowners/errors` vacío, 2026-12-01)
- [x] PR de cada integrante aprobados por el otro sin bloqueo de CODEOWNERS (#8–#14 de Julián, #16–#21 de Mariana)
