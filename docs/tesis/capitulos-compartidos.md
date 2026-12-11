# Capítulos compartidos — arquitectura, resultados y conclusiones

> Mariana y Julián escriben juntos estos capítulos. Cada viñeta enlaza la fuente de verdad.

## Arquitectura

- Monolito modular Flask con capas y raíz de composición única: [08-arquitectura-implementada](../arquitectura/08-arquitectura-implementada.md), con diagramas de contexto, contenedores, capas, flujos y ER.
- Decisiones: ADR-001..011 y por qué cada una escala (tabla de §7 de 08).
- Seguridad por diseño, método, discusión y limitaciones en el [capítulo de seguridad y privacidad](capitulo-seguridad-y-privacidad.md).
- Privacidad: identidad separada del seudónimo, supresión complementaria y corte fijo, sin transcripciones (ADR-005, ADR-010).
- Fase 4 detrás de banderas (ADR-008).

## Resultados

- IA: [evaluacion-final](../ia/evaluacion-final.md).
- Accesibilidad: axe-core WCAG 2.2 AA en todas las páginas, tema claro y oscuro, y 375 px; pruebas de teclado y CLS.
- Seguridad y privacidad. [Resultados y alcance de la validación](capitulo-seguridad-y-privacidad.md#resultados).
- Usabilidad: [usabilidad](../validacion/usabilidad.md), §6 (al aplicar la prueba).
- Calidad. Pruebas, cobertura y estado de los controles en el [estado del plan](../plan/estado.md).

## Conclusiones

- Respecto a los objetivos de la investigadora (OE-4, OE-6, OE-8): qué variables se pueden medir hoy y cuáles dependen del piloto.
- Lo que aprendimos de llevar un prototipo de IA a un sistema con garantías: verificar en código lo que el modelo promete.
- Trabajo futuro, con la lista de pendientes del [estado del plan](../plan/estado.md).

El ensayo posterior conserva el resultado de S16 e incorpora la trazabilidad
de RC, RF, RNF y los objetivos de investigación. [Verificación de integración](../cierre/integracion-final.md).

La [integración definitiva](../cierre/integracion-final.md) incorpora
apoyo voluntario sintético y su validación por roles.
