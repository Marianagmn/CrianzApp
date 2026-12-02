# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versionado: [SemVer](https://semver.org/lang/es/).

## [Sin publicar] — candidata a 1.0.0

Recoge las semanas 1 a 16 del [plan](docs/plan/plan-de-trabajo.md). El estado de cada pieza (fusionada, en PR o pendiente) está en [docs/plan/estado.md](docs/plan/estado.md).

### Fundaciones y núcleo seguro (S1–S4)

- **Repositorio y CI** (#1–#16, #22–#26):
  - repositorio profesional: plan, requisitos y supuestos, ADR-001..008;
  - CI con ruff, pytest, mypy, bandit, pip-audit, gitleaks y e2e;
  - `main` protegido y CODEOWNERS.
- **Línea base del Avance 3:** golden set y Ragas, congelados con SHA-256 (#2).
- **Diseño y páginas públicas:**
  - sistema de diseño con contraste AA y wireframes (#3, #4);
  - plantillas accesibles, páginas públicas, Playwright y axe-core con WCAG 2.2 AA (#17–#19).
- **Aplicación base:** configuración que falla cerrada, `create_app`, PostgreSQL 16 con Alembic, CSP estricta, CSRF y Docker (#27–#35).
- **Cuentas:** sesiones opacas en el servidor (ADR-009) y consentimiento por finalidad y versión (#36), con sus pantallas (#38).
- **Autorización y estudio:** autorización por alcance con 404 en recursos ajenos, auditoría sin contenido e identidad separada del seudónimo (#37).
- **Caracterización y programa:** caracterización multipaso desde YAML, catálogo de cohortes y sesiones (#39).
- **Asistente:** el agente del Avance 3 queda detrás de puertos (M1, #20).
- **Datos sintéticos:** generador (#21).

### Programa digital (S5–S7)

- **Biblioteca** (#40):
  - micro-módulos por principio en cinco formatos;
  - lo no publicado da 404;
  - alt-text que propone un modelo de visión y aprueba una persona.
- **Chat integrado** (#41):
  - citas `[Fuente N]` verificables;
  - historial en el servidor con TTL (ADR-010);
  - `AssistantTurn` sin texto;
  - gobernanza del corpus con `flask corpus rebuild`.
- **Recomendación, clasificador y check-ins** (#43):
  - recomendación de módulos publicados;
  - clasificador de principio TBRI (macro-F1 0,781);
  - check-ins de 1 clic con idempotencia.

### Monitoreo y escalamiento (S8–S10)

- **Tablero del equipo facilitador** (#44): métricas RC-19, RC-20, RC-21 y RC-22, supresión k=5 y gráficas SVG accesibles con tabla.
- **Detector de riesgo v2** (#45): recall en prueba de 0,28 a 1,00; la señal al facilitador lleva solo la categoría.
- **Instrumentos y sentimiento** (#46): motor de instrumentos (SUS, NPS, UES-SF, WAI-SR, chatbot) y sentimiento del micro-feedback, solo como agregados.

### Práctica y comunidad (S11–S13, detrás de banderas)

- **Simulador de role-play** (#47): guionizado, con 6 escenarios y rúbrica TBRI (ADR-011).
- **Gimnasio relacional** (#48): banco de ítems corregido en el servidor e insignias SVG.
- **Muro y boosters** (#49): muro con pre-moderación y avatares no enlazables; aterrizaje de boosters con medición de clics (RC-19.4).

### Endurecimiento, validación y cierre (S14–S16)

- **Evaluación final de IA** frente al Avance 3, con proyección de embeddings (#50).
- **Prueba de usabilidad:** guion y análisis SUS.
- **Cierre:** manuales, borradores de los capítulos de la tesis, guion del video y lista de publicación.

### Pendiente antes de publicar la 1.0.0

Ver [docs/cierre/publicacion-v1.md](docs/cierre/publicacion-v1.md).
