# Documentación de CrianzApp

Mapa de la carpeta `docs/` según quién la lee y para qué. El estado al día de cada entrega está en [plan/estado.md](plan/estado.md).

## Por dónde empezar

| Si eres… | Lee primero |
|---|---|
| **Investigadora / jurado** | [Requisitos](requisitos/01-requisitos-cliente.md) → [Estado del plan](plan/estado.md) → [Auditoría integral](auditoria/auditoria-integral.md) → [Plan de mejora](plan/plan-de-mejora.md) |
| **Persona que desarrolla** | [Cómo empezar](arquitectura/06-como-empezar.md) → [Arquitectura implementada](arquitectura/08-arquitectura-implementada.md) → [ADR](arquitectura/adr/) |
| **Facilitador/a o cuidador/a** | [Manual del facilitador](manuales/facilitador.md) · [Manual del cuidador](manuales/cuidador.md) |
| **Revisión de seguridad** | [Modelo de amenazas](seguridad/modelo-amenazas.md) → [Matriz de permisos](seguridad/matriz-permisos.md) → [Permisos en BD](seguridad/permisos-bd.md) |

## Carpetas

| Carpeta | Contenido | Dueña/o principal |
|---|---|---|
| [requisitos/](requisitos/) | Lo que pidió la investigadora, supuestos (SUP-xx) y comunicado | Ambos |
| [plan/](plan/) | Plan de 16 semanas, [plan de mejora y versiones](plan/plan-de-mejora.md), estado, integración S4–S16, inventario de Julián, migración del chatbot | Ambos |
| [arquitectura/](arquitectura/) | Diseño base, especificación funcional (RF-xx), arquitectura objetivo e **implementada**, OpenAPI y [ADR-001 a 011](arquitectura/adr/) | Ambos |
| [auditoria/](auditoria/) | Auditoría integral del código, del producto y de la estrategia de adherencia | Mariana |
| [seguridad/](seguridad/) | Amenazas, autenticación, permisos, auditoría, secretos, proxies, enlaces firmados, inscripción | Julián |
| [datos/](datos/) | Diccionario de datos, datos sintéticos y métricas de adherencia | Ambos |
| [ia/](ia/) | Asistente, evaluación (línea base, final), clasificador, detector de riesgo, sentimiento, recomendación, simulador, alt-text, gobernanza del corpus | Mariana |
| [dashboard/](dashboard/) | Variables del tablero (RC-19 a RC-22) y reglas de supresión | Mariana |
| [instrumentos/](instrumentos/) | Motor de escalas (SUS, NPS, UES-SF, WAI-SR, chatbot) | Mariana |
| [contenido/](contenido/) | Guía editorial y escenarios del simulador para revisión | Mariana |
| [funcionalidades/](funcionalidades/) | Gimnasio, muro y boosters | Mariana |
| [diseno/](diseno/) | Sistema de diseño, contraste, plantillas y wireframes | Mariana |
| [validacion/](validacion/) | Prueba de usabilidad (guion, consentimiento, análisis SUS) | Mariana |
| [demos/](demos/) · [actas/](actas/) | Guiones de las demos 1–4 y sus actas | Ambos |
| [manuales/](manuales/) | Manuales de uso | Mariana |
| [tesis/](tesis/) · [cierre/](cierre/) | Capítulos, lista de publicación, video y retrospectiva | Ambos |

## Convenciones

- **Idioma:** español neutro con tuteo; los identificadores de código, en inglés o español según el módulo.
- **IDs estables:** `RC-xx` (requisito de la investigadora), `RF-xx` (requisito funcional), `SUP-xx` (supuesto), `ADR-xxx` (decisión), `D1–D8` (decisiones de inscripción).
- **Diagramas:** Mermaid dentro del Markdown, para que GitHub los dibuje y se revisen en el mismo PR que el código.
- **Cifras:** solo las medidas. Lo que no se ha medido dice «pendiente» y por qué.
- **Mantenimiento:** el PR que cambia una ruta, una tabla, un módulo o una decisión actualiza el documento correspondiente en el mismo PR.
