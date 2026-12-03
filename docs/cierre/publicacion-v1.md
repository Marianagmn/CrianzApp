# Lista de publicación de la v1.0.0

El tag se crea **después** de fusionar todo en `main`. No se etiqueta una rama.

**Versión preliminar.** El borrador [#59](https://github.com/Marianagmn/CrianzApp/pull/59) documenta el corte 0.9.0. GitHub no muestra el tag en el corte comprobado. [Trazabilidad](../requisitos/04-trazabilidad-v1.md).

## Antes del tag

El ensayo de revisión usa datos sintéticos y llega a Alembic `0022`.
Cada borrador se revisa e integra después de su base. Las evidencias
de las corridas y las guardas constan en el [estado del plan](../plan/estado.md).

- [x] #38 fusionado en `main` (`bae359e`).
- [x] PR de integración S4–S16 fusionado (#53, `123398e`; ver [integración](../plan/integracion-s4-s16.md)) y PR originales #37 y #39–#52 cerrados con un enlace a él.
- [x] Línea base posintegración #54 fusionada en `683aecd`.
- [ ] CI en verde en `main` con nueve checks y ruleset verificado por la propietaria. [Procedimiento](../seguridad/gobierno-repositorio.md#controles-obligatorios-después-de-la-integración).
- [ ] `PENDIENTES_DE_CONTROLES` (`aplicacion.py`) vacío, o la pieza que siga en él declarada fuera de la v1.0.
- [ ] Revisión e integración autorizada de #59–#63, con evidencia de incorporación a `main`.
- [ ] Inscripción sintética y permisos de operador revisados e integrados (#55).
- [ ] Backend y seguridad de S5–S6 (#56), S7–S8 (#57) y S9–S10 (#58) revisados e integrados.
- [ ] S11–S16 revisado e integrado (#64), con una sola cabeza de Alembic. Incluye simulador, gimnasio, muro, boosters, revisiones de seguridad, restauración, operación y documentación.
- [ ] Validar Railway en el entorno autorizado. Confirmar proyecto y presupuesto, secretos, TLS, CIDR de proxies, dominio, roles, copias, alertas y registros. [Preparación](../operacion/railway.md).
- [ ] Aprobar el flujo humano de RF-13, cobertura, canales y plazos de respuesta.
- [ ] Aprobar el procedimiento de resolución de RF-20, incluidos responsable, retención, vías de revisión y copias.
- [ ] Cerrar rotación de credenciales, custodia, retención y autorización para correo y canales reales.
- [ ] Aval institucional, aprobaciones de ADR-010 y ADR-011 y condiciones de activación según la función.
- [ ] Hallazgos de usabilidad de severidad 3–4 corregidos ([usabilidad](../validacion/usabilidad.md)).
- [ ] Actas de las demos 1 a 4 completas y firmadas, o con lo pendiente explícito.
- [ ] Textos BORRADOR reemplazados por los aprobados, o la etiqueta visible si siguen pendientes: consentimientos (SUP-17), caracterización (SUP-05), escenarios (SUP-12), escalas (SUP-01, SUP-10) muro (SUP-11), escalamiento (SUP-18) y corpus (SUP-20).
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
