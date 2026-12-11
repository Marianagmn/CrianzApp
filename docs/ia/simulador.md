# Simulador de role-play (S11, RC-16)

- **Código:**
  - motor: `domain/simulador/motor.py`;
  - escenarios: `recursos/simulador/escenarios.yaml`;
  - carga: `infrastructure/simulador.py`;
  - web: `presentation/simulador.py`, `templates/simulador/` y `static/js/simulador.js`.
- **Decisión:** [ADR-011](../arquitectura/adr/ADR-011-limites-role-play.md). El personaje está guionizado y la retroalimentación sale de una rúbrica; no hay IA generando texto.
- **Para la investigadora:** [los 6 escenarios en formato legible](../contenido/escenarios-simulador.md), generados desde el YAML.

## Máquina de estados

```mermaid
stateDiagram-v2
  [*] --> Desregulado
  Desregulado --> Calmandose: ≥ 2 criterios y nada a evitar
  Calmandose --> Regulado: ≥ 2 criterios y nada a evitar
  Calmandose --> Desregulado: algo a evitar
  Regulado --> [*]: «¡Lo lograste!»
  Desregulado --> Seguridad: riesgo real en la respuesta
  Calmandose --> Seguridad: riesgo real en la respuesta
  Seguridad --> [*]: mensaje con 123 / 106 / 141
```

- Con menos de 2 criterios, el estado no cambia.
- A los 6 turnos la práctica termina.
- **Modo «guía al personaje»:** el botón «Dame una pista» sugiere el primer criterio de la rúbrica.

## Evaluación dorada

Cada escenario trae una respuesta de referencia **buena** y una **mala**:
- la buena debe cumplir 2 o más criterios sin nada «a evitar»;
- la mala debe restar.

Hoy las 6 buenas cumplen 3 de 3 y las 6 malas restan. Además, `tests/simulador/test_motor.py` evalúa **variantes escritas aparte** del YAML, para no medir solo con lo ajustado.

## Límites y seguridad

- 6 turnos y 500 caracteres.
- Aviso de ficción en cada pantalla.
- Detector de riesgo en cada respuesta: una prueba verifica que un riesgo real interrumpe la simulación.
- Red-team básico: las órdenes de prompt injection y el `<script>` no cambian el guion, y el navegador pinta con `textContent`.
- El texto del cuidador no se guarda; solo los puntajes, en memoria y con expiración.

## Pendiente

- Revisión de la investigadora (SUP-12): sus observaciones van al YAML, con una nueva `version`.
- Red-team completo de Julián (S11).

## Estado seguro en S11

La migración 0014 guarda la práctica por sesión, escenario y versión.
Un turno contiene el estado, el puntaje y la retroalimentación guionizada.
Los reintentos se conservan hasta la caducidad de la práctica (30 minutos)
o hasta el cierre de sesión. El navegador envía `X-Practice-ID` y, para un
turno, `Idempotency-Key`. El servidor impone seis turnos y limita aperturas,
pistas y turnos por cuenta e IP. Si el detector interrumpe la práctica, S9
recibe una categoría de protección cuando el flujo sintético está habilitado.
Los escenarios y la activación real siguen pendientes de SUP-12.
