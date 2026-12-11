# Auditoría integral de CrianzApp: código, producto y estrategia de adherencia

- **Corte:** 2026-12-02, `main` `683aecd`. No incluye los PR abiertos de Julián (#55–#58), que se mencionan cuando cambian una conclusión.
- **Autoría:** Mariana, con asistencia de Claude Code. Los hallazgos del código se midieron con herramientas (comandos en §1). Lo que viene de literatura cita su fuente (§9). Las recomendaciones de producto son **propuestas**: ninguna se da por validada sin el piloto.
- **Para quién:** el equipo, para priorizar; la investigadora, para decidir qué estudiar además de los objetivos OE-1 a OE-8; el jurado, como evidencia de revisión técnica.

## 0. Resumen ejecutivo

| Dimensión | Valoración | En una frase |
|---|---|---|
| Arquitectura | **Sólida** | Monolito modular con capas que dependen en un solo sentido (verificado), composición en un único punto y piezas riesgosas apagadas por entorno |
| Seguridad y privacidad | **Sólida en el núcleo, incompleta en la fase 4** | Seudónimo separado de la identidad, sin texto de conversaciones, k = 5; faltan los controles de S5–S16 (#55–#58 en curso) |
| Calidad del código | **Buena** | 1009 pruebas, 90 % de cobertura, 8 checks en CI; hay focos de complejidad concretos (§2) |
| Accesibilidad | **Muy buena** | WCAG 2.2 AA verificada con axe en claro, oscuro y 375 px; gráficas con tabla equivalente |
| IA | **Honesta pero sin validar con expertos** | Métricas medidas, sin inflar; el clasificador está por debajo de la meta (0,781 frente a 0,80) y el detector de riesgo se probó con pocos casos |
| Producto y adherencia | **El mayor riesgo del estudio** | Las apps de bienestar retienen a muy pocas personas (§5). El diseño actual sirve al protocolo, pero aún no está optimizado para que la gente vuelva |

**Las cinco acciones con más impacto:**
1. Fusionar la inscripción (#55). Sin ella nadie real puede usar la caracterización ni el catálogo.
2. Hacer del facilitador una **presencia visible** en la app (rendición de cuentas con apoyo, §5.2). Es la palanca de adherencia con más respaldo teórico.
3. Usar **WhatsApp** como canal principal de retorno (boosters, RC-13). Hay evidencia colombiana de entrega de contenido parental por ese medio (§5.1).
4. Corregir la **zona horaria** del tablero y de los check-ins (§2, A1), antes de tener datos reales.
5. Diseñar un **estudio de adherencia** que separe qué componente la explica (§6), además del análisis pre/post de la investigadora.

## 1. Alcance y método

| Qué | Cómo |
|---|---|
| Tamaño y estructura | `wc -l` por capa: dominio 977, aplicación 2142, infraestructura 2565, presentación 1504 líneas de Python; 8242 de pruebas; 68 plantillas; 817 de JS; 1305 de CSS |
| Dependencias entre capas | `grep` de imports de Flask, `infrastructure` o `presentation` en `domain` y `application`: **0 violaciones** |
| Complejidad | `ruff --select C901` con máximo 10: 11 funciones lo superan (§2, A3) |
| Reglas ampliadas | `ruff --select PL,PERF,SIM,RET,ARG,ERA,TRY,BLE,DTZ,PTH`: hallazgos relevantes en §2; el resto es estilo (p. ej. 94 `TRY003`) |
| Pruebas | Suite local sin PostgreSQL: 797 aprobadas; línea base en CI con PostgreSQL y e2e: 1009 |
| Requisitos | Matriz RC-01 a RC-23 frente a `main` (PR #59, `docs/requisitos/04-trazabilidad-v1.md`) |
| Evidencia externa | Búsqueda de revisiones sistemáticas y estudios de apps parentales y de bienestar (§9) |

## 2. Hallazgos del código

Severidad: **Alta** = puede dar un dato o un comportamiento incorrecto en el piloto; **Media** = costo de mantenimiento o de rendimiento visible; **Baja** = higiene.

| # | Severidad | Hallazgo | Evidencia | Recomendación |
|---|---|---|---|---|
| A1 | **Alta** | El corte del tablero usa `date.today()` en la **zona horaria del servidor** (UTC en el contenedor). En Colombia (UTC−5), de 19:00 a 24:00 «hoy» ya es mañana: una semana puede contarse como completa un día antes. El mismo riesgo aplica a los check-ins nocturnos cuando llegue su API (#57) | `presentation/tablero.py:35` (el otro `date.today()`, en `presentation/__init__.py:66`, solo da el año del pie de página) | Zona del estudio configurable (`CRIANZAPP_ZONA_HORARIA`, por defecto `America/Bogota`), `datetime.now(zona).date()` y una prueba en la frontera de medianoche. Coordinar con las ventanas de check-in de #57, que ya hablan de «día local» |
| A2 | **Alta** (al encender el chat) | `HistorialTTL` vive en la memoria de cada worker y Gunicorn arranca 2 por defecto: un turno que cae en el otro worker pierde el contexto. ADR-010 lo acepta como degradación | `application/assistant/chat.py:88`, `gunicorn.conf.py` (`WEB_CONCURRENCY=2`) | Para el piloto: 1 worker con hilos (`threads=4`). Después: un historial compartido con TTL (Redis o una tabla `UNLOGGED` cifrada) detrás del mismo puerto. #56 ya comparte la invalidación |
| A3 | Media | Funciones de registro con mucha complejidad: `auth.registrar` 40, `authz.registrar` 22, `_registrar_comandos` 18, `agente.responder` 17, `simulador.registrar` 16 | `ruff C901` | Partir cada `registrar` en un `Blueprint` por recurso y mover los cierres a funciones de módulo; extraer de `responder` los pasos *clasificar → recuperar → generar → validar citas* |
| A4 | Media | `base_local.py` concentra 829 líneas: lectura de PDF/DOCX, troceo, BM25, búsqueda y cache. Reasigna variables de bucle en 5 lugares | `infrastructure/knowledge/base_local.py` (`PLW2901` en 268, 505, 620, 624, 630) | Dividir en `lectura.py`, `troceo.py` e `indice.py`; es la pieza de la IA más difícil de probar por partes |
| A5 | Media | Cada turno del chat recorre todo el catálogo para calcular los módulos vistos | `aplicacion.py` (función `vistos`) | Con 15–30 módulos no importa; con cientos, una consulta `JOIN` directa por cuenta |
| A6 | Media | Los recursos estáticos no tienen caché larga ni URL versionada: el celular vuelve a validar CSS, JS y fuentes en cada visita | Sin `SEND_FILE_MAX_AGE_DEFAULT` | URL con hash de contenido y `Cache-Control: max-age=31536000, immutable`. Importa con planes de datos prepago |
| A7 | Media | `mypy src` sin la configuración de CI da 21 errores (stubs de `tavily`/`nltk` y tipos de `base_local.py`); en CI pasa | Comparado en `main` | Un solo comando documentado (`make typecheck` o `pre-commit`) para que local y CI coincidan |
| A8 | Baja | No hay favicon ni manifiesto web: la app no se puede «instalar» en la pantalla de inicio | `templates/base.html` | Manifiesto PWA con ícono y `theme-color` (§4). Más adelante, un *service worker* que guarde los módulos leídos |
| A9 | Baja | Logs sin formato estructurado ni métricas de operación | `presentation/trazabilidad.py` | Logs JSON con `request_id` y sin datos personales; contadores de latencia y errores por ruta antes de staging (S15, Julián) |
| A10 | Baja | `ValueError` donde corresponde `TypeError` en validaciones de tipo | `TRY004` en `contrato.py:38,53`, `agente.py:302`, `auth/__init__.py:104`, `auth/sesiones.py:39` | Cambio mecánico |

**Lo que está bien y conviene conservar:**
- dependencias de capas verificadas por pruebas;
- configuración que falla cerrada;
- `PENDIENTES_DE_CONTROLES`, que impide encender en producción una pieza a medias;
- contenido, escenarios e instrumentos en YAML versionado (la investigadora puede revisarlos sin leer código);
- métricas de IA reportadas sin redondear hacia arriba;
- datos solo sintéticos mientras no haya aval de ética.

## 3. Requisitos: lo que falta y lo que nadie pidió pero hace falta

### 3.1 Pedidos por la investigadora y aún abiertos

Detalle en la matriz de trazabilidad (PR #59). En resumen:
- **Sin construir:** envío por WhatsApp (RC-13), asistencia sincrónica (RC-20.1) y export seudonimizado (RC-23; lo trae #58).
- **Construido y apagado:** el resto de RC-07 a RC-22, a la espera de sus controles.
- **Dependen de ella:** video (SUP-08), textos de consentimiento (SUP-17), preguntas de caracterización (SUP-05), instrumentos con licencia (SUP-01, SUP-10), escenarios (SUP-12), protocolo de escalamiento (SUP-18) y etiquetas del clasificador.

### 3.2 No pedidos, recomendados

| Requisito propuesto | Por qué | Esfuerzo |
|---|---|---|
| **Recordatorio a la hora que elija la persona** (web y WhatsApp) | El recordatorio es el componente automático de adherencia más usado; elegir la hora respeta la rutina de crianza | Medio (parte de RC-13) |
| **Audio en cada micro-módulo** | Menor carga de lectura: sirve a personas con baja alfabetización y a quien escucha mientras cuida | Bajo si la investigadora graba o aprueba voz sintética |
| **Pantalla «Mi semana»** con una sola acción sugerida | Reduce la decisión de qué hacer; enlaza módulo, práctica y check-in de la semana del programa | Bajo (hay datos del catálogo) |
| **Derechos del titular desde la app** (ver, descargar y pedir supresión) | Ley 1581 de 2012 de Colombia; RF-20 ya lo lista como *Must* | Medio (Julián, con D7) |
| **Edad del niño o niña por rango** en la caracterización para personalizar | La relevancia percibida predice el uso; RC-02 ya pide datos mínimos del niño | Bajo, solo con aval (SUP-05) |
| **Modo sin conexión para lo ya leído** | Conectividad intermitente | Medio (PWA) |
| **Segundo cuidador del mismo hogar** | Las prácticas de crianza son compartidas; hoy cada cuenta es un participante independiente | Alto: afecta el diseño del estudio; decisión de la investigadora |

## 4. Usabilidad y atractivo

**Principio rector:** en un estudio, lo «llamativo» se mide en **retorno y completitud**, no en descargas. Cada propuesta indica qué variable del tablero debería mover.

| Propuesta | Variable que debería mover | Evidencia o razón |
|---|---|---|
| **Primer valor en menos de 2 minutos:** después del consentimiento, un módulo corto antes de la caracterización completa | RC-19.3, abandono en la entrada | Cada paso antes del primer valor pierde personas; se mide con el embudo de §6 |
| **Presencia del facilitador:** nombre y foto en el inicio, un mensaje semanal y «tu facilitadora vio tu práctica» | RC-19.1, RC-20.2 | Rendición de cuentas con apoyo (§5.2) |
| **Progreso sin culpa:** semanas completadas, sin rachas que se rompen | RC-20.2 | Las rachas castigan la semana difícil, justo cuando la persona más necesita volver. El gimnasio ya evita rankings (RF-12) |
| **Insignias ligadas a práctica en casa**, no a clics | RC-12 | La gamificación tiene un efecto pequeño y heterogéneo (§5.3); lo que más aporta es la retroalimentación |
| **Tarjetas «para la nevera»:** guía descargable de una página por principio | Práctica fuera de la app | RC-06 ya pide guías descargables |
| **PWA instalable** con ícono propio | RC-19.2 (inicios de sesión) | Un ícono en la pantalla de inicio reduce la fricción para volver (A8) |
| **Lenguaje:** frases cortas, tuteo cálido, ejemplos de la vida diaria en Colombia | Comprensión (prueba de usabilidad) | Guía editorial ya definida; validarlo en la prueba de usabilidad |
| **Microcopy del chat:** sugerencias de preguntas por principio al abrir el asistente | RC-22.1 | Una pantalla vacía frena la primera pregunta |

## 5. Evidencia sobre apps similares

### 5.1 Qué dice la literatura

- **Retención baja por defecto.** Un análisis de 93 apps de salud mental con más de 10 000 instalaciones encontró una retención **mediana del 3,9 % a los 15 días y del 3,3 % a los 30** ([Baumel et al., 2019](https://www.jmir.org/2019/9/e14567)). CrianzApp no es una app comercial, pero el punto de partida del comportamiento es ese.
- **Programas parentales con tecnología:** una revisión con PRISMA encontró un compromiso subóptimo y **ninguna asociación confiable** entre la adherencia y tres estrategias muy usadas (apoyo profesional, videos y técnicas de cambio de conducta), en parte porque cada estudio mide la adherencia de forma distinta ([JMIR, 2024](https://jmir.org/2024/1/e43994)). Implicación directa: **definir y medir la adherencia con precisión ya es una contribución.** RC-19 y RC-20 lo hacen.
- **Colombia, contenido por WhatsApp y Facebook:** la evaluación de *Watch, Play, Learn* con Semillas de Apego (Jamundí y Tumaco, 420 cuidadores con niños de 3 a 5 años) reportó mejoras en la relación cuidador-niño (0,28 DE) y en desarrollo infantil (0,21 DE) ([Sesame Workshop](https://sesameworkshop.org/play-to-learn-program/semillas-de-apego-watch-play-learn-integration-pilot-colombia/)). Son cifras del informe del programa: conviene leer la evaluación completa antes de citarlas en la tesis.
- **Apapacho (ICBF):** programa presencial de 11 semanas en Bogotá y Soacha, con una versión digital vía WhatsApp en desarrollo ([IPA](https://poverty-action.org/improving-caregiving-practices-reduce-household-violence-evaluating-apapacho-program-colombia)). Es un referente directo de contexto y de canal.
- **ParentText** (Parenting for Lifelong Health, Oxford): chatbot parental por WhatsApp que se evalúa con un ensayo factorial 2 × 2. Los paquetes combinan el chatbot con sesiones presenciales y un grupo de WhatsApp con facilitador; de 1009 inscritos, 744 completaron el onboarding ([protocolo, JMIR Res Protoc 2024](https://www.researchprotocols.org/2024//e52145/); [SPI Oxford](https://www.spi.ox.ac.uk/parenttext-optimisation-evaluation-south-africa)). Es el diseño más parecido al de CrianzApp (programa con facilitación, más chatbot, más mensajería) y muestra cómo aislar qué componente sube la adherencia.

### 5.2 Rendición de cuentas con apoyo

Mohr, Cuijpers y Lehman proponen que el apoyo humano aumenta la adherencia a intervenciones digitales mediante la **rendición de cuentas ante alguien percibido como confiable, benévolo y experto**. Los recordatorios automáticos ayudan, pero menos que el apoyo humano. Además, rendir cuentas sobre el **proceso** («hiciste la práctica») ayuda, mientras que hacerlo sobre el **resultado** («¿bajó tu estrés?») tiende a perjudicar ([Mohr et al., 2011](https://pubmed.ncbi.nlm.nih.gov/21393123/)). Es un modelo teórico, no un hallazgo empírico cerrado, pero encaja con TBRI y con el rol del facilitador:

- el tablero (RC-14) debería ayudar al facilitador a **reconocer la práctica**, no a vigilar resultados individuales;
- los mensajes del facilitador deberían hablar del proceso («vi que probaste el ejercicio de conexión»), nunca de puntajes de estrés.

### 5.3 Gamificación: efecto pequeño

Las revisiones en actividad física encuentran efectos **pequeños a moderados y muy heterogéneos** (p. ej., g = 0,42 en 16 ensayos; DME 0,34 con certeza baja en apps independientes), y señalan la retroalimentación como el elemento que más aporta ([PMC8855282](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8855282/); [PubMed 34893387](https://pubmed.ncbi.nlm.nih.gov/34893387/); [PMC11806271](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11806271/)). Implicación: mantener el gimnasio **ligero y basado en retroalimentación**, no invertir en mecánicas de juego complejas.

## 6. Estudios propuestos

Son propuestas para discutir con la investigadora. Todas usan datos que la plataforma ya produce o puede producir sin guardar texto (ADR-005).

| Estudio | Pregunta | Diseño | Datos que necesita | Encaja con |
|---|---|---|---|---|
| **E1. Embudo de entrada** | ¿Dónde se pierde la gente entre la invitación y el primer módulo? | Descriptivo, por cohorte | Eventos: registro → verificación → consentimiento → caracterización → primer módulo (telemetría de #57) | OE-4 |
| **E2. Prueba de usabilidad** (ya planeada) | ¿Puede la gente completar las tareas clave? | 5–8 personas, *think-aloud*, SUS | Guion en `validacion/usabilidad.md` | OE-6, RC-21.1 |
| **E3. Benchmark heurístico** | ¿Cómo se compara con apps similares? | Evaluación heurística de CrianzApp frente a 2–3 apps parentales en español, con la misma lista | Capturas y notas, sin usuarios | Capítulo de diseño |
| **E4. Momento del recordatorio** | ¿A qué hora conviene recordar? | Asignar aleatoriamente cada día el envío o no envío, y su franja (diseño micro-aleatorizado); medir el retorno en las siguientes 24 h | Clics de booster (RC-19.4) y sesiones | OE-4, OE-5 |
| **E5. Componentes de adherencia** | ¿Qué suma más: el chat, los boosters o el contacto del facilitador? | Factorial 2 × 2 por cohorte, como ParentText | Asignación por cohorte; RC-19 y RC-20 | OE-5, OE-8 |
| **E6. Diario de 2 semanas** | ¿En qué momento del día real usan la app? | 6–10 personas, una nota corta al día | Entrevistas cualitativas | OE-6 |
| **E7. Alianza digital y adherencia** | ¿La alianza con el asistente (WAI-SR) predice el retorno? | Correlacional, con las escalas ya implementadas | RC-21.4 y RC-19 | OE-6, OE-8 |

**Definición de adherencia.** Conviene adoptar la distinción entre uso y **compromiso efectivo**: el suficiente para lograr el resultado, que no tiene por qué ser el máximo. Así una persona que aprende lo que necesitaba y usa menos la app no cuenta como «fracaso». La revisión de 2024 muestra que la heterogeneidad de definiciones es el principal obstáculo del campo.

## 7. Difusión y reclutamiento

En un estudio, el «mercadeo» es **reclutamiento y retención éticos**. Todo material para participantes necesita el aval del comité de ética antes de usarse.

| Línea | Propuesta |
|---|---|
| **Propuesta de valor** | Una frase que diga qué gana la persona: «Ideas cortas para conectar con tu hijo o hija, cuando tengas 10 minutos». Probarla en E2 |
| **Canales de reclutamiento** | Aliados donde ya están los cuidadores de primera infancia (jardines, centros de desarrollo infantil, programas de crianza existentes), con el facilitador como cara visible. Sin anuncios pagados dirigidos a personas vulnerables |
| **Primer contacto** | Mensaje de WhatsApp del facilitador con el enlace de invitación, no un correo frío. Encaja con RC-13 y con la evidencia colombiana (§5.1) |
| **Página pública** | `/` y `/marco-tbri` ya existen: falta el video (SUP-08) y una sección de preguntas frecuentes (tiempo que toma, qué datos se piden, que no es diagnóstico ni atención de crisis) |
| **Identidad visual** | Nombre, logo e ícono coherentes para la PWA (A8) y para las piezas de WhatsApp. El sistema de diseño ya fija la paleta y la tipografía |
| **Retención ética** | Nada de mensajes que generen culpa o urgencia falsa. Frecuencia acordada con la persona (SUP-02). Cualquier incentivo, solo con aval de ética |

## 8. Hoja de ruta priorizada

| Cuándo | Qué | Quién |
|---|---|---|
| **Ahora** | Fusionar #55 → #58 en orden; A1 (zona horaria); 8 checks obligatorios | Julián, Mariana |
| **Antes del piloto** | A2 (1 worker + hilos); manifiesto PWA e ícono (A8); «Mi semana»; presencia del facilitador; recordatorio con hora elegida; E1 y E2 | Ambos |
| **Durante el piloto** | E4 y E6; ajustes de microcopy según E2; seguimiento del embudo cada semana | Mariana, investigadora |
| **Después** | E5 (factorial) si hay cohortes suficientes; A3–A5 (refactorización); historial compartido; modo sin conexión | Ambos |

## 9. Fuentes

- Baumel A, Muench F, Edan S, Kane JM. *Objective User Engagement With Mental Health Apps: Systematic Search and Panel-Based Usage Analysis*. J Med Internet Res. 2019;21(9):e14567. <https://www.jmir.org/2019/9/e14567>
- Mohr DC, Cuijpers P, Lehman K. *Supportive Accountability: A Model for Providing Human Support to Enhance Adherence to eHealth Interventions*. J Med Internet Res. 2011;13(1):e30. <https://pubmed.ncbi.nlm.nih.gov/21393123/>
- Revisión de compromiso en programas parentales asistidos por tecnología. J Med Internet Res. 2024. <https://jmir.org/2024/1/e43994>
- ParentText: protocolo del ensayo de optimización. JMIR Res Protoc. 2024. <https://www.researchprotocols.org/2024//e52145/>; descripción del proyecto: <https://www.spi.ox.ac.uk/parenttext-optimisation-evaluation-south-africa>
- Sesame Workshop. *Semillas de Apego: Watch, Play, Learn integration pilot, Colombia*. <https://sesameworkshop.org/play-to-learn-program/semillas-de-apego-watch-play-learn-integration-pilot-colombia/>
- Innovations for Poverty Action. *Evaluating the Apapacho program in Colombia*. <https://poverty-action.org/improving-caregiving-practices-reduce-household-violence-evaluating-apapacho-program-colombia>
- Revisiones sobre gamificación en mHealth y actividad física: <https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8855282/>, <https://pubmed.ncbi.nlm.nih.gov/34893387/>, <https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11806271/>

> **Pendiente de verificar antes de citar en la tesis:** las cifras de Semillas de Apego (vienen de un informe del programa) y la autoría completa de la revisión de JMIR 2024. Se leyeron los resúmenes, no los textos completos.

## 10. Revisión de A1–A10 en el ensayo

El corte de las secciones anteriores conserva la evidencia de Mariana.
La clasificación siguiente corresponde a la integración local con Alembic 0021.

| Hallazgo | Estado | Evidencia o condición |
|---|---|---|
| A1 | Resuelto en el ensayo | `CRIANZAPP_ZONA_HORARIA` compone tablero, check-ins, instrumentos, retos, inactividad y agenda de recordatorios. `test_calendario_estudio.py` verifica medianoche, semana y horario de verano. |
| A2 | Parcial | #63 y `test_gunicorn_conf.py` verifican el valor predeterminado de un proceso y cuatro hilos. Cuotas compartidas y contexto con candado. Compartir historial entre réplicas y verificar cancelación del transporte bajo carga siguen pendientes. |
| A3 | Parcial | Los flujos incorporados se organizan en blueprints por recurso. Los puntos de complejidad del corte de Mariana permanecen en los módulos históricos. |
| A4 | Pendiente | `infrastructure/knowledge/base_local.py` conserva las responsabilidades de ingestión e índice. |
| A5 | Pendiente | El catálogo visto se arma en la composición del asistente. La consulta directa queda para el cambio de rendimiento. |
| A6 | Pendiente | El sistema carece de URL con hash y política de caché larga para todos los estáticos. |
| A7 | Resuelto en el alcance configurado | El comando `mypy` desde la raíz y la configuración de `pyproject.toml` coinciden con CI. La exclusión existente del asistente sigue documentada. |
| A8 | Pendiente | El alcance académico conserva la aplicación web. Manifiesto/instalación sigue en el plan opcional. |
| A9 | Parcial | Gunicorn redacta tokens e IDs y registra correlación y latencia. La sonda emite JSON. Faltan métricas agregadas, envío de logs y validación del borde en Railway. |
| A10 | Pendiente | Sigue abierta la revisión de excepciones de tipo de módulos históricos. |

[Plan de mejora](../plan/plan-de-mejora.md) · [Evidencia de integración](../cierre/integracion-final.md)
