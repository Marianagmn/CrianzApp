# Cómo contribuir

Reglas de trabajo de Mariana y Julián. Si una regla estorba, se cambia en un PR, no se ignora.

## Flujo

1. Todo empieza en un **issue** del tablero, enlazado a un `RC-xx` (requisito de la investigadora), `RF-xx` o ADR, con criterio de aceptación *Given/When/Then*.
2. Rama desde `main`:
   - `feat/<rc-o-tema>` funcionalidad · `fix/<tema>` corrección · `sec/<tema>` control de seguridad · `docs/<tema>` documentación · `test/<tema>` solo pruebas.
3. PR pequeño (idealmente < 400 líneas), con la plantilla completa.
4. **Revisión obligatoria del otro**. Si toca un área con dueño ([plan §2](docs/plan/plan-de-trabajo.md#2-roles)), la aprueba el dueño; si el autor es el dueño, la aprueba el otro. La aprobación se da con *Approve* en GitHub: fusionar no cuenta como aprobación.
5. CI en verde. Se fusiona con *squash*.

`main` se protege así: sin push directo, sin fusionar sin aprobación ni con la CI en rojo. La configuración y su estado verificado están en [gobierno del repositorio](docs/seguridad/gobierno-repositorio.md); una regla escrita aquí no cuenta como aplicada hasta que GitHub la confirme.

## Commits

[Conventional Commits](https://www.conventionalcommits.org/es/v1.0.0/) en español:

```
feat(biblioteca): filtrar micro-módulos por principio TBRI
fix(auth): no revelar si el correo existe en la recuperación
sec(asistente): redactar teléfonos antes de enviar al LLM
docs(adr): ADR-009 sesión en servidor
test(authz): cuenta A no lee check-ins de B
```

Tipos: `feat`, `fix`, `sec`, `docs`, `test`, `refactor`, `chore`, `ci`.

## Definición de terminado

Una tarea está terminada cuando:

- [ ] Cumple el criterio de aceptación del issue.
- [ ] Tiene pruebas: unitarias e integración, y **negativas** si hay autorización (otro usuario, otro rol, otra cohorte).
- [ ] La autorización se verifica en el backend, por objeto y alcance.
- [ ] No guarda ni registra en logs texto de conversaciones, secretos ni datos personales que no estén en el diccionario de datos.
- [ ] Si cambia el esquema, trae migración de Alembic reversible.
- [ ] Si tiene UI: funciona a 320 px, con teclado, y pasa axe-core sin violaciones serias.
- [ ] Si toca IA: prompt versionado y evaluación actualizada en `docs/ia/`.
- [ ] La documentación afectada (README, ADR, `docs/`) se actualiza **en el mismo PR**.

La versión completa está en [05-roadmap-validacion.md §5](docs/arquitectura/05-roadmap-validacion.md#5-definition-of-done-dod).

## Pruebas

| Carpeta | Qué prueba | Red externa |
|---|---|---|
| `tests/unit/` | Dominio y casos de uso | No |
| `tests/integration/` | BD, migraciones, índice RAG | No (PostgreSQL de prueba) |
| `tests/authz/` | Matriz de permisos, BOLA/IDOR | No |
| `tests/security/` | CSRF, sesión, cabeceras, XSS, subidas, prompt injection | No |
| `tests/conversation/` | Golden set y casos de comportamiento del asistente | No (LLM simulado) |
| `tests/e2e/` | Recorridos con Playwright, responsive y accesibilidad | No |
| `evaluation/` | Ragas y evaluaciones con LLM real | **Sí**: se corre a mano, no en CI |

## Entorno local

Requisitos: Git y [uv](https://docs.astral.sh/uv/). La versión de Python está en `.python-version` (3.12); no uses el Python del sistema si es otro (Ragas falla en 3.14, ADR-007).

```bash
uv python install 3.12                 # solo si no la tienes
uv venv --seed --python 3.12 .venv     # entorno aislado, ignorado por Git
source .venv/bin/activate
pip install --require-hashes -r requirements-dev.txt
pre-commit install                     # activa los hooks en este clon
```

### Qué revisan los hooks

En cada `git commit`, sobre los archivos preparados:

| Hook | Qué hace |
|---|---|
| `ruff check` | Lint con las reglas de `pyproject.toml`; corrige lo seguro y te pide volver a preparar |
| `ruff format` | Formato de los `.py` y de los bloques de Python dentro de los `.md` (el texto no cambia), igual que la CI |
| `gitleaks` | Bloquea el commit si hay un secreto; la salida muestra la regla, nunca el valor |

La primera ejecución tarda un par de minutos: pre-commit prepara ruff y compila gitleaks (descarga Go si no lo tienes).

### Ejecutar a mano y validar

```bash
pre-commit run --all-files    # los tres hooks deben decir Passed
ruff check . && ruff format --check .
python -m pytest
```

### PostgreSQL y navegador para las pruebas

Sin servicios, `python -m pytest` omite (con el motivo visible) las pruebas que los necesitan. Para correrlas todas, como la CI:

```bash
# PostgreSQL 16 desechable, solo en tu máquina (la contraseña es solo de pruebas)
docker run -d --rm --name crianzapp-pg-pruebas -e POSTGRES_USER=crianzapp \
  -e POSTGRES_PASSWORD=solo-local -e POSTGRES_DB=crianzapp_pruebas -p 127.0.0.1:55432:5432 postgres:16
export CRIANZAPP_PRUEBAS_DATABASE_URL=postgresql://crianzapp:solo-local@127.0.0.1:55432/crianzapp_pruebas

python -m playwright install chromium   # una vez
python -m pytest                        # incluye PostgreSQL, Alembic y las E2E
docker stop crianzapp-pg-pruebas        # se borra sola (--rm)
```

`CRIANZAPP_PRUEBAS_DATABASE_URL` apunta a un **servidor** de pruebas: debe ser local (127.0.0.1, ::1 o localhost), no puede ser igual a `DATABASE_URL` y no se usa si `CRIANZAPP_ENTORNO` es staging o produccion. Cada ejecución crea su propia base `crianzapp_prueba_<aleatorio>`, marcada como desechable, y la borra al terminar; antes de cualquier operación destructiva se comprueba en la base misma que es esa (`tests/db/desechable.py`). Con `CRIANZAPP_EXIGIR_POSTGRES=1` y `CRIANZAPP_EXIGIR_E2E=1` (así corre la CI) esas pruebas fallan en lugar de omitirse.

### Dependencias

`requirements-dev.in` lista las directas; `requirements-dev.txt` es el archivo fijado con hashes que se instala. Para agregar o actualizar una:

```bash
pip-compile --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url requirements-dev.in
pip install --require-hashes -r requirements-dev.txt
pip-audit -r requirements-dev.txt --require-hashes --disable-pip
```

Los dos archivos van en el mismo PR. Para actualizar las versiones de los hooks: `pre-commit autoupdate --freeze` y revisar el diff.

### Si un hook falla

- **ruff:** si corrigió solo, revisa el cambio y vuelve a hacer `git add`. Si no, `ruff check --fix .` o `ruff format .`. Una excepción (`noqa` o `per-file-ignores`) solo se acepta para una regla concreta y con el motivo escrito al lado.
- **gitleaks:** saca el secreto del archivo y vuelve a preparar. **Si era un secreto real, ya cuenta como expuesto**: avisa a Julián y rótalo aunque el commit no haya salido ([SECURITY](SECURITY.md)). Si es un falso positivo, se agrega su *fingerprint* a `.gitleaksignore` en un PR que revisa Julián.
- **`pre-commit` no encontrado:** activa el entorno (`source .venv/bin/activate`).
- No uses `git commit --no-verify`: la CI corre los mismos controles y el PR no se fusiona en rojo.

## Decisiones

Toda decisión con alternativas y consecuencias se registra como ADR en `docs/arquitectura/adr/` con la [plantilla](docs/arquitectura/adr/ADR-template.md). Una ADR aceptada no se edita: se crea otra que la sustituye.

## Lo que nunca va al repositorio

Archivos `.env`, claves, bases de datos, exportaciones, conversaciones, datos de personas reales, el índice vectorial generado. gitleaks lo bloquea en `pre-commit` y en CI.

Las suites T-AUTH, T-CONSENT, T-AUTHZ y T-PRIV usan PostgreSQL desechable y
aplican `SET ROLE crianzapp_app` a las conexiones de la aplicación. El
servidor indicado por `CRIANZAPP_PRUEBAS_DATABASE_URL` debe ser local y
permitir crear bases y el rol de pruebas. La demo de navegador también usa
ese servidor; mantén `CRIANZAPP_EXIGIR_POSTGRES=1` para exigir cobertura
de persistencia tanto con `pytest -m e2e` como con `pytest -m "not e2e"`.

### Demo sintética de identidad

Ejecutar la prueba de API en Chromium con Playwright instalado y
`CRIANZAPP_PRUEBAS_DATABASE_URL` apuntando al servidor local de pruebas.
El comando exige tanto PostgreSQL como Chromium.

```bash
CRIANZAPP_EXIGIR_POSTGRES=1 CRIANZAPP_EXIGIR_E2E=1 \
  python -m pytest tests/db/test_demo_sintetica.py -m e2e
```

La fixture crea una base marcada, genera invitación y correo sintéticos
en memoria y cierra la base al terminar. Los enlaces y tokens no se
imprimen. La prueba ejecuta navegación en Chromium y llamadas a la API
same-origin con CSRF. Las pruebas de accesibilidad siguen ejecutando
axe-core sobre las páginas públicas. Campos, botones, teclado, mensajes
y axe-core de las nuevas pantallas se validarán cuando se integren sus
plantillas.
