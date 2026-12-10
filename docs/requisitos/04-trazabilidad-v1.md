# 04. Trazabilidad de requisitos frente a `main` (auditoría para la v1.0.0)

- **Corte:** 2026-12-02, `main` `683aecd` (tras #53 y #54). PR abiertos de Julián: #55 (borrador, contra `main`) y #56–#58 (borradores apilados).
- **Para qué:** decir con evidencia qué requisito de la investigadora ([01](01-requisitos-cliente.md)) está cumplido, cuál está construido pero apagado o a medias, y qué falta, antes de etiquetar la v1.0.0 ([lista de publicación](../cierre/publicacion-v1.md)).
- **Regla:** no se marca nada como cumplido si fuera de las pruebas no funciona. Las cifras son las ya medidas; lo no medido se dice.

**Leyenda:**
- ✅ cumplido en `main` y usable en desarrollo;
- 🟠 construido en `main` pero apagado o inalcanzable fuera de las pruebas hasta un control o pieza pendiente;
- 🟡 depende de un insumo de la investigadora;
- ⏳ falta construirlo (con el PR que lo trae, si existe).

## 1. Contenidos de la web

| ID | Requisito | Estado | Qué hay | Qué falta | Quién |
|---|---|---|---|---|---|
| RC-01 | Servicio y marco TBRI con video | ✅ · 🟡 | Páginas públicas `/` y `/marco-tbri`; hueco accesible para el video | El video (SUP-08) | Investigadora |
| RC-02 | Registro y caracterización mínima | ✅ registro · 🟠 caracterización | Registro, verificación y caracterización multipaso desde YAML | Inscripción del participante: sin ella `/me/onboarding` da 404 fuera de las pruebas ([propuesta](../seguridad/inscripcion-participantes.md), #55); preguntas finales (SUP-05) | Julián · investigadora |
| RC-03 | Consentimiento digital y políticas | ✅ · 🟡 | Consentimiento por finalidad y versión, revocable | Texto aprobado (SUP-17); hoy lleva la etiqueta BORRADOR | Investigadora |
| RC-04 | Transparencia: la IA complementa | ✅ | `/transparencia-ia` y aviso fijo en el chat | — | — |
| RC-05 | Biblioteca de micro-módulos por principio | ✅ · 🟡 | Biblioteca por principio; 3 módulos de ejemplo; lo no publicado da 404 | Flujo editorial RF-17 (#56); módulos reales | Julián · investigadora |
| RC-06 | Formatos y alt-text | ✅ | Cinco formatos; alt-text con visión y revisión humana | Subidas seguras y CSP de video (#56) | Julián |
| RC-07 | Chat integrado | 🟠 | Chat con historial con TTL (ADR-010), `AssistantTurn` sin texto | Controles de S6 (#56) y escalamiento de S9 (#58); hasta entonces 503 y bloqueado en staging/producción | Julián |
| RC-08 | IA acotada que recomienda de la biblioteca | 🟠 | Recomendador que solo propone módulos publicados | Depende de RC-07 | Julián |
| RC-09 | Citas que enrutan al módulo | 🟠 | `[Fuente N]` enlazadas a `/biblioteca/modulo/<slug>` | Depende de RC-07; Ragas sin re-medir (clave y corpus) | Mariana · investigadora |
| RC-10 | Micro-consultas periódicas | 🟠 | Interfaz de check-in de 1 clic, oculta | API `POST /api/v1/checkins` y programación (#57) | Julián |
| RC-11 | Escala de 1 clic de ánimo/estrés | 🟠 | Igual que RC-10 (escala 1–5, SUP-03) | Igual que RC-10 | Julián |
| RC-12 | Registro de práctica en el hogar | 🟠 | Igual que RC-10 | Igual que RC-10 | Julián |
| RC-13 | WhatsApp con enlaces que devuelven al módulo | 🟠 · ⏳ | Aterrizaje `/b/<token>` con medición de clic, sin token en el Referer | Enlaces HMAC, opt-in por canal; **el envío por WhatsApp no está construido** (SUP-09) | Julián · investigadora |
| RC-14 | Panel del equipo facilitador | 🟠 | Tablero con métricas, supresión k = 5 y gráficas accesibles, con fuente sintética | Autorización por rol/cohorte/asignación y auditoría (#57); decisión D3 | Julián · ambos |
| RC-15 | Escalamiento humano por riesgo, estrés o inactividad | 🟠 | Detector de riesgo v2 (recall 1,000 en el conjunto de prueba pequeño del equipo) | `SafetySignal` y cola atendida (#58); protocolo firmado (SUP-18) | Julián · investigadora |
| RC-16 | Simulador de role-play | 🟠 · 🟡 | Simulador guionizado, 6 escenarios, rúbrica (ADR-011) | Red-team, memoria y atomicidad; revisión de escenarios (SUP-12) | Julián · investigadora |
| RC-17 | Gimnasio relacional e insignias | 🟠 | Banco de ítems, corrección en el servidor, insignias SVG y plantillas | Rutas/API y motor de retos diarios | Julián |
| RC-18 | Muro con anonimato y moderación | 🟠 · 🟡 | Feed de solo lectura con avatares anónimos | API, pre-moderación, reportes y rate limit; reglas (SUP-11) | Julián · investigadora |

## 2. Variables del tablero

| ID | Variable | Estado | Nota |
|---|---|---|---|
| RC-19.1 | Respuesta a check-ins | 🟠 | Fórmula lista; sin datos hasta la API de check-ins |
| RC-19.2 | Frecuencia e inicios de sesión | 🟠 | Fórmula lista; telemetría de Julián (#57) |
| RC-19.3 | Completitud de micro-intervenciones | ✅ | `POST /modules/<slug>/completion` |
| RC-19.4 | Interacción con boosters | 🟠 | Clic medido en el aterrizaje; falta el envío |
| RC-20.1 | Asistencia sincrónica | ⏳ | Registro del facilitador (SUP-07, S8 de Julián) |
| RC-20.2 | Retención longitudinal | ✅ | Calculada solo con semanas completas |
| RC-21.1–21.4, 21.6 | SUS, chatbot, UES-SF, WAI-SR, NPS | 🟠 · 🟡 | Motor de instrumentos y cuestionario accesible; falta guardado y programación (#58) y los textos con licencia (SUP-01, SUP-10) |
| RC-21.5 | Sentimiento del micro-feedback | 🟠 | Implementado; **sin cifra válida** hasta tener una muestra real etiquetada |
| RC-22.1 | Volumen por principio | ✅ · 🟡 | Clasificador con macro-F1 0,781 (meta 0,80, no alcanzada); faltan etiquetas de la investigadora |
| RC-22.2 | Tasa de escalamiento | 🟠 | Depende de `SafetySignal` (#58) |
| RC-22.3 | Autonomía de la IA | 🟠 | Estados de turno guardados; depende de RC-07 |
| RC-23 | Adherencia ↔ resultados | ⏳ · 🟡 | Export seudonimizado (#58); instrumentos de resultados sin nombrar (SUP-01) |

## 3. Resumen

- **Cumplidos en `main`:** RC-01, RC-03, RC-04, RC-05, RC-06 (con sus insumos pendientes), RC-19.3 y RC-20.2.
- **Construidos y apagados a la espera de controles de seguridad:** la mayoría (RC-07 a RC-18, RC-19 a RC-22). Es lo esperado por ADR-008: la parte de interfaz e IA va primero y cada pieza se activa cuando su control está fusionado.
- **Sin construir:** envío por WhatsApp (RC-13), asistencia sincrónica (RC-20.1) y export (RC-23).

## 4. Veredicto para la v1.0.0

**Todavía no se puede etiquetar la v1.0.0** según su propia [lista](../cierre/publicacion-v1.md): siguen abiertos los controles de seguridad de Julián (#55–#58 y S11–S16), `PENDIENTES_DE_CONTROLES` tiene cinco entradas, la prueba de usabilidad no se ha aplicado, las demos 1–4 no se han presentado (guiones y plantillas de acta listos) y los textos de la investigadora siguen en borrador.

Lo que sí puede publicarse con honestidad es una **versión preliminar** que congele la base integrada (todo S1–S16 de Mariana y S1–S4 de Julián, solo datos sintéticos, piezas de fase 4 apagadas). Ver §5.

## 5. Mejoras detectadas en esta auditoría

| # | Mejora | Prioridad | Responsable |
|---|---|---|---|
| M1 | Fusionar la inscripción (#55) antes que todo lo demás: desbloquea caracterización, catálogo y check-ins fuera de las pruebas | Alta | Julián (revisa Mariana) |
| M2 | Desapilar #56–#58 contra `main` uno a uno, como se acordó tras #53 | Alta | Julián |
| M3 | Decidir D1–D8 de la inscripción, sobre todo D3 (facilitador por cohorte o por participante) | Alta | Ambos |
| M4 | Marcar `mypy`, `e2e` y `docker` como checks obligatorios en el ruleset de `main` (hoy son 5 de 8) | Media | Mariana (Settings) |
| M5 | Subir el clasificador de principio a macro-F1 ≥ 0,80 con las etiquetas de la investigadora | Media | Mariana |
| M6 | Re-medir Ragas cuando estén la clave y el corpus aprobado | Media | Mariana |
| M7 | Rotar las claves del Avance 3 | Media | Dueñas de las cuentas |
| M8 | Borrar las ramas de #37 y #39–#52 tras la v1.0.0 | Baja | Ambos |
