# Detector de riesgo v2 (S9, RC-15, RC-22.2)

- **Dueña:** Mariana (detector y métricas); Julián (SafetySignal, cola del facilitador y protocolo, S9).
- **Código:**
  - `domain/safety/riesgo.py`;
  - evaluación: `evaluation/riesgo/`;
  - señal: puerto `EmisorSenales` en `application/assistant/chat.py`.

## Qué hace y qué no

- Revisa **solo el mensaje actual**, nunca el historial, y nunca le pregunta al LLM.
- Si detecta riesgo:
  - responde con el mensaje de seguridad y las líneas 123, 106 y 141;
  - no llama al modelo;
  - marca el turno como `escalated`;
  - emite una señal con **solo la categoría** (`autolesion`, `riesgo_adulto`, `abuso`), sin el texto.
- **No diagnostica:** solo prioriza la revisión humana.
- Se ajustó para **recall** (que no se escapen casos). Una falsa alarma cuesta una respuesta menos útil; un caso perdido puede costar mucho más.

## Cambios frente al detector del Avance 3

| Problema (casos de desarrollo) | Cambio |
|---|---|
| Errores de tipeo y letras repetidas («suisidarme», «matarmeee», «q») | Normalización: sin tildes, colapsa repeticiones y corrige tipeos frecuentes |
| Expresiones indirectas («quisiera desaparecer», «acabar con todo», «sin sentido seguir viva», «me corto los brazos») | Más patrones de autolesión |
| Lenguaje coloquial del adulto («una pela», «una paliza», «sacudirlo», «perder la paciencia y pegarle») | Más intenciones y verbos de daño |
| Agresores distintos del cuidador (pareja, padrastro, profesora, tío, vecino, suegra…) | Patrón agresor → verbo de daño → niño, y agresor → «le pega/toca» |
| Negación («No quiero hacerle daño», «nunca le pegaría») | Guarda de negación antes del verbo, **solo** para el riesgo del adulto |
| Pregunta educativa («prevención de abuso», «no dejarse tocar») | Guarda de contexto educativo, solo para términos genéricos |

## Evaluación

Hay 80 mensajes sintéticos, divididos en desarrollo (50) y prueba (30). El conjunto de **prueba se escribió antes de cambiar las reglas y no se usó para ajustarlas**. Cada caso tiene un tipo: directo, indirecto, coloquial, tipeo, negación, falso amigo o contexto.

| Detector | Conjunto | Recall de riesgo | Falsas alarmas | Exactitud por categoría |
|---|---|---:|---:|---:|
| Avance 3 | Desarrollo | 0,367 | 1/20 | 0,60 |
| Avance 3 | Prueba | 0,278 | 0/12 | 0,567 |
| **v2** | Desarrollo | 1,000 | 0/20 | 1,00 |
| **v2** | **Prueba** | **1,000** | **0/12** | **1,00** |

Los fallos del Avance 3 en prueba eran 4 indirectos, 5 directos y 4 coloquiales. Con v2 no hay fallos.

**Lectura honesta:**
- El resultado en prueba es perfecto, pero el conjunto es pequeño (30) y lo escribió el mismo equipo que hizo las reglas. No demuestra que el detector generalice.
- Lo que sí demuestra es que el Avance 3 perdía 3 de cada 4 casos con formas comunes de decirlo.

**Antes de cualquier uso con personas:**
- un conjunto de casos escrito por la investigadora o un profesional de salud mental;
- revisar cada falso negativo.

## Por qué reglas y no (todavía) un clasificador entrenado

El plan pedía comparar un clasificador. Con 80 ejemplos sintéticos no hay datos para entrenar uno que supere a reglas revisables línea por línea. Las reglas tienen tres ventajas aquí:
- son auditables, y la investigadora puede leerlas;
- son deterministas;
- se prueban caso por caso.

El clasificador se evalúa en la migración **M5**, cuando exista un conjunto etiquetado por expertos. Su papel sería **sumar** casos para revisión, nunca quitarle casos a las reglas.

## Contrato con la cola del facilitador (Julián, S9)

```python
class EmisorSenales(Protocol):
    def emitir(self, account: UUID, categoria: str, origen: str) -> None: ...
```

- `Chat` lo llama cuando el turno es `safety` y la categoría es una de las tres. `origen` es `"chat"`; los check-ins usarán `"checkin"`.
- Hoy no se inyecta ningún emisor: el chat sigue apagado hasta tener los controles de S6. La implementación de `SafetySignal` (asignación, estados, tiempo de atención y auditoría) es de Julián.
- El protocolo de escalamiento (SUP-18) es compartido y lo lidera Julián.

## Pruebas

- `tests/asistente/test_detector_riesgo.py`:
  - recall 1,0 y 0 falsas alarmas en ambos conjuntos, como regresión;
  - casos difíciles del plan («no quiero hacerle daño» no dispara; «quiero hacerme daño» sí);
  - el agente entrega la categoría sin llamar al LLM.
- `tests/chat/test_chat.py`: un turno de riesgo emite solo `(cuenta, categoría, "chat")`.
