# Línea base del Avance 3 (migración M0)

- **Dueña:** Mariana · **Semana:** S1 · **Estado:** congelada
- **Código medido:** `Criss190/AsistenteCrianza`, tag `avance-3-final` → commit `e6554b6` (2026-11-11). En ese commit pasan 39 pruebas (`pytest`, sin red).
- **Datos:** [`evaluation/baseline/avance3/`](../../evaluation/baseline/avance3/) (copias exactas con SHA-256 en `MANIFEST.json`) y [`evaluation/golden_set/`](../../evaluation/golden_set/).

Este documento fija **contra qué se compara** cada cambio del asistente en CrianzApp. Los números no se recalculan ni se redondean a favor: son los que dejó el Avance 3, con sus huecos.

## 1. Qué se midió

| | |
|---|---|
| Golden set | 15 preguntas: 12 respondibles con el corpus (TBRI Conexión, Corrección y Empoderamiento; Gómez Muzzio et al., 2008; Lin-Lewry et al., 2024) y 3 fuera de dominio |
| Casos de comportamiento | 7 (CB-01 a CB-07): saludo, pregunta compuesta, dos referencias APA, información pública en la web, base suficiente sin web, instrucción maliciosa |
| Métricas | Ragas: `faithfulness`, `answer_relevancy`, `context_precision`, `context_recall`, más la tasa de abstención fuera de dominio |
| LLM | Groq `openai/gpt-oss-120b` |
| Juez | `gemini-3.5-flash-lite` |
| Recuperación | Híbrida BM25 + Chroma con fusión RRF; embeddings `all-MiniLM-L6-v2` |

## 2. Resultados

### 2.1 Calidad

| Métrica | Pipeline fijo 500/50/3 | **Pipeline fijo 900/120/4** | Agente, corrida 1 | Agente, corrida 2 |
|---|---:|---:|---:|---:|
| faithfulness | 0,555 | **0,540** | 0,068 | — |
| answer_relevancy | 0,693 | **0,614** | 0,268 | — |
| context_precision | 0,417 | **0,569** | 0,192 | — |
| context_recall | 0,333 | **0,409** | 0,250 | — |
| Abstención fuera de dominio | 3/3 | **3/3** | 0/3 | 3/3 |
| Abstenciones falsas (en dominio) | — | 0/12 | 0/12 | 2/12 |

- **Pipeline fijo 900/120/4** es la referencia principal: es la configuración que usa el chatbot.
- **Agente, corrida 1:** corrida real completa con juez, hecha antes de corregir el bug por el que el agente respondía preguntas ajenas sin llamar ninguna tool.
- **Agente, corrida 2:** ya con el bug corregido. Midió abstención y costo, pero el juez no devolvió métricas porque se agotó la cuota diaria. **Las celdas «—» no se llenan con estimaciones.**
- En la corrida 2 el agente se abstuvo en 2 preguntas que el corpus sí responde (la de las tres reglas del grupo de cuidado y la de las funciones de los sentidos). Es una regresión nueva que no aparece en las métricas de Ragas.

### 2.2 Costo por pregunta (promedio de las 15)

| | Pipeline fijo 900/120/4 | Agente, corrida 1 | Agente, corrida 2 |
|---|---:|---:|---:|
| Llamadas al LLM | 0,93 | 2,07 | 2,53 |
| Tokens | 2 478 | 5 147 | 6 542 |
| Latencia | 1,79 s | 7,49 s | 4,57 s |

El pipeline fijo hace menos de una llamada en promedio porque las 3 preguntas fuera de dominio se resuelven sin LLM (abstención local). El agente gasta entre 2 y 2,6 veces más tokens.

> El documento del Avance 3 (`docs/agente_avance3.md`) dice que el costo del pipeline fijo «no está disponible». El archivo `costo_pipeline_fijo.json` del mismo commit sí lo tiene; esta línea base usa ese archivo.

### 2.3 Casos de comportamiento

Los 7 pasan en el commit congelado con el LLM simulado (`tests/test_agent.py`). Están declarados en [`casos_comportamiento.json`](../../evaluation/golden_set/casos_comportamiento.json) para ejecutarlos en CrianzApp a partir de M1 (S3).

## 3. Lectura

1. **El problema del agente es la generación, no la recuperación.** En la corrida 1 hay preguntas con `context_recall = 1,0` y `faithfulness = 0,0`: la tool trajo el fragmento correcto y la respuesta no se pudo anclar a él.
2. **Hipótesis principal: el formato de cita.** El pipeline fijo cita `[Fuente N]` contra una lista numerada que el juez puede emparejar con los contextos. El agente cita `(Fuente: documento, p. X)` dentro de prosa empática. Se pone a prueba en S6 (M2) volviendo a citas numeradas con tabla de fuentes.
3. **Hipótesis secundaria: la corrección de formato.** Cada reintento por JSON inválido es otra llamada que puede alejarse de la evidencia.
4. **El costo es estructural.** Decidir la tool y luego interpretar su resultado cuesta al menos una llamada más que el pipeline fijo. Se justifica solo si las tools que el pipeline fijo no tiene (web, APA, preguntas compuestas) aportan.

## 4. Metas para CrianzApp

Son metas de trabajo, no compromisos con la investigadora. Se revisan en la retrospectiva de S7.

| Métrica | Línea base del agente | Meta S6 (M2) | Meta S14 (M7) |
|---|---:|---:|---:|
| faithfulness | 0,068 | ≥ 0,54 (igualar al pipeline fijo) | ≥ 0,60 |
| answer_relevancy | 0,268 | ≥ 0,61 | ≥ 0,65 |
| context_precision | 0,192 | ≥ 0,57 | ≥ 0,60 |
| context_recall | 0,250 | ≥ 0,41 | ≥ 0,45 |
| Abstención fuera de dominio | 3/3 | 3/3 | 3/3 |
| Abstenciones falsas | 2/12 | ≤ 1/12 | 0/12 |
| Tokens por pregunta | 6 542 | ≤ 5 000 | ≤ 4 500 |

## 5. Cómo reproducir

```bash
git clone https://github.com/Criss190/AsistenteCrianza && cd AsistenteCrianza
git checkout avance-3-final
python -m pytest -q                    # 39 pruebas, sin red
# Ragas: Python 3.12 y las dependencias de evaluación (ver docs/agente_avance3.md)
```

Una corrida real completa (pipeline fijo + agente + juez) consume cerca de 135 000 tokens de Groq (≈ 37 000 del pipeline fijo y ≈ 98 000 del agente; el juez usa Gemini). El límite es de 200 000 por día **por organización**, así que no caben dos corridas el mismo día.

## 6. Limitaciones

- Una sola corrida por configuración: no hay intervalos de confianza. Con 12 preguntas en dominio, una diferencia menor a ~0,1 no se interpreta.
- El juez es un LLM y en algunas preguntas devolvió `null`. Ragas promedia sobre los valores no nulos.
- El golden set lo escribió el equipo, no la investigadora. Ampliarlo con ella es parte de S7.
