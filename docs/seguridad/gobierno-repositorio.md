# Gobierno del repositorio

- **Prepara y verifica:** Julián · **Aplica:** Mariana. El repositorio es de su cuenta personal y en esos repositorios solo la dueña cambia las reglas y la configuración de seguridad.
- **Riesgo:** R-24 del [modelo de amenazas](modelo-amenazas.md) (cambios sin revisión en el repo o en la CI)
- **Regla:** nada de esta página cuenta como aplicado hasta que la API de GitHub lo confirme, con la fecha de la verificación.

## 1. Estado verificado

Consultado con la API de GitHub el **2026-12-01**, con la sesión de Julián (permisos `push`, sin `admin`). Estados: ✅ verificado y aplicado · ❌ pendiente · ❓ no verificable con los permisos de Julián (lo confirma Mariana).

| Qué | Resultado | Estado |
|---|---|---|
| Protección de `main` (`/branches/main`) | `protected: true` | ✅ |
| Ruleset de `main`: PR obligatorio (`/rules/branches/main`) | 1 aprobación, descartar aprobaciones obsoletas, **aprobación del último push**, conversaciones resueltas, sin *code owner review* | ✅ Fase 1 |
| Ruleset de `main`: checks obligatorios | `ruff`, `pytest`, `bandit`, `pip-audit`, `gitleaks` (sin exigir rama actualizada) | ✅ Fase 2 |
| Ruleset de `main`: force push y borrado | `non_fast_forward` y `deletion` | ✅ |
| Métodos de fusión | Solo squash (en el ruleset y en el repositorio: merge y rebase desactivados) | ✅ |
| Borrado automático de ramas al fusionar | Activado | ✅ |
| Reporte privado de vulnerabilidades | `enabled: true` | ✅ |
| Dependabot alerts | La API responde con la lista de alertas (vacía) | ✅ Activo |
| Secret scanning y push protection | `/secret-scanning/alerts` responde 404 con los permisos de Julián | ❓ Mariana: Settings → Advanced Security |
| Permisos por defecto de GitHub Actions | `/actions/permissions/workflow` responde 403 con los permisos de Julián | ❓ Mariana: Settings → Actions → General. Los workflows ya declaran `contents: read` |
| Errores de CODEOWNERS | ninguno | ✅ |
| CI en `main` | `CI` y `Seguridad` en verde sobre `def47e8` ([CI](https://github.com/Marianagmn/CrianzApp/actions/runs/46680868959), [Seguridad](https://github.com/Marianagmn/CrianzApp/actions/runs/46680869067)) | ✅ |

### Historial

| Fecha | Qué cambió |
|---|---|
| 2026-11-28 | Primera verificación: `main` sin protección ni rulesets, reporte privado apagado, tres métodos de fusión permitidos. Los PR #1 a #7 se habían fusionado sin una aprobación registrada |
| 2026-11-28 → 12-01 | Mariana aplica las fases 1 y 2, deja solo squash, activa el reporte privado, Dependabot y el borrado automático de ramas. Los PR #8 a #24 se integran con aprobación independiente |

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

### Controles obligatorios después de la integración

La API de reglas efectivas de `main` confirmó cinco controles el 10 de diciembre
de 2026. El ruleset exige squash, una aprobación independiente del último push
y conversaciones resueltas. Un nuevo push invalida las revisiones antiguas. Cuando también existan con el nombre exacto y hayan pasado sobre
`main`, la propietaria debe añadir `mypy`, `e2e`, `docker` y `zap-baseline`
en **Settings → Rules → Rulesets → main → Require status checks**. Seleccionar
GitHub Actions como fuente y verificar que el ruleset activo conserva
`ruff`, `pytest`, `bandit`, `pip-audit` y `gitleaks`. Registrar una captura
o la consulta de la API efectiva tras guardar.
