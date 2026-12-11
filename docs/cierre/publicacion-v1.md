# Lista de publicación de la v1.0.0

El tag se crea **después** de fusionar todo en `main`. No se etiqueta una rama.

**Versión preliminar.** [#59](https://github.com/Marianagmn/CrianzApp/pull/59) documentó el corte 0.9.0 en `main`. La consulta del 10 de diciembre de 2026 devolvió 404 para el tag `v0.9.0`. [Trazabilidad](../requisitos/04-trazabilidad-v1.md).

## Antes del tag

La integración consolidada usa datos sintéticos y llega a Alembic `0022`. Las evidencias y las guardas constan en el [estado del plan](../plan/estado.md).

- [x] #38 fusionado en `main` (`bae359e`).
- [x] PR de integración S4–S16 fusionado (#53, `123398e`; ver [integración](../plan/integracion-s4-s16.md)) y PR originales #37 y #39–#52 cerrados con un enlace a él.
- [x] Línea base posintegración #54 fusionada en `683aecd`.
- [ ] CI en verde en `main` con nueve checks y ruleset verificado por la propietaria. [Procedimiento](../seguridad/gobierno-repositorio.md#controles-obligatorios-después-de-la-integración).
- [ ] `PENDIENTES_DE_CONTROLES` (`aplicacion.py`) vacío, o la pieza que siga en él declarada fuera de la v1.0.
- [x] #59–#63 fusionados en `main` hasta `e819cc5`.
- [ ] Revisar y fusionar el PR definitivo con #55–#58 y #64. Verificar una sola cabeza de Alembic, el árbol aprobado y nueve checks en `main`. Cerrar los originales después de esa comprobación.
- [ ] Validar Railway en el entorno autorizado. Confirmar proyecto y presupuesto, secretos, TLS, CIDR de proxies, dominio, roles, copias, alertas y registros. [Preparación](../operacion/railway.md).
- [ ] Aprobar el flujo humano de RF-13, cobertura, canales y plazos de respuesta.
- [ ] Aprobar el procedimiento de resolución de RF-20, incluidos responsable, retención, vías de revisión y copias.
- [ ] Cerrar rotación de credenciales, custodia, retención y autorización para correo y canales reales.
- [ ] Aval institucional, aprobaciones de ADR-010 y ADR-011 y condiciones de activación según la función.
- [ ] Hallazgos de usabilidad de severidad 3–4 corregidos ([usabilidad](../validacion/usabilidad.md)).
- [ ] Actas de las demos 1 a 4 completas y firmadas, o con lo pendiente explícito.
- [ ] Textos BORRADOR reemplazados por los aprobados, o la etiqueta visible si siguen pendientes: consentimientos (SUP-17), caracterización (SUP-05), escenarios (SUP-12), escalas (SUP-01, SUP-10), muro (SUP-11), escalamiento (SUP-18) y corpus (SUP-20).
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
- [ ] Capítulos de la tesis ([IA y visualización](../tesis/capitulo-ia-visualizacion.md), [seguridad y privacidad](../tesis/capitulo-seguridad-y-privacidad.md), [compartidos](../tesis/capitulos-compartidos.md)).
