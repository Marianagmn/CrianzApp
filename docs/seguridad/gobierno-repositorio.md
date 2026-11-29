# Gobierno del repositorio

- **Prepara y verifica:** Julián · **Aplica:** Mariana. El repositorio es de su cuenta personal y en esos repositorios solo la dueña cambia las reglas y la configuración de seguridad.
- **Riesgo:** R-24 del [modelo de amenazas](modelo-amenazas.md) (cambios sin revisión en el repo o en la CI)
- **Regla:** nada de esta página cuenta como aplicado hasta que la API de GitHub lo confirme, con la fecha de la verificación.

## 1. Estado verificado

Consultado con la API pública de GitHub el **2026-11-28**:

| Qué | Resultado | Estado |
|---|---|---|
| Protección de `main` (`/branches/main`) | `protected: false` | ❌ Sin aplicar |
| Rulesets que afectan a `main` (`/rules/branches/main`) | ninguno | ❌ Sin aplicar |
| Reporte privado de vulnerabilidades | `enabled: false` | ❌ Desactivado, aunque `SECURITY.md` pide usarlo |
| Errores de CODEOWNERS (`/codeowners/errors`) | ninguno | ✅ Correcto |
| Aprobaciones en los PR #1 a #7 | ninguna; todos fusionados con merge commit | Registro histórico |
| Métodos de fusión (`/repos`, con la sesión de Julián) | merge commit, rebase y squash **permitidos** | ❌ Falta dejar solo squash |
| Permisos de Julián en el repositorio | `push: true`, `admin: false` | Confirma que la configuración la hace Mariana |
| Secret scanning, push protection, Dependabot | no visibles sin permisos de administración | ❓ Lo verifica Mariana |
| Checks de CI ejecutados en GitHub Actions | `ruff` y `pytest` en #9 ([run 46220467800](https://github.com/Marianagmn/CrianzApp/actions/runs/46220467800)); `bandit`, `pip-audit` y `gitleaks` en #10 ([run 46220477982](https://github.com/Marianagmn/CrianzApp/actions/runs/46220477982); gitleaks escaneó 36 commits de todas las ramas, sin hallazgos) | ✅ Corrieron en verde sobre `sec/pre-commit`; todavía **no** están en `main` |

## 2. CODEOWNERS en un equipo de dos

- Las rutas siguen el plan §2: IA, evaluación, diseño y visualización son de Mariana; identidad, privacidad, auditoría, autenticación, `docs/seguridad/`, workflows y `SECURITY.md` son de Julián; el resto, de los dos.
- GitHub pide automáticamente la revisión del dueño de cada ruta. Sirve para asignar y para dejar claro quién responde por qué.
- **No se activa «Require review from Code Owners».** En una ruta de un solo dueño, un PR de ese dueño necesitaría su propia aprobación, que GitHub no permite: quedaría bloqueado para siempre.
- Lo que se exige es **una aprobación de alguien distinto del autor**. Con dos integrantes, eso siempre es el otro, y cumple la regla del plan («ningún PR se fusiona sin revisión del otro»).

## 3. Protección progresiva

Un check obligatorio tiene que existir en `main` y haber corrido antes de exigirlo; si se exige antes, ningún PR se puede fusionar. Por eso la protección se aplica en dos fases:

| Fase | Cuándo | Qué se activa |
|---|---|---|
| **1** | Ya, antes de fusionar cualquier PR de S1 | PR obligatorio y **una aprobación de alguien distinto del autor**, sin force push ni borrado, conversaciones resueltas y solo squash ([§4.1](#41-fase-1-revisión-obligatoria)) |
| **2** | Cuando #9 y #10 estén en `main` y sus checks hayan corrido en verde **sobre `main`** | Los cinco checks obligatorios ([§4.2](#42-fase-2-checks-obligatorios)) |

Desde la fase 1, la revisión de Mariana (o de Julián, si el autor es ella) es obligatoria para fusionar, sin excepciones.

### 3.1 Integración de los PR apilados de S1

#9 y #10 tienen como base `sec/pre-commit` (#8). Con squash, `main` recibe un commit nuevo y las ramas de #9 y #10 conservan los commits originales de #8. Para que su diff tenga solo lo suyo, sin force push:

1. Mariana aprueba y fusiona #8 con squash. **`sec/pre-commit` no se borra todavía.**
2. Julián fusiona `main` en `sec/ci-calidad` y `sec/ci-seguridad` (merge normal) y comprueba en local que `git diff origin/main...HEAD` muestre solo los archivos del PR.
3. Julián cambia la base de #9 y #10 a `main` y luego hace el push de la rama actualizada. Así el push vuelve a disparar los checks, ya contra `main`.
4. Julián verifica con `gh pr diff --name-only` que el diff contiene solo lo suyo y que los checks están en verde, y entonces los pasa de borrador a listo.
5. Mariana revisa y fusiona #9 y #10 con squash. Recién entonces se puede borrar `sec/pre-commit`.
6. Con los checks ya en `main`, se activa la fase 2.

## 4. Ruleset de `main`

En GitHub: **Settings → Rules → Rulesets → New ruleset → New branch ruleset**. Es un solo ruleset: en la fase 2 se edita para agregar los checks.

### 4.1 Fase 1: revisión obligatoria

| Campo | Valor |
|---|---|
| Ruleset name | `main` |
| Enforcement status | **Active** |
| Bypass list | **Vacía** (ni la administradora la salta sin desactivar la regla, y eso queda registrado) |
| Target branches | **Include default branch** |
| Restrict deletions | ✅ |
| Block force pushes | ✅ |
| Require a pull request before merging | ✅ |
| · Required approvals | **1** |
| · Dismiss stale pull request approvals when new commits are pushed | ✅ |
| · Require review from Code Owners | ❌ (ver §2) |
| · Require approval of the most recent reviewable push | ✅ (quien hizo el último push no puede ser quien aprueba) |
| · Require conversation resolution before merging | ✅ |
| · Allowed merge methods | **Squash** |
| Require status checks to pass | ❌ en la fase 1 |

### 4.2 Fase 2: checks obligatorios

Se edita el mismo ruleset cuando se cumplen las condiciones de la fase 2 en §3:

| Campo | Valor |
|---|---|
| Require status checks to pass | ✅ |
| · Checks | `ruff`, `pytest`, `bandit`, `pip-audit`, `gitleaks` (source: GitHub Actions) |
| · Require branches to be up to date before merging | ❌ al principio: con PR pequeños, obligaría a actualizar cada rama tras cada fusión. Se reconsidera si aparecen roturas por integración |

Después de activarla, los PR que se abrieron cuando `main` no tenía workflows (#11 a #14) se actualizan con `main` para que corran los checks antes de fusionarse.

Los nombres de los checks son los `name:` de los jobs de `.github/workflows/ci.yml` y `seguridad.yml`. Si un job se renombra, hay que actualizar el ruleset en el mismo PR.

**Si una emergencia exige saltar la regla:** se desactiva el ruleset, se hace el cambio, se reactiva y se deja constancia en un issue con el motivo. No se agrega a nadie a la lista de excepciones.

## 5. Configuración del repositorio

| Dónde | Qué | Por qué |
|---|---|---|
| Settings → General → Pull Requests | ✅ Allow squash merging · ❌ Allow merge commits · ❌ Allow rebase merging | CONTRIBUTING: se fusiona con squash |
| Settings → General → Pull Requests | Automatically delete head branches: **no activar todavía** | Se activa cuando #9 y #10 ya tengan `main` como base (§3.1, paso 5). Antes, borrar `sec/pre-commit` cambiaría su base sin el merge de `main` que limpia el diff |
| Settings → Advanced Security | ✅ Private vulnerability reporting | Es el canal que indica `SECURITY.md`; hoy está apagado |
| Settings → Advanced Security | ✅ Dependency graph · ✅ Dependabot alerts | Alertas de CVE además de pip-audit. Las actualizaciones automáticas se deciden aparte |
| Settings → Advanced Security | ✅ Secret scanning · ✅ Push protection | Segunda barrera detrás de gitleaks; gratis en repositorios públicos |
| Settings → Actions → General → Workflow permissions | **Read repository contents and packages permissions** · ❌ Allow GitHub Actions to create and approve pull requests | Mínimo privilegio por defecto, aunque cada workflow ya declara `contents: read` |
| Settings → Actions → General → Fork pull request workflows | **Require approval for all external contributors** | Un PR de un desconocido no ejecuta nada sin que lo aprueben |

## 6. Cómo verificar

Lectura pública, sin token (cualquiera de los dos):

```bash
A=https://api.github.com/repos/Marianagmn/CrianzApp
curl -s $A/branches/main | python3 -c "import json,sys; print(json.load(sys.stdin)['protected'])"   # True
curl -s $A/rules/branches/main | python3 -m json.tool        # fase 1: pull_request, non_fast_forward, deletion; fase 2: + required_status_checks
curl -s $A/private-vulnerability-reporting                  # {"enabled": true}
curl -s $A/codeowners/errors                                # {"errors": []}
```

Con permisos de administración (Mariana): `gh api repos/Marianagmn/CrianzApp --jq '{squash: .allow_squash_merge, merge: .allow_merge_commit, rebase: .allow_rebase_merge, seguridad: .security_and_analysis}'`.

**Prueba funcional:** desde la fase 1, un `git push` directo a `main` debe ser rechazado y un PR sin aprobación no se puede fusionar; desde la fase 2, tampoco uno con un check en rojo.
