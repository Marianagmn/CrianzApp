# Lista de publicación de la v1.0.0

El tag se crea **después** de fusionar todo en `main`. No se etiqueta una rama.

**Versión preliminar:** la [v0.9.0](https://github.com/Marianagmn/CrianzApp/releases/tag/v0.9.0) congela la base integrada mientras esta lista no está completa. Estado de cada requisito: [trazabilidad](../requisitos/04-trazabilidad-v1.md).

## Antes del tag

- [x] #38 fusionado en `main` (`bae359e`).
- [x] PR de integración S4–S16 fusionado (#53, `123398e`; ver [integración](../plan/integracion-s4-s16.md)) y PR originales #37 y #39–#52 cerrados con un enlace a él.
- [ ] CI en verde en `main`: ruff, pytest (PostgreSQL), mypy, bandit, pip-audit, gitleaks, e2e y docker; los tres últimos, marcados como obligatorios por la propietaria.
- [ ] `PENDIENTES_DE_CONTROLES` (`aplicacion.py`) vacío, o la pieza que siga en él declarada fuera de la v1.0.
- [ ] Partes de Julián de S5 a S16 fusionadas:
  - flujo editorial;
  - controles del asistente;
  - API de check-ins, instrumentos y gimnasio;
  - SafetySignal;
  - moderación;
  - enlaces HMAC;
  - pentests, SBOM y restauración.
- [ ] Hallazgos de usabilidad de severidad 3–4 corregidos ([usabilidad](../validacion/usabilidad.md)).
- [ ] Actas de las demos 1 a 4 completas y firmadas, o con lo pendiente explícito.
- [ ] Textos BORRADOR reemplazados por los aprobados, o la etiqueta visible si siguen pendientes: consentimientos (SUP-17), caracterización (SUP-05), escenarios (SUP-12), escalas (SUP-01, SUP-10) y muro (SUP-11).
- [ ] Re-medición con Ragas, o pendiente declarado en la tesis.
- [ ] CHANGELOG: mover lo de «Sin publicar» a `[1.0.0] — AAAA-MM-DD`.

## Tag

```bash
git switch main && git pull --ff-only
git tag -a v1.0.0 -m "CrianzApp 1.0.0"
git push origin v1.0.0
```

## Después

- [ ] Video y presentación ([guion](video-y-presentacion.md)).
- [ ] Retrospectiva ([plantilla](retrospectiva.md)).
- [ ] Capítulos de la tesis ([IA y visualización](../tesis/capitulo-ia-visualizacion.md), [compartidos](../tesis/capitulos-compartidos.md)).
