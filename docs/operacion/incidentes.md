# Runbook de monitoreo e incidentes

## Detección

- El health check de despliegue usa `/health/ready`. Para monitoreo
  continuo programar `scripts/operacion/sonda.py` contra el URL HTTPS
  autorizado de esa ruta, con un periodo inicial de un minuto. La sonda
  registra estado HTTP y latencia, y sale con error cuando falla.
- Umbrales propuestos para revisar con el equipo. Tres sondas seguidas
  fuera de 200, 5xx sostenidos, fallos de señales o ausencia de respaldo
  reciente. Registrar URL de salud y canal de alerta sin cuerpos,
  etiquetas de persona, referencias de identidad o enlaces de boosters.
- Identificar la revisión, hora, código HTTP y `X-Request-ID`. Los logs
  web usan método, ruta redactada, estado, duración y correlación.

## Contención y recuperación

1. Confirmar alcance y rol de la persona que responde. Suspender la pieza
   afectada mediante su guarda o retirar acceso al despliegue cuando aplique.
2. Preservar evidencia de auditoría bajo custodia, con fechas y correlación.
   Revocar sesiones y rotar credenciales que puedan estar afectadas.
3. Si el fallo es de esquema, revisar la revisión de Alembic y el log
   del servicio de migraciones con su propia cuenta. Para corrupción,
   ensayar la recuperación en un destino desechable y verificar ACL.
4. Repetir la prueba del control, health checks y casos de regresión.
   Registrar el alcance, medidas y seguimiento con la investigadora y
   el responsable de operación. El envío de comunicaciones depende de su aval.

El equipo y las rutas externas de notificación se designan antes de operar.
[Recuperación](respaldo-y-recuperacion.md) y [preparación de Railway](railway.md).
