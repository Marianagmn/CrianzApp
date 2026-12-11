# CrianzApp

Plataforma web de apoyo a un programa de parentalidad basado en **TBRI®** (Intervención Relacional Basada en la Confianza) para cuidadores de niños y niñas en primera infancia. Acompaña el programa sincrónico con micro-módulos, check-ins, un asistente con IA acotada y un panel de monitoreo para el equipo facilitador, y produce los datos de adherencia que necesita el estudio.

Trabajo de grado de **Mariana Alejandra Gordillo Meneses** y **Julián David Cristancho Niño**.

> **Estado.** CrianzApp parte del corte preliminar 0.9.0 documentado en #59 y de la integración #53 ([registro](docs/plan/integracion-s4-s16.md)). Esta rama reúne la inscripción y los controles de S4–S16 para revisión con datos sintéticos. El piloto, Railway y la publicación v1.0.0 requieren autorización. Consulta el [estado del plan](docs/plan/estado.md), la [trazabilidad](docs/requisitos/04-trazabilidad-v1.md) y la [lista de publicación](docs/cierre/publicacion-v1.md).
>
> **Datos:** solo datos sintéticos hasta contar con el aval de ética institucional. CrianzApp no es un servicio de diagnóstico ni de atención de crisis.

## Qué hace

| Para el cuidador | Para el equipo facilitador e investigación |
|---|---|
| Onboarding con marco TBRI, registro mínimo y consentimiento por finalidad | Dashboard de adherencia digital (activa y pasiva) y asistencia a sesiones |
| Biblioteca de micro-módulos (10–15 min) por principio: Empoderamiento, Conexión, Corrección | Alertas de escalamiento humano por riesgo, estrés elevado o inactividad |
| Chat con IA que responde solo con la guía, cita la fuente y lleva al módulo correspondiente | Métricas del motor de IA: consultas por principio, escalamiento, autonomía |
| Check-ins de 1–3 minutos: estrés en 1 clic y práctica en el hogar | Escalas de usabilidad y aceptabilidad (SUS, UES-SF, WAI-SR, NPS) |
| Simulador de role-play, gimnasio relacional e insignias* | Export seudonimizado para el análisis del estudio |
| Muro de conexión moderado y recordatorios por WhatsApp* | Moderación del muro |

\* Módulos de la fase 4, detrás de *feature flags* ([ADR-008](docs/arquitectura/adr/ADR-008-alcance-ampliado-por-cliente.md)).

## Stack

Python 3.12 · Flask 3 (monolito modular, Jinja) · PostgreSQL 16 + SQLAlchemy 2 + Alembic · Chroma + BM25 para el RAG · Groq (tool calling) · pytest + Playwright · CI con ruff, mypy, pytest (con PostgreSQL), Playwright y axe-core, bandit, pip-audit y gitleaks; ZAP Baseline pasivo y SBOM CycloneDX en el workflow de seguridad de la rama de revisión. Justificación en [ADR-001](docs/arquitectura/adr/ADR-001-monolito-flask.md) a [ADR-007](docs/arquitectura/adr/ADR-007-stack-y-herramientas.md).

## Ejecutar

Requisitos: Docker con Compose v2, o Python 3.12 con [uv](https://docs.astral.sh/uv/) y un PostgreSQL 16.

### Con Docker (recomendado)

```bash
cp .env.example .env && chmod 600 .env
# Completa SECRET_KEY y las tres contraseñas de PostgreSQL. Cada una se genera con:
#   python -c "import secrets; print(secrets.token_hex(32))"
docker compose up --build
```

Abre <http://127.0.0.1:8000>. Compose levanta PostgreSQL 16 (sin puerto publicado), aplica las migraciones en un servicio que termina y arranca la app con Gunicorn, como un usuario sin privilegios y con el sistema de archivos de solo lectura. `docker compose down` la apaga y conserva la base (vive en el volumen `crianzapp_datos-postgres`).

### Sin Docker

Con el entorno de [CONTRIBUTING § Entorno local](CONTRIBUTING.md#entorno-local) y un PostgreSQL 16 propio, define en tu terminal `CRIANZAPP_ENTORNO`, `SECRET_KEY` y `DATABASE_URL` (ver `.env.example`) y:

```bash
alembic upgrade head                  # migraciones
flask --app src/crianzapp verificar   # entorno, base (sin credenciales) y si está lista
flask --app src/crianzapp run         # http://127.0.0.1:5000
```

### Configuración

| Variable | Para qué |
|---|---|
| `CRIANZAPP_ENTORNO` | `desarrollo`, `pruebas`, `staging` o `produccion`. Obligatoria |
| `SECRET_KEY` | Firma de cookies y tokens CSRF; al menos 32 caracteres aleatorios |
| `DATABASE_URL` | `postgresql+psycopg://usuario:contraseña@host:5432/base` |
| `CRIANZAPP_DEBUG` | `false` por defecto; prohibido en staging y producción |
| `CRIANZAPP_PROXIES_CONFIABLES` | Proxies delante de la app (0 en local) |
| `CRIANZAPP_PROXIES_REDES` | Redes (CIDR) de esos proxies; obligatoria si hay proxies |
| `CRIANZAPP_HOSTS_PERMITIDOS` | Hosts que la app atiende; obligatoria en staging y producción (otro host: 400) |

Si falta o es inválida alguna, la app no arranca y el mensaje dice qué variable revisar, nunca su valor.

### Pruebas

```bash
python -m pytest                       # todo lo que se puede correr sin servicios externos
python -m playwright install chromium  # una vez, para las E2E de accesibilidad y CSP
```

Las de PostgreSQL necesitan `CRIANZAPP_PRUEBAS_DATABASE_URL`, que apunta a un servidor de pruebas **local**: cada ejecución crea su propia base desechable y la borra al terminar (ver CONTRIBUTING). Sin esa variable se omiten con el motivo visible. En la CI corren contra PostgreSQL y Chromium reales. En todos lados se omiten las 16 pruebas que necesitan el corpus TBRI, que no se versiona (SUP-20).

Alcance de las cifras de calidad: la cobertura (87 % al cierre de S2) se mide sobre el paquete `crianzapp`; mypy estricto revisa `domain/`, `application/` (salvo el asistente, con errores de tipos pendientes) y los módulos de S2, no todo el repositorio.

### Errores comunes

| Síntoma | Causa |
|---|---|
| `Falta SECRET_KEY en .env` al hacer `docker compose up` | Falta completar `.env` |
| `La configuración no es válida` | El mensaje lista cada variable que falta o es inválida |
| `/health/ready` responde 503 | La base no responde; `/health/live` sigue en 200 |
| Cambiaste una contraseña de PostgreSQL y ya no conecta | Las contraseñas se fijan al crear el volumen: cámbiala también en la base, sin borrar nada (abajo) |
| `Host` no permitido (400) | Abriste la app con un nombre que no está en `CRIANZAPP_HOSTS_PERMITIDOS` |
| El puerto 8000 está ocupado | Cambia el primer número de `ports` en `compose.yaml` |

### Cambiar una contraseña de PostgreSQL sin perder datos

Las contraseñas de `.env` se aplican solo cuando se crea el volumen. Para cambiar una después:

```bash
docker compose exec db psql -U crianzapp_admin -d crianzapp
# dentro de psql (pide la clave nueva dos veces y no la muestra):
\password crianzapp_app            # o crianzapp_migraciones
\q
```

Después pon el mismo valor en `.env` y ejecuta `docker compose up -d`: compose recrea los servicios con la clave nueva y el volumen (los datos) se conserva.

Para revisar la configuración **sin imprimir secretos**, usa `docker compose config --no-interpolate`. `docker compose config` a secas muestra los valores de `.env`.

**Borrar la base local** (`docker compose down -v`) solo tiene sentido si los datos son desechables: aquí solo hay datos sintéticos (SUP-19), pero se pierde todo lo creado localmente. Antes, confirma qué volumen se borra:

```bash
docker volume ls --filter label=com.docker.compose.project=crianzapp   # solo los de este proyecto
docker compose down                       # apaga sin borrar
docker volume rm crianzapp_datos-postgres # borra solo ese volumen, por su nombre
```

## Equipo

| | Área de la que es dueña/o |
|---|---|
| **Mariana** | IA y visual computing: asistente (RAG y agente), evaluación, clasificadores, simulador, visualización de datos, sistema de diseño |
| **Julián** | Ciberseguridad: identidad y acceso, consentimiento y privacidad, auditoría, seguridad del asistente, moderación, CI de seguridad, pentests |

El resto se trabaja en carga compartida y equitativa; las reglas están en el [plan](docs/plan/plan-de-trabajo.md#2-roles).

## Documentación

| Documento | Para qué |
|---|---|
| [Plan de trabajo](docs/plan/plan-de-trabajo.md) | Las 16 semanas: quién hace qué, qué se necesita del otro, pruebas y documentación |
| [Mapa de la documentación](docs/README.md) | Qué leer según tu rol y qué hay en cada carpeta |
| [Auditoría integral](docs/auditoria/auditoria-integral.md) | Código, requisitos, usabilidad, evidencia de apps similares y estudios propuestos |
| [Plan de mejora y versiones](docs/plan/plan-de-mejora.md) | Qué hacer ahora, versiones 0.10 → 2.0, líneas de trabajo e indicadores |
| [Requisitos de la investigadora](docs/requisitos/01-requisitos-cliente.md) | Lo que pidió, trazado a requisitos y semanas |
| [Supuestos y pendientes](docs/requisitos/02-supuestos-y-pendientes.md) | Lo que no definió y el valor con el que avanzamos |
| [Trazabilidad para la v1.0](docs/requisitos/04-trazabilidad-v1.md) | Cada requisito frente a `main`: cumplido, apagado o pendiente, y mejoras |
| [Migración del chatbot](docs/plan/migracion-chatbot.md) | Cómo entra el agente del Avance 3 |
| [Arquitectura implementada](docs/arquitectura/08-arquitectura-implementada.md) | **Empieza aquí**: qué existe hoy, cómo se conecta y quién es dueño, con diagramas |
| [Estado del plan](docs/plan/estado.md) | Lo planeado frente a lo hecho, semana por semana y por persona |
| [Arquitectura (índice)](docs/arquitectura/00-LEEME.md) | Diseño base, especificación, API, privacidad, roadmap y ADR |
| [Asistente e IA](docs/ia/asistente.md) | Agente, [evaluación final](docs/ia/evaluacion-final.md), [evaluación de citas](docs/ia/evaluacion.md), [gobernanza del corpus](docs/ia/gobernanza-corpus.md) y [alt-text](docs/ia/alt-text-vision.md) |
| [Diseño y plantillas](docs/diseno/plantillas.md) | Sistema de diseño, componentes, pantallas y cómo se verifica la accesibilidad |
| [Demos](docs/demos/demo-1.md) | Guiones y actas de las demos 1 a 4 |
| [Manuales](docs/manuales/cuidador.md) | Del [cuidador](docs/manuales/cuidador.md) y del [facilitador](docs/manuales/facilitador.md) |
| [Seguridad y privacidad](docs/tesis/capitulo-seguridad-y-privacidad.md) | Diseño, validación técnica, resultados y límites del estudio |
| [Operación](docs/operacion/railway.md) | Preparación de Railway, [incidentes](docs/operacion/incidentes.md) y [recuperación](docs/operacion/respaldo-y-recuperacion.md) |
| [CHANGELOG](CHANGELOG.md) | Cambios hasta la 1.0.0 y [lista de publicación](docs/cierre/publicacion-v1.md) |
| [CONTRIBUTING](CONTRIBUTING.md) | Ramas, commits, PR y definición de terminado |
| [SECURITY](SECURITY.md) | Cómo reportar una vulnerabilidad y reglas de datos |

## Origen

El asistente viene del repositorio `AsistenteCrianza` (avances 2 y 3 del curso de IA): RAG con evaluación Ragas y luego un agente con tool calling y búsqueda web controlada. Su incorporación está en el [plan de migración](docs/plan/migracion-chatbot.md).

## Demostración integral

El modo `--integral` usa cuentas y bases desechables, los roles PostgreSQL
`crianzapp_app` y `crianzapp_operador`, persistencia del estudio y un
asistente simulado local. Incluye solicitudes voluntarias de apoyo con seguimiento sintético. Ver los recorridos por rol y la evidencia en el
[cierre de integración](docs/cierre/integracion-final.md).

## Identidad y estudio

El [contrato OpenAPI](docs/arquitectura/openapi-s3-s4.yaml) recoge las rutas de
identidad, estudio, contenido y práctica verificadas en la rama de revisión.
Las pruebas usan cuentas `example.com`, PostgreSQL desechable y consentimiento
marcado BORRADOR.

- [Autenticación y consentimiento](docs/seguridad/autenticacion.md)
- [Matriz de permisos y rutas](docs/seguridad/matriz-permisos.md)
- [Integración de onboarding y cohortes](docs/seguridad/integracion-estudio.md)
- [Auditoría de seguridad](docs/seguridad/auditoria.md)
- [Diccionario de datos](docs/datos/diccionario.md)
