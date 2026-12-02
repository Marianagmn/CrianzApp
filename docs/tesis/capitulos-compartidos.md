# Capítulos compartidos (esqueleto) — arquitectura, resultados y conclusiones

> Mariana y Julián escriben juntos estos capítulos. Cada viñeta enlaza la fuente de verdad. «(J)» marca lo que redacta Julián.

## Arquitectura

- Monolito modular Flask con capas y raíz de composición única: [08-arquitectura-implementada](../arquitectura/08-arquitectura-implementada.md), con diagramas de contexto, contenedores, capas, flujos y ER.
- Decisiones: ADR-001..011 y por qué cada una escala (tabla de §7 de 08).
- Seguridad por diseño (J): sesiones opacas (ADR-009), CSP con nonce, autorización por alcance con 404, auditoría sin contenido y roles de base de datos separados.
- Privacidad: identidad separada del seudónimo, supresión k=5, sin transcripciones (ADR-005, ADR-010).
- Fase 4 detrás de banderas (ADR-008).

## Resultados

- IA: [evaluacion-final](../ia/evaluacion-final.md).
- Accesibilidad: axe-core WCAG 2.2 AA en todas las páginas, tema claro y oscuro, y 375 px; pruebas de teclado y CLS.
- Seguridad (J): pentests 1 y 2, ASVS nivel 2, simulacro de restauración y SBOM.
- Usabilidad: [usabilidad](../validacion/usabilidad.md), §6 (al aplicar la prueba).
- Calidad: número de pruebas, cobertura y CI con 5 controles obligatorios.

## Conclusiones

- Respecto a los objetivos de la investigadora (OE-4, OE-6, OE-8): qué variables se pueden medir hoy y cuáles dependen del piloto.
- Lo que aprendimos de llevar un prototipo de IA a un sistema con garantías: verificar en código lo que el modelo promete.
- Trabajo futuro, con la lista de pendientes del [estado del plan](../plan/estado.md).
