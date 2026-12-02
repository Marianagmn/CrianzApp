# ADR-011 — Simulador de role-play guionizado, sin texto generado por IA

- **Estado:** Propuesta (la acepta Julián con el red-team de S11)
- **Fecha:** 2026-12-02
- **Decisores:** Mariana (propone), Julián (red-team y aceptación)
- **Requisitos/ADR relacionadas:** RC-16, RF-23, SUP-12, ADR-004 (corpus cerrado), ADR-005 (sin transcripciones), ADR-008 (fase 4 detrás de banderas)

## Contexto y problema

RC-16 pide un simulador: escenario → respuesta del cuidador → reacción simulada del niño → retroalimentación TBRI. Un personaje interpretado por un LLM es el principal riesgo de la fase 4:
- puede salirse del papel (prompt injection);
- puede producir contenido dañino o modelar conductas que TBRI desaconseja;
- puede «diagnosticar»;
- su retroalimentación es difícil de evaluar y de reproducir.

## Opciones consideradas

1. **Personaje y retroalimentación generados por un LLM.**
   - Ventaja: conversación más natural.
   - Costos: red-team extenso, filtros de salida, tokens y resultados no deterministas.
2. **Personaje guionizado y retroalimentación por rúbrica (elegida).**
   - Reacciones escritas de antemano para tres estados (alterado, calmándose, calmado) y criterios con indicadores.
   - Ventajas: determinista, auditable por la investigadora, sin superficie de inyección y sin costo de tokens.
   - Desventaja: menos natural; las respuestas muy creativas pueden no reconocerse.
3. **Híbrido:** el guion define el estado y un LLM solo reformula la frase del personaje con un filtro de salida. Queda como evolución.

## Decisión

Opción 2.
- **Escenarios:** viven en `recursos/simulador/escenarios.yaml`, son versionados y quedan en BORRADOR hasta que los revise la investigadora (SUP-12).
- **Límites:**
  - 6 turnos y 500 caracteres por respuesta;
  - aviso permanente de ficción;
  - cada respuesta pasa por el detector de riesgo: si revela un riesgo real, la práctica **termina** y se muestra el mensaje de seguridad;
  - solo se guardan puntajes en memoria, nunca el texto (ADR-005).
- **Activación:** solo existe con `create_app(simulador=True)` (bandera de la fase 4, ADR-008).

## Consecuencias

- **Beneficios:**
  - No hay forma de «sacar al personaje del escenario»: el texto del personaje es fijo.
  - La evaluación dorada es una prueba unitaria.
- **Costos:**
  - La conversación es menos natural.
  - Los indicadores léxicos pueden no reconocer respuestas válidas con otras palabras. Se mitiga con la pista y la revisión de la investigadora.
- **Seguridad:** el red-team de Julián (S11) se centra en el detector de riesgo, los límites y el XSS. Ya no hace falta un filtro de salida de un modelo.

## Revisión

Se reabre si:
- la usabilidad (S15) muestra que la práctica se siente rígida;
- la investigadora pide conversación libre, lo que obligaría a la opción 3 con su propio red-team.
