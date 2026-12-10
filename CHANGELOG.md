# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versionado: [SemVer](https://semver.org/lang/es/).

## [Sin publicar]

### Integración S4–S16 en revisión

- S4 transversal (#55). Inscripción, retiro, traslado, asignaciones, historial de pertenencia, revocación y rol operador (0008).
- S5–S6 (#56). Flujo editorial con revisión independiente, publicación inmutable y archivos privados (0009), más límites compartidos, salida acotada e historial redactado del asistente.
- S7–S8 (#57). Check-ins y telemetría generada por el servidor (0010), alcance del equipo, asistencia y publicación agregada con supresión complementaria (0011).
- S9–S10 (#58). Cola y seguimiento de señales (0012), instrumentos versionados y exportación seudonimizada revocable (0013), revisión interna y ZAP Baseline pasivo en CI.
- S11–S15 (#64). Simulador atómico (0014), gimnasio (0015), boosters firmados en canal simulado (0016) y muro con premoderación (0017). Segunda revisión interna, SBOM CycloneDX, respaldo cifrado verificado y preparación local de Railway.
- S16 (#64). Capítulo de seguridad y privacidad, documentación de arquitectura y operación, permisos, diccionario, manuales y condiciones de publicación.
- Alcance. Uso sintético y guardas vigentes. Las cifras y dependencias de cada borrador están en el [estado del plan](docs/plan/estado.md).

- RF-13. Solicitudes voluntarias de apoyo con datos mínimos, consentimiento, idempotencia, asignación individual, auditoría y seguimiento en la demostración sintética. Alembic 0022.

- 0018 acota y audita la resolución de cuentas y cambios de alcance. 0019 alinea la ventana de inactividad. 0020 registra y permite remitir solicitudes RF-20. 0021 guarda la programación del booster sintético.
- Copia conjunta y restauración verificable de PostgreSQL y archivos. Demo integral sin proveedores externos. [Evidencia](docs/cierre/integracion-final.md).

- Línea base tras #53 y propuesta de inscripción de participantes (#54).
- Auditoría de trazabilidad de requisitos frente a `main` ([04-trazabilidad-v1](docs/requisitos/04-trazabilidad-v1.md)).

## [0.9.0] — 2026-12-02 — versión preliminar

**Corte preliminar documentado en #59.** congela la base integrada (S1–S16 de Mariana y S1–S4 de Julián), solo con datos sintéticos. El asistente, el tablero, el simulador, el muro y el booster están construidos pero no arrancan en staging ni producción hasta tener sus controles de seguridad. Qué requisito está cumplido, apagado o pendiente: [trazabilidad](docs/requisitos/04-trazabilidad-v1.md). Qué falta para la 1.0.0: [lista de publicación](docs/cierre/publicacion-v1.md).

Recoge las semanas 1 a 16 del [plan](docs/plan/plan-de-trabajo.md). El estado de cada pieza está en [docs/plan/estado.md](docs/plan/estado.md).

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
  - interfaz de check-in de 1 clic con `Idempotency-Key`; la API de check-ins (S7, Julián) está pendiente y la interfaz no aparece sin ella.

### Monitoreo y escalamiento (S8–S10)

- **Tablero del equipo facilitador** (#44): métricas RC-19, RC-20, RC-21 y RC-22, supresión k=5 por celda y gráficas SVG accesibles con tabla. Solo con fuente sintética; la autorización por rol y cohorte y la supresión complementaria son de S8 (Julián).
- **Detector de riesgo v2** (#45): recall de 0,28 a 1,00 en 30 casos de prueba sintéticos escritos por el equipo; la señal al facilitador lleva solo la categoría (su cola, `SafetySignal`, es de S9).
- **Instrumentos y sentimiento** (#46): motor de instrumentos (SUS, NPS, UES-SF, WAI-SR, chatbot) y sentimiento del micro-feedback, solo como agregados.

### Práctica y comunidad (S11–S13, detrás de banderas)

- **Simulador de role-play** (#47): guionizado, con 6 escenarios y rúbrica TBRI (ADR-011).
- **Gimnasio relacional** (#48): banco de ítems, regla de corrección para el servidor (sin endpoint todavía, S12) e insignias SVG.
- **Muro y boosters** (#49): feed que solo muestra lo aprobado (de solo lectura hasta la API y la moderación de S13) y avatares no enlazables; aterrizaje de boosters con medición de clics (RC-19.4), sin enlaces firmados todavía.

### Endurecimiento, validación y cierre (S14–S16)

- **Evaluación final de IA** frente al Avance 3, con proyección de embeddings (#50).
- **Prueba de usabilidad:** guion y análisis SUS.
- **Cierre:** manuales, borradores de los capítulos de la tesis, guion del video y lista de publicación.

### Integración y estabilización (S4–S16)

- PR de integración único #53 con #37 y #39–#52 ([registro](docs/plan/integracion-s4-s16.md)).
- E2E: la fuente ya no provoca saltos de diseño (`font-display: optional` y precarga de ambos pesos).
- Prueba de usabilidad reproducible con una fixture inventada versionada.
- Asistente, tablero, simulador, muro y booster no arrancan en staging ni producción hasta tener sus controles; el servidor de demo solo acepta una base local.

### Correcciones de la auditoría (#60–#63)

- Tablero: la línea de adherencia se corta en las semanas ocultas por k=5, en lugar de unir puntos no contiguos (#60).
- Documentación: arquitectura implementada al corte de S16, auditoría integral y plan de mejora (#61).
- Tablero: «hoy» se calcula en la zona del estudio (`CRIANZAPP_ZONA_HORARIA`, por defecto `America/Bogota`), no en UTC (#62).
- Despliegue: un proceso de Gunicorn con 4 hilos mientras el historial del chat viva en memoria (ADR-010, #63).

### Pendiente para la 1.0.0

Ver [docs/cierre/publicacion-v1.md](docs/cierre/publicacion-v1.md).
