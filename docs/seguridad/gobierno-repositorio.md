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

## 2. CODEOWNERS en un equipo de dos

- Las rutas siguen el plan §2: IA, evaluación, diseño y visualización son de Mariana; identidad, privacidad, auditoría, autenticación, `docs/seguridad/`, workflows y `SECURITY.md` son de Julián; el resto, de los dos.
- GitHub pide automáticamente la revisión del dueño de cada ruta. Sirve para asignar y para dejar claro quién responde por qué.
- **No se activa «Require review from Code Owners».** En una ruta de un solo dueño, un PR de ese dueño necesitaría su propia aprobación, que GitHub no permite: quedaría bloqueado para siempre.
- Lo que se exige es **una aprobación de alguien distinto del autor**. Con dos integrantes, eso siempre es el otro, y cumple la regla del plan («ningún PR se fusiona sin revisión del otro»).

## 3. Orden para no bloquear la CI

Un check obligatorio tiene que haber corrido al menos una vez para poder elegirlo. Por eso:

1. Fusionar `sec/pre-commit` (base de la CI).
2. Fusionar `sec/ci-calidad` y `sec/ci-seguridad`, después de verificar que sus checks corrieron en verde en el propio PR.
3. Configurar el ruleset de [§4](#4-ruleset-de-main), ya con los cinco checks disponibles.
4. Verificar con [§6](#6-cómo-verificar) y registrar el resultado en §1 en un PR, que ya pasa por las reglas nuevas.

## 4. Ruleset de `main`

En GitHub: **Settings → Rules → Rulesets → New ruleset → New branch ruleset**.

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
| Require status checks to pass | ✅ |
| · Checks | `ruff`, `pytest`, `bandit`, `pip-audit`, `gitleaks` (source: GitHub Actions) |
| · Require branches to be up to date before merging | ❌ al principio: con PR pequeños, obligaría a actualizar cada rama tras cada fusión. Se reconsidera si aparecen roturas por integración |

Los nombres de los checks son los `name:` de los jobs de `.github/workflows/ci.yml` y `seguridad.yml`. Si un job se renombra, hay que actualizar el ruleset en el mismo PR.

**Si una emergencia exige saltar la regla:** se desactiva el ruleset, se hace el cambio, se reactiva y se deja constancia en un issue con el motivo. No se agrega a nadie a la lista de excepciones.

## 5. Configuración del repositorio

| Dónde | Qué | Por qué |
|---|---|---|
| Settings → General → Pull Requests | ✅ Allow squash merging · ❌ Allow merge commits · ❌ Allow rebase merging | CONTRIBUTING: se fusiona con squash |
| Settings → General → Pull Requests | ✅ Automatically delete head branches | Al fusionar un PR apilado, GitHub cambia la base del siguiente a `main` |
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
curl -s $A/rules/branches/main | python3 -m json.tool        # pull_request, required_status_checks, non_fast_forward, deletion
curl -s $A/private-vulnerability-reporting                  # {"enabled": true}
curl -s $A/codeowners/errors                                # {"errors": []}
```

Con permisos de administración (Mariana): `gh api repos/Marianagmn/CrianzApp --jq '{squash: .allow_squash_merge, merge: .allow_merge_commit, rebase: .allow_rebase_merge, seguridad: .security_and_analysis}'`.

**Prueba funcional:** con las reglas activas, un `git push` directo a `main` debe ser rechazado, y un PR con un check en rojo no debe mostrar el botón de fusionar.
