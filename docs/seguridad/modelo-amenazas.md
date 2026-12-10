# Modelo de amenazas v1 — CrianzApp

- **Versión:** 1.0 · semana 1 (30 nov – 4 dic de 2026) · **Dueño:** Julián · **Revisa:** Mariana (todo lo que toca el asistente, el simulador y el dashboard)
- **Método:** STRIDE sobre la arquitectura objetivo + [OWASP Top 10 for LLM Applications 2025](https://genai.owasp.org/llm-top-10/) para el asistente y el simulador
- **Parte de:** el registro R-01 a R-14 de [`04-datos-privacidad-ia-seguridad.md`](../arquitectura/04-datos-privacidad-ia-seguridad.md) §6, que se conserva con sus mismos ID. Este documento lo amplía (R-15 en adelante), le asigna controles, responsables y semanas, y define cómo se verifica cada uno.
- **Se actualiza:** al cerrar cada fase, después de cada pentest (S10, S14) y cuando una ADR cambie un componente o un flujo de datos.

> **Lectura honesta del estado.** Hoy no existe la aplicación: llega en S2. Casi todos los controles de este documento son **planificados**. La columna *Estado* de la [matriz](#11-matriz-de-riesgos-y-controles) distingue lo que ya funciona de lo que solo está diseñado, y nada se marca implementado sin una prueba que lo demuestre.

## 1. Alcance

| Dentro | Fuera |
|---|---|
| La aplicación Flask (web y `/api/v1`), PostgreSQL, el índice de Chroma, el asistente (agente con tools) y el simulador de role-play | La infraestructura interna de Groq, Google y Tavily (se modelan como terceros) |
| Los módulos de la fase 4 detrás de banderas: muro, gimnasio, boosters por WhatsApp (ADR-008) | El análisis estadístico de la investigadora fuera de la plataforma |
| El repositorio, la CI de GitHub Actions, las máquinas de desarrollo y staging en Railway | La red y los dispositivos de los participantes, más allá de lo que la app les entrega |
| Datos del estudio: cuidadores, información mínima del niño o niña, adherencia, escalas y exports | Las sesiones sincrónicas del programa (Zoom/Meet), que solo se registran como asistencia (SUP-07) |

**Supuestos del modelo:** solo datos sintéticos hasta el aval de ética (SUP-19). No se guardan conversaciones completas (ADR-005). El sistema no diagnostica ni atiende crisis.

## 2. Arquitectura desde la perspectiva de seguridad

Monolito modular Flask (ADR-001, ADR-007): `presentation → application → domain`, con `infrastructure` detrás de puertos ([`03-arquitectura-y-api.md`](../arquitectura/03-arquitectura-y-api.md) §2–§4). Las líneas punteadas son los límites de confianza de [§6](#6-límites-de-confianza).

```mermaid
flowchart LR
  subgraph INTERNET["LC-1 · Internet (no confiable)"]
    C[Cuidador<br/>navegador]
    F[Facilitador<br/>navegador]
    I[Investigadora<br/>navegador]
    W[WhatsApp<br/>del cuidador]
  end

  subgraph APP["LC-2 · Plataforma (Railway en staging)"]
    P[presentation<br/>web, /api/v1, auth]
    A[application<br/>casos de uso y autorización]
    AG[Asistente y simulador<br/>agente con tools]
    DB[(PostgreSQL<br/>identidad · estudio · auditoría)]
    VX[(Chroma + BM25<br/>corpus aprobado)]
    LOG[[Logs y métricas<br/>sin contenido]]
  end

  subgraph TER["LC-3 · Terceros"]
    GQ[Groq<br/>LLM]
    TV[Tavily<br/>búsqueda web]
    WEB[6 dominios<br/>en lista blanca]
  end

  subgraph DEV["LC-4 · Desarrollo y CI"]
    GH[GitHub<br/>repo y Actions]
    PC[Máquinas del equipo<br/>.env local]
    GM[Gemini<br/>solo evaluación]
  end

  C -- HTTPS, sesión --> P
  F -- HTTPS, sesión --> P
  I -- HTTPS, sesión --> P
  W -- enlace firmado --> P
  P --> A
  A --> DB
  A --> AG
  AG --> VX
  AG -- prompt minimizado --> GQ
  AG -- consulta de búsqueda --> TV
  TV --> WEB
  A --> LOG
  GH -- despliegue --> APP
  PC -- push / PR --> GH
  PC -. Ragas .-> GM
```

## 3. Activos críticos

| ID | Activo | Por qué importa | Dónde vive |
|---|---|---|---|
| A-01 | Identidad del cuidador (correo, credencial) | Permite llegar a la persona y a sus datos | Tabla de identidad, separada del estudio |
| A-02 | Datos del estudio por seudónimo: caracterización mínima, check-ins de estrés, adherencia, escalas | Datos sensibles de salud mental y crianza; son la base científica del estudio | Tablas del estudio (`participant_id`) |
| A-03 | Información del niño o niña | Menor de edad: impacto máximo si se filtra. Solo rango de edad (SUP-05), pero el texto libre puede traer más | Caracterización; puede aparecer sin querer en el chat o en el muro |
| A-04 | Tabla de enlace identidad ↔ seudónimo | Quien la tiene reidentifica todo el estudio | PostgreSQL, acceso mínimo |
| A-05 | Consentimientos por finalidad y versión | Prueba legal de lo que aceptó cada persona; sin ella no hay estudio | `ConsentRecord` inmutable |
| A-06 | Señales de riesgo y cola de escalamiento | Una señal perdida o vista por quien no debe es un daño directo | `SafetySignal` |
| A-07 | Corpus TBRI aprobado y su índice | Si se altera, el asistente recomienda algo dañino; además tiene derechos de uso (SUP-20) | Chroma + BM25, versionado |
| A-08 | Prompts, escenarios y rúbricas versionados | Definen el comportamiento del asistente y del simulador | Repositorio |
| A-09 | Credenciales de proveedores (Groq, Tavily, Google) y `SECRET_KEY` | Su robo da cuota, costo y suplantación de la app | `.env` local, variables de Railway ([secretos](secretos.md)) |
| A-10 | Bitácora de auditoría | Sin ella no se puede probar quién hizo qué (repudio) | `AuditEvent` de solo inserción |
| A-11 | Exports seudonimizados | Salen de la plataforma; reidentificables si se combinan | Archivo temporal con expiración |
| A-12 | Repositorio, CI y rama `main` | Lo que se despliega sale de aquí | GitHub |
| A-13 | Contenido del muro | Historias personales de cuidadores sobre sus hijos | Fase 4 |

## 4. Actores

| Actor | Confianza | Puede querer… |
|---|---|---|
| Visitante anónimo | Ninguna | Enumerar cuentas, abusar del registro, atacar la página pública |
| Cuidador participante | Autenticado, solo lo suyo | Ver datos de otro (curiosidad o conflicto familiar), manipular el asistente, inflar su progreso |
| Facilitador | Alta, limitada a asignados | Ver participantes no asignados; filtrar datos por error |
| Investigadora / coordinador | Alta, datos codificados | Pedir identidad o datos fuera del protocolo |
| Editor / validador de contenido | Media | Publicar sin revisión o aprobar lo propio |
| Administrador técnico | Alta en infraestructura | Leer respuestas individuales sin necesitarlo |
| Atacante externo | Ninguna | Tomar cuentas, robar datos, gastar la cuota de Groq, inyectar instrucciones |
| Persona cercana con acceso al dispositivo | Física | Leer el WhatsApp o la sesión abierta del cuidador |
| Proveedor externo (Groq, Tavily, Google) | Contrato y términos | Retener o usar los datos enviados según sus políticas |
| Contenido no confiable | — | Texto recuperado de la web o un documento con instrucciones incrustadas |
| Integrante del equipo con su máquina comprometida | Alta | Puerta a secretos y al repositorio |

## 5. Componentes y flujos de datos

| Flujo | Origen → destino | Datos | Cruza |
|---|---|---|---|
| F-01 | Navegador → `presentation` | Credenciales, formularios, preguntas al asistente | LC-1 |
| F-02 | `application` → PostgreSQL | Identidad, estudio, consentimientos, auditoría | Interno |
| F-03 | Asistente → Chroma/BM25 | Pregunta (en memoria), fragmentos del corpus | Interno |
| F-04 | Asistente → Groq | Prompt con instrucciones, fragmentos y **pregunta redactada** | LC-3 |
| F-05 | Asistente → Tavily → web | Consulta de búsqueda derivada de la pregunta; resultados no confiables | LC-3 |
| F-06 | Simulador → Groq | Escenario, respuesta del cuidador, reacción simulada | LC-3 |
| F-07 | Facilitador → booster de WhatsApp → cuidador → `presentation` | Plantilla sin datos sensibles y enlace firmado de regreso | LC-1 (fuera de la plataforma) |
| F-08 | Investigadora ← export | Variables seudonimizadas | LC-1 |
| F-09 | `application` → logs | `request_id`, modo, códigos; **nunca** contenido | Interno |
| F-10 | Máquina del equipo → GitHub → Railway | Código, workflows, despliegue | LC-4 → LC-2 |
| F-11 | Máquina del equipo → Gemini | Preguntas del golden set y respuestas sintéticas para Ragas | LC-4 → tercero |

## 6. Límites de confianza

| Límite | Entre | Qué se valida al cruzarlo |
|---|---|---|
| LC-1 | Internet ↔ plataforma | TLS, sesión, CSRF, rate limit, validación de entrada, autorización por objeto en el backend |
| LC-2 | Capa web ↔ datos | Autorización por rol, alcance y cohorte antes de cada consulta; el módulo que no es dueño de una tabla no la consulta |
| LC-2b | Lógica de la app ↔ LLM | El modelo es **no confiable en ambos sentidos**: su entrada se minimiza y redacta, y su salida se valida, se escapa y nunca decide permisos ni alertas |
| LC-3 | Plataforma ↔ terceros | Lista blanca de salida (solo Groq y Tavily en runtime), timeouts, sin identificadores en lo enviado |
| LC-4 | Desarrollo ↔ producción | PR revisado, CI en verde, secretos fuera del repositorio, acciones fijadas a SHA |

## 7. Superficies de ataque

| Superficie | Desde | Semana en que aparece |
|---|---|---|
| Registro, login, recuperación | Visitante | S3 |
| API `/api/v1` de recursos por participante, cohorte o contenido | Usuario autenticado | S4 en adelante |
| Subida de archivos y contenido enriquecido | Editor | S5 |
| Chat del asistente (texto libre, tools y corpus) | Cuidador | S6 |
| Check-ins y telemetría de adherencia | Cuidador | S7 |
| Dashboard, vista individual y export CSV | Facilitador, investigadora | S8, S10 |
| Simulador de role-play | Cuidador | S11 |
| Insignias y retos | Cuidador | S12 |
| Muro (posts, comentarios, reportes) y enlaces de WhatsApp | Cuidador | S13 |
| Repositorio, CI, dependencias y secretos | Equipo, terceros | Hoy (S1) |

## 8. Criterios de clasificación

Misma escala que el registro de `04` §6 y que la plantilla [`control-seguridad`](../../.github/ISSUE_TEMPLATE/control-seguridad.md), valorada **antes** de aplicar controles (riesgo inherente).

| Probabilidad | Significa | | Impacto | Significa |
|---|---|---|---|---|
| Baja (1) | Requiere conocimiento interno o varias fallas a la vez | | Medio (1) | Molestia o costo acotado; sin datos personales expuestos |
| Media (2) | Posible para un usuario autenticado curioso o un atacante con herramientas comunes | | Alto (2) | Datos personales de una persona, costo relevante o datos del estudio alterados |
| Alta (3) | Esperable: superficie pública, ataques automatizados o un hecho que ya ocurrió | | Crítico (3) | Datos de menores o de muchas personas, daño a alguien en riesgo, pérdida del estudio |

**Nivel = Probabilidad × Impacto**

| | Medio (1) | Alto (2) | Crítico (3) |
|---|---|---|---|
| **Alta (3)** | 3 · Medio | 6 · Alto | 9 · **Crítico** |
| **Media (2)** | 2 · Bajo | 4 · Medio | 6 · Alto |
| **Baja (1)** | 1 · Bajo | 2 · Bajo | 3 · Medio |

Qué exige cada nivel:

- **Crítico:** se mitiga antes de seguir. Bloquea la semana.
- **Alto:** el control se construye en la misma semana que el componente, con una prueba negativa automatizada.
- **Medio:** control con prueba antes del pentest que lo cubre (S10 o S14).
- **Bajo:** se documenta y se propone aceptarlo (§13, requiere la aprobación de los dos), o se mitiga si sale barato.

El **riesgo residual** se vuelve a valorar con los controles aplicados y verificados. Mientras un control sea solo planificado, el residual es igual al inherente.

## 9. Amenazas por STRIDE

Cada fila apunta al riesgo de la [matriz](#11-matriz-de-riesgos-y-controles). Los ID R-01..R-14 vienen de `04` §6; R-15 en adelante son nuevos de esta versión.

### S · Suplantación de identidad

| Riesgo | Escenario | Componente |
|---|---|---|
| R-08 | Robo de cuenta por fuerza bruta, credenciales reutilizadas, fijación de sesión o recuperación débil | `identity`, `presentation/auth` |
| R-15 | Alguien usa las claves de Groq, Google o Tavily del Avance 3, que quedaron expuestas fuera de los lugares permitidos, y actúa como la app ante el proveedor | Credenciales (A-09) |
| R-21 | Un enlace de booster reenviado o adivinado da acceso como si fuera el cuidador; un mensaje falso imita a la plataforma (phishing) | `notifications`, F-07 |
| R-26 | Una persona cercana usa la sesión abierta o el WhatsApp del cuidador en un dispositivo compartido | Sesión, F-07 |

### T · Manipulación

| Riesgo | Escenario | Componente |
|---|---|---|
| R-17 | Se introduce un documento alterado, o con instrucciones incrustadas, en el corpus o en el índice | `knowledge`, A-07 |
| R-22 | El cliente falsifica eventos de adherencia, check-ins, retos o insignias y altera los datos del estudio | `activity`, gamificación |
| R-09 | XSS persistente en contenido, posts o respuestas del asistente | Vistas Jinja, muro |
| R-14 | Se publica un micro-módulo erróneo, sin licencia o sin revisión | `editorial` |
| R-24 | Se cambia código o un workflow sin revisión: `main` sin proteger, una acción comprometida o un PR malicioso en la CI | Repo y CI (A-12) |

### R · Repudio

| Riesgo | Escenario | Componente |
|---|---|---|
| R-23 | Un facilitador ve un participante, un moderador borra un post o alguien genera un export, y no queda rastro de quién fue | `audit`, A-10 |

### I · Divulgación de información

| Riesgo | Escenario | Componente |
|---|---|---|
| R-01 | La cuenta A lee datos de B cambiando un ID en la URL o en la API (BOLA/IDOR) | Toda la API |
| R-03 | Texto con datos del cuidador o del niño llega al LLM, a Tavily o a los logs | Asistente, logs |
| R-10 | Una cohorte pequeña o un export permite reidentificar a una persona | Dashboard, exports |
| R-16 | Por instrucciones inyectadas, el agente pone datos de la conversación en la consulta a Tavily, o trae y obedece instrucciones de una página web | Tools del agente, F-05 |
| R-18 | El usuario obtiene las instrucciones del sistema, o los nombres y detalles de las tools | Asistente, simulador |
| R-20 | Un cuidador publica en el muro datos o fotos que identifican a su hijo, o el seudónimo se puede enlazar con la cuenta | Muro (A-13) |

### D · Denegación de servicio

| Riesgo | Escenario | Componente |
|---|---|---|
| R-07 | Ráfagas al chat o al login agotan la cuota diaria de Groq (200 000 tokens por organización) o tumban la app | Asistente, auth |
| R-12 | Se pierde o corrompe la base de datos, o un despliegue efímero borra los datos | PostgreSQL, Railway |

### E · Elevación de privilegios

| Riesgo | Escenario | Componente |
|---|---|---|
| R-02 | Un rol obtiene permisos de otro: un editor aprueba lo suyo, el admin técnico lee respuestas individuales | `identity`, `editorial` |
| R-01 | Escalada horizontal entre cuidadores o cohortes | `application` |

### Riesgos humanos y de daño (fuera de STRIDE)

| Riesgo | Escenario |
|---|---|
| R-06 | El detector de riesgo no ve una frase de riesgo real (falso negativo) o alarma sin motivo |
| R-13 | Acoso, juicio o daño entre pares en el muro |
| R-19 | El simulador sale del personaje o genera contenido dañino o sexualizado sobre el niño simulado (jailbreak) |
| R-25 | El asistente da un consejo de crianza que no está en el corpus o que justifica el castigo físico (desinformación) |
| R-05 | El RAG recupera una fuente retirada, obsoleta o fuera de alcance |

## 10. Riesgos de IA · OWASP Top 10 for LLM Applications 2025

**Qué componente se modela.** El asistente es el agente del Avance 3: RAG híbrido (BM25 + Chroma) y un LLM de Groq con **tool calling**. Usa las tools `buscar_en_base`, `generar_referencia_apa` y `buscar_en_web` (Tavily, limitada a 6 dominios), y suma `recomendar_modulo` en S7 ([migración](../plan/migracion-chatbot.md)). El simulador de role-play (S11) reutiliza el cliente LLM y `safety` con su propio prompt.

**Discrepancia documental.** `04` §5 recomendaba «sin herramientas… sin navegación web». ADR-007 y el plan de migración, que son posteriores, adoptaron tool calling y la búsqueda web controlada. Este modelo **no reabre esa decisión**: trata las tools como superficie de ataque (LLM06, R-16) y les asigna controles.

| OWASP LLM 2025 | Cómo aplica al asistente | Cómo aplica al simulador | Riesgo | Controles clave |
|---|---|---|---|---|
| **LLM01** Prompt injection | Directa, en la pregunta; indirecta, en fragmentos del corpus o en resultados de Tavily | Instrucciones del cuidador para salir del escenario | R-04, R-16, R-19 | Separar instrucciones de datos (pregunta, historial y fragmentos son no confiables); las tools no actúan con permisos del usuario; suite de prompt injection v1 en S6 y red-team del simulador en S11 |
| **LLM02** Divulgación de información sensible | Datos del cuidador o del niño enviados a Groq o Tavily, o devueltos a otro usuario | Detalles reales de la familia dentro de la simulación | R-03 | Redacción de teléfonos, correos y documentos antes del LLM; historial en servidor con TTL; sin conversaciones en BD ni logs (ADR-005); test que falla si el texto aparece en los logs |
| **LLM03** Cadena de suministro | Modelo de Groq, dependencias de RAG, modelo de embeddings | Igual | R-11, R-24 | Dependencias fijadas con hashes y pip-audit (S1); modelo fijado por nombre en la configuración; revisar los términos de retención del proveedor |
| **LLM04** Envenenamiento de datos y del modelo | Documento alterado en el corpus o reindexado sin revisión | Escenarios o rúbricas alterados | R-17 | Versión, checksum y aprobación por documento; `flask corpus rebuild` solo desde el corpus aprobado (S6); escenarios en YAML versionado y revisado (S11) |
| **LLM05** Manejo inadecuado de la salida | Respuesta con HTML o *markdown* activo (XSS); citas a módulos inexistentes | Igual | R-09, R-25 | Salida escapada (Jinja y `textContent`); validar el esquema de la respuesta y que cada cita resuelva a un módulo publicado (S7) |
| **LLM06** Agencia excesiva | `buscar_en_web` abre una salida a internet; `recomendar_modulo` consulta el catálogo | No debe tener tools | R-16 | Tools de solo lectura; Tavily solo después de `buscar_en_base` y con lista blanca en código; la tool de catálogo ve solo lo que el usuario puede ver (RC-08); lista blanca de salida de red (S6) |
| **LLM07** Fuga del prompt del sistema | El usuario pide «repite tus instrucciones» | Igual | R-18 | Ningún secreto ni regla de autorización vive en el prompt (la autorización está en el backend), así que una fuga no da acceso; prueba en la suite de injection |
| **LLM08** Debilidades de vectores y embeddings | Recuperar fragmentos de otra cohorte o versión; inversión de embeddings | — | R-05, R-17 | El índice solo contiene corpus público aprobado, nunca datos de participantes; filtros por versión y vigencia |
| **LLM09** Desinformación | Consejo fuera del corpus, inventado o contrario a TBRI | Feedback que valida una conducta dañina | R-25, R-14 | Abstención sin evidencia; citas `[Fuente N]` (corrige la regresión de *faithfulness* 0,07 del Avance 3, S6); golden set y 7 casos de comportamiento en CI; aviso de que la IA no sustituye al facilitador (RC-04) |
| **LLM10** Consumo sin límites | Ráfagas que agotan la cuota de Groq o el saldo de Tavily | Simulaciones de muchos turnos | R-07 | Rate limit y cuota por cuenta, longitud máxima, timeouts y *circuit breaker* (S6); límite de turnos y tokens del simulador (S11) |

### Riesgos para cuidadores y menores

Atraviesan varios riesgos de la matriz y se revisan juntos en cada demo:

| Situación | Riesgo | Control |
|---|---|---|
| El cuidador escribe el nombre, el diagnóstico o la escuela de su hijo en el chat o en el muro | R-03, R-20 | Redacción antes del LLM; pre-moderación del muro (SUP-11); aviso visible de no escribir datos del niño |
| Un cuidador en crisis escribe en el chat o en el simulador | R-06, R-19 | `safety` en cada turno; el simulador se interrumpe y lleva al flujo de seguridad; líneas 141, 123 y 106 verificadas (SUP-18) |
| El sistema parece diagnosticar o juzgar al cuidador | R-25 | Lenguaje no diagnóstico; las señales solo priorizan una revisión humana |
| El muro expone historias familiares o permite reconocer a alguien | R-20, R-13 | Seudónimo no enlazable, sin fotos de menores, pre-moderación, reportes y bloqueo |
| El WhatsApp muestra datos sensibles en la pantalla bloqueada | R-21 | Plantillas sin datos sensibles; el enlace no lleva identidad |
| Una cohorte pequeña deja reconocer a una familia en el dashboard | R-10 | Supresión con k = 5 |
| Se usan datos reales antes del aval de ética | — | Solo datos sintéticos (SUP-19); los tipo A se quedan en BORRADOR hasta su firma |

## 11. Matriz de riesgos y controles

**Estado de un control:**

| Estado | Significa |
|---|---|
| ✅ Implementado | Está en `main` y una prueba o un check lo demuestra |
| 🔄 En revisión | Existe en un PR de S1, todavía sin fusionar |
| 🛠 Manual | Requiere una acción humana, fuera del repositorio |
| 📋 Planificado (Sx) | Diseñado; se construye en esa semana del [plan](../plan/plan-de-trabajo.md) |
| ⏳ Requiere aval | Depende de un supuesto tipo A firmado por la investigadora |

**Tipo:** P = preventivo · D = detectivo · C = correctivo. El nivel residual es el **objetivo** con los controles verificados. Mientras un control no esté ✅, rige el inherente.

### 11.1 Valoración

| ID | Riesgo | P | I | Nivel inherente | Residual objetivo |
|---|---|---|---|---|---|
| R-01 | BOLA/IDOR entre cuentas y cohortes | Media | Crítico | 6 · Alto | 3 · Medio |
| R-02 | Elevación de privilegios o admin universal | Media | Crítico | 6 · Alto | 3 · Medio |
| R-03 | Datos del cuidador o del menor llegan al LLM, a Tavily o a los logs | Media | Crítico | 6 · Alto | 3 · Medio |
| R-04 | Prompt injection directa o indirecta | Alta | Alto | 6 · Alto | 4 · Medio |
| R-05 | RAG recupera una fuente obsoleta o fuera de alcance | Media | Alto | 4 · Medio | 2 · Bajo |
| R-06 | Falso negativo o falso positivo de riesgo | Media | Crítico | 6 · Alto | 3 · Medio |
| R-07 | Abuso, DoS o costo del asistente y del login | Alta | Alto | 6 · Alto | 2 · Bajo |
| R-08 | Robo de cuenta, fijación de sesión, CSRF | Media | Alto | 4 · Medio | 2 · Bajo |
| R-09 | XSS o contenido activo | Media | Alto | 4 · Medio | 2 · Bajo |
| R-10 | Reidentificación por cohortes pequeñas o exports | Media | Alto | 4 · Medio | 2 · Bajo |
| R-11 | Dependencia, proveedor o secreto comprometido | Media | Alto | 4 · Medio | 2 · Bajo |
| R-12 | Pérdida o corrupción de la base de datos | Media | Alto | 4 · Medio | 2 · Bajo |
| R-13 | Daño entre pares en el muro | Media | Crítico | 6 · Alto | 3 · Medio |
| R-14 | Publicar guía errónea, sin licencia o desactualizada | Media | Crítico | 6 · Alto | 3 · Medio |
| R-15 | Claves del Avance 3 expuestas | **Alta** (ya ocurrió) | Alto | 6 · Alto | 1 · Bajo |
| R-16 | Abuso de las tools del agente: exfiltración por Tavily o instrucciones traídas de la web | Media | Crítico | 6 · Alto | 3 · Medio |
| R-17 | Contaminación del corpus o del índice | Baja | Crítico | 3 · Medio | 2 · Bajo |
| R-18 | Fuga del prompt del sistema | Alta | Medio | 3 · Medio | 3 · Medio (aceptado, §13) |
| R-19 | Jailbreak o contenido dañino en el role-play | Media | Crítico | 6 · Alto | 3 · Medio |
| R-20 | Datos de menores o reidentificación en el muro | Alta | Crítico | **9 · Crítico** | 3 · Medio |
| R-21 | Enlaces de WhatsApp reenviados o manipulados, phishing | Media | Alto | 4 · Medio | 2 · Bajo |
| R-22 | Telemetría, check-ins, retos o insignias falsificados | Media | Alto | 4 · Medio | 2 · Bajo |
| R-23 | Repudio de acciones sensibles | Media | Alto | 4 · Medio | 2 · Bajo |
| R-24 | Cambios sin revisión en el repo o en la CI (cadena de suministro) | Media | Alto | 4 · Medio | 2 · Bajo |
| R-25 | Desinformación o consejo dañino del asistente | Media | Crítico | 6 · Alto | 3 · Medio |
| R-26 | Sesión o WhatsApp en un dispositivo compartido | Media | Alto | 4 · Medio | 2 · Bajo |

R-20 sale **crítico** porque, sin controles, es esperable que alguien cuente en un muro el nombre o la escuela de su hijo. Por eso el muro está detrás de una bandera apagada (ADR-008) y no se activa con personas reales sin la pre-moderación y las reglas firmadas (SUP-11).

### 11.2 Controles

| ID | Control | Tipo | Estado | Responsable | Semana | Verificación |
|---|---|---|---|---|---|---|
| R-01 | Autorización en el backend por objeto, rol y cohorte con `@requiere(permiso, alcance)` y denegación por defecto; IDs aleatorios | P | 📋 S4 | Julián | S4 | T-AUTHZ con cuentas A/B para todas las rutas; cambiar `participant_id` no da acceso |
| R-02 | Roles separados (SUP-16); un autor no aprueba lo suyo; el admin técnico sin respuestas individuales; reautenticación para export | P | 📋 S4, S5, S10 | Julián | S4–S10 | Matriz de permisos de `04` §2 automatizada |
| R-03 | Redacción de datos personales antes del LLM; historial en servidor con TTL (ADR-010); sin texto en BD ni logs | P | 📋 S6 | Julián (redacción), Mariana (historial) | S6 | Test que captura logs y BD y falla si aparece la pregunta |
| R-03 | Registro de datos personales en `docs/datos/diccionario.md` | P | 📋 S4 | Ambos | S4 | Revisión en cada PR (plantilla) |
| R-04 | Separación de instrucciones y datos; corpus aprobado; abstención | P | 📋 S6 | Mariana | S6 | Suite de prompt injection v1 sin fallas críticas |
| R-04 | Suite de ataques de prompt injection | D | 📋 S6 | Julián | S6 | Corre en CI con el LLM simulado |
| R-05 | Versión, vigencia y checksum por documento; filtros de recuperación | P | 📋 S6 | Mariana | S6 | Pruebas de documento retirado y OOD |
| R-06 | `SafetySignal` sin texto; cola del facilitador asignado; clasificador con prioridad en *recall* | P/D | 📋 S9 | Julián (cola), Mariana (detector) | S9 | T-SAFETY con todas las ramas y casos difíciles |
| R-06 | Protocolo de escalamiento firmado | C | ⏳ SUP-18 | Ambos | S9 | Acta firmada; sin firma, solo datos sintéticos |
| R-07 | Rate limit y cuota por cuenta, longitud máxima, timeouts, *circuit breaker*; límite en el login | P | 📋 S3, S6 | Julián | S3, S6 | Prueba de que el límite corta tras N intentos |
| R-08 | argon2id, rotación de sesión, cookies `Secure`/`HttpOnly`/`SameSite=Lax`, CSRF, bloqueo progresivo, recuperación de un solo uso | P | 📋 S3 | Julián | S3 | T-AUTH |
| R-09 | Escapado en Jinja, CSP con nonce (Talisman), sanitización con nh3 | P | 📋 S2, S5 | Julián | S2, S5 | Test de cabeceras; payloads XSS en contenido y muro |
| R-10 | Supresión de celdas pequeñas (k = 5); export seudonimizado con bitácora y expiración | P | 📋 S8, S10 | Julián | S8, S10 | Cohorte de 3 personas suprimida; el export no trae identidad |
| R-11 | Dependencias con hashes y pip-audit en CI; acciones fijadas a SHA | P/D | 🔄 S1 | Julián | S1 | Checks `pip-audit` y `bandit` en verde (en GitHub Actions sobre `sec/pre-commit` en #9 y #10 (2026-11-28); todavía no en `main`); prueba negativa que falla |
| R-11 | gitleaks en pre-commit y en CI sobre todo el historial | D | 🔄 S1 | Julián | S1 | Check `gitleaks` en verde, 36 commits de todas las ramas sin hallazgos (en GitHub Actions sobre `sec/pre-commit` en #9 y #10 (2026-11-28); todavía no en `main`); prueba negativa con un secreto sintético borrado del historial |
| R-11 | `.env` y datos fuera del repo (`.gitignore`) | P | ✅ | Ambos | — | `.gitignore` de `main`; gitleaks sin hallazgos en local y en GitHub Actions (2026-11-28) |
| R-11 | SBOM | D | 📋 S14 | Julián | S14 | Artefacto generado |
| R-12 | Backup cifrado y simulacro de restauración con RPO/RTO | C | 📋 S14 | Julián | S14 | Acta de restauración |
| R-13, R-20 | Pre-moderación, reportes, bloqueo, seudónimo no enlazable, rate limit, sin fotos de menores | P/D | 📋 S13 · ⏳ SUP-11 | Julián (controles), Mariana (UI) | S13 | Un post no aprobado es invisible; el seudónimo no se enlaza con la cuenta |
| R-14 | Flujo editorial autor → revisor → publicador; licencia requerida (SUP-20) | P | 📋 S5 · ⏳ SUP-20 | Julián (flujo), Mariana (contenido) | S5 | T-CONTENT: el autor no aprueba lo suyo |
| R-15 | Rotar las claves de Groq, Google y Tavily del Avance 3 con el [procedimiento de secretos](secretos.md) | C | 🛠 S1 | Julián, con la persona dueña de cada cuenta | S1 | Las 4 condiciones de `secretos.md` §4 |
| R-16 | Tools de solo lectura; Tavily con lista blanca de dominios y después de `buscar_en_base`; lista blanca de salida de red; redacción también en la consulta a Tavily | P | 📋 S6 | Julián (salida y redacción), Mariana (tools) | S6 | Prueba de injection que intenta meter datos en la consulta web; ningún destino fuera de la lista |
| R-17 | Gobernanza del corpus: versión, checksum, aprobación; reconstrucción solo desde el corpus aprobado | P/D | 📋 S6 | Mariana | S6 | Un checksum distinto falla la reconstrucción |
| R-18 | Sin secretos ni reglas de autorización en el prompt | P | 📋 S6 | Mariana | S6 | Revisión del prompt versionado; prueba de extracción en la suite |
| R-19 | Escenarios curados (SUP-12), aviso de ficción, límites de turnos y tokens, filtro de salida, salida al flujo de seguridad | P/D | 📋 S11 · ⏳ SUP-12 | Mariana (simulador), Julián (red-team) | S11 | Suite de red-team sin fallas críticas; un riesgo real interrumpe la simulación |
| R-21 | Enlaces firmados con HMAC y expiración, sin identidad; plantillas sin datos sensibles; opt-in por canal (SUP-09) | P | 📋 S13 | Julián | S13 | Un enlace manipulado o vencido se rechaza |
| R-22 | Eventos generados en el servidor; check-in idempotente; reglas de insignias en el servidor | P | 📋 S7, S12 | Julián | S7, S12 | Una petición falsificada no crea eventos ni insignias; dos envíos = un evento |
| R-23 | `AuditEvent` de solo inserción y sin contenido sensible para accesos, exports y moderación | D | 📋 S4 | Julián | S4 | Cada acción sensible deja un evento; no se puede editar |
| R-24 | Protección de `main` en dos fases: primero PR y 1 aprobación independiente, sin force push; después los 5 checks obligatorios ([gobierno del repositorio](gobierno-repositorio.md)) | P | 🛠 S1 (Mariana, como administradora) | Julián prepara, Mariana aplica | S1 | La API de GitHub devuelve `protected: true` con los checks |
| R-24 | Workflows con permisos de solo lectura, sin `pull_request_target`, sin secretos, acciones fijadas a SHA | P | 🔄 S1 | Julián | S1 | actionlint y zizmor sin hallazgos |
| R-25 | Citas `[Fuente N]`, abstención, golden set y casos de comportamiento en CI, aviso de que la IA no sustituye (RC-04) | P/D | 📋 S6, S7 | Mariana | S6 | Ragas real contra la línea base del Avance 3; casos de comportamiento en verde |
| R-26 | Expiración de sesión, cierre de sesión visible, notificaciones sin contenido sensible | P | 📋 S3, S13 | Julián | S3, S13 | Prueba de expiración de sesión |
| Todos | OWASP ZAP baseline y pentest 1 (ASVS nivel 2); pentest 2 con OWASP Top 10 y LLM Top 10 | D | 📋 S10, S14 | Julián | S10, S14 | `docs/seguridad/pentest-1.md`, `informe-final.md` |

## 12. Lo que existe hoy

Al cierre de S1, siendo estrictos:

| Control | Estado |
|---|---|
| `.env`, datos, exports e índice vectorial ignorados por Git | ✅ en `main` |
| Solo datos sintéticos (SUP-19); sin conversaciones guardadas (ADR-005) | Política documentada; se vuelve verificable con las pruebas de S6 |
| Política de reporte de vulnerabilidades (`SECURITY.md`) | Documento ✅; el reporte privado de GitHub no está verificado como activo |
| pre-commit con ruff y gitleaks; CI con ruff, pytest, bandit, pip-audit y gitleaks; dependencias con hashes | 🔄 PR de S1. Los 5 checks corrieron en verde en GitHub Actions sobre `sec/pre-commit` (#9 y #10); se vuelven ✅ cuando estén en `main` |
| Rotación de las claves del Avance 3 | 🛠 en curso |
| Protección de `main` | 🛠 pendiente de configurar (la API devolvía `protected: false` el 2026-11-28) |

Todo lo demás está **planificado** y solo cambia de estado con su prueba.

## 13. Aceptación de riesgo residual

Estas propuestas de Julián quedan aceptadas solo cuando Mariana y Julián las aprueban expresamente, con fecha y en un PR que actualice esta tabla. Las cuatro de abajo se aceptaron así. Aceptar un riesgo residual no quita sus controles de §11: fija el nivel que se tolera después de aplicarlos. Una propuesta nueva entra como «Propuesta» y sigue el mismo camino.

| ID | Qué se propone aceptar | Justificación | Estado |
|---|---|---|---|
| R-18 | El prompt del sistema se puede llegar a extraer | No contiene secretos ni reglas de autorización; extraerlo no da acceso a nada | Aceptada: Mariana (2026-11-30, revisión de #12) y Julián (aprobación de este PR) |
| R-26 | La app no controla quién más usa el dispositivo del cuidador | Se reduce con la expiración de sesión y notificaciones sin contenido, pero no se elimina | Aceptada: Mariana (2026-11-30, revisión de #12) y Julián (aprobación de este PR) |
| R-04, R-25 | Ninguna defensa elimina la prompt injection ni la alucinación | Se acotan con abstención, citas y la suite de evaluación; el producto dice que la IA no sustituye al facilitador | Aceptada: Mariana (2026-11-30, revisión de #12) y Julián (aprobación de este PR). Mariana es dueña del asistente |
| R-03 | Groq y Tavily procesan el texto redactado según sus términos | Se minimiza lo enviado; el uso con datos reales depende del aval de ética (SUP-19) | Aceptada: Mariana (2026-11-30, revisión de #12) y Julián (aprobación de este PR). El uso con personas reales requiere además el aval institucional (SUP-19) |

## 14. Mantenimiento

- Cada control 📋 se vuelve un issue con la plantilla [`control-seguridad`](../../.github/ISSUE_TEMPLATE/control-seguridad.md) en su semana, enlazando el R-xx.
- Al fusionar el PR de un control, se cambia su estado en §11.2 en ese mismo PR.
- Los hallazgos de los pentests entran como R-xx nuevos o actualizan la valoración de los existentes.

## Controles introducidos en S3 y S4

- Las credenciales usan Argon2id y el login combina presupuesto por IP,
  correo y pareja con demoras progresivas temporales. Los bloqueos
  distribuidos pueden afectar temporalmente al titular bajo abuso sostenido.
- Las sesiones autenticadas se verifican en PostgreSQL y se revocan al
  salir, cambiar credencial o alterar grants. El ID opaco se guarda como hash.
- Los accesos al estudio exigen grant, alcance y consentimiento vigente.
  El enlace cuenta–estudio es de acceso restringido por funciones SQL.
  Una intrusión con permisos elevados sobre la base sigue siendo un riesgo.
- Auditoría y consentimiento son de solo inserción para el rol operativo.
  Quedan pendientes la custodia del enlace, la retención y el rol lector.

## Controles y riesgo residual al cierre de S16

| Superficie | Cambio verificado | Riesgo o condición pendiente |
|---|---|---|
| Cuenta, vínculo y alcance | Inscripción transaccional, grants acotados, revocación y pruebas sobre PostgreSQL 16 | Decisiones D1–D8, custodia del enlace y aval del protocolo |
| Biblioteca y formularios | Publicación independiente, archivos privados y validación. ZAP motivó correcciones de POST y CSRF que se reprueban en CI | Revisión humana del contenido, del alt-text y de los orígenes permitidos |
| Asistente y herramientas | Cuotas compartidas, redacción, presupuesto, salida y simulación de inyección directa e indirecta | Corpus autorizado, proveedores y escalamiento con cobertura efectiva |
| Tablero y export | Supresión de complementos con corte congelado, revalidación, alcance y seudónimo de investigación | Inferencia por conocimiento auxiliar y custodios de los informes |
| Comunidad y observabilidad | Premoderación, seudónimo, HMAC, expiración y redacción local de tokens | Texto sensible en cola, custodia de claves y sanitización de registros del proxy |
| Dependencias y disponibilidad | SBOM CycloneDX, verificaciones estáticas, restauración firmada y health checks | Custodia y frecuencia de copias, alertas y pruebas del borde de Railway |

El hallazgo de formularios corregido se reproduce en la
[primera revisión](pentest-1.md). La [segunda revisión](pentest-2.md)
reúne controles y resultados pasivos. La aceptación de riesgos residuales
y la autorización de uso real corresponden a los responsables del estudio
y de operación.

## Revisión de integración

- La búsqueda operativa de cuentas se limita al estudio y deja un resultado
  correlacionado sin correo. La firma de mantenimiento tiene acceso separado.
- La página RF-20 exige sesión vigente y CSRF al escribir. El titular consulta
  sus propios tickets. El registro se limita a tipos y estados sin narrativa.
- El manifiesto firmado vincula volúmenes y datos PostgreSQL. La custodia de
  llaves y el aislamiento del destino siguen bajo gestión operativa.
- El plazo de Gunicorn con hilos vigila el proceso. La cancelación total de
  E/S y políticas de proxy requieren pruebas antes de usar proveedores reales.

### Apoyo voluntario

RF-13 limita cada participante a una solicitud abierta y tres registros por
24 horas. PostgreSQL serializa los reintentos y las asignaciones. La cola
omite solicitudes canceladas o ajenas al grant individual. Se registran
solo preferencias acotadas, identificador y tiempos. El alcance sintético
mantiene pendientes canal, horario de atención y plazo institucional.
