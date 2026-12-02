# Tablero del estudio (S8)

RFC de operación sintética. El tablero PostgreSQL se activa con
`CRIANZAPP_TABLERO_POSTGRES=true` en desarrollo o pruebas. El entorno
de pruebas admite los consentimientos sintéticos. Staging y producción
mantienen la guarda hasta validar el informe y contar con aval para el piloto.

## Acceso y asistencia

- El facilitador con grant de cohorte consulta agregados y marca asistencia en
  sesiones realizadas de esa cohorte. La elegibilidad se verifica contra la
  pertenencia histórica en la fecha de la sesión y los consentimientos
  vigentes. La corrección se audita.
- El facilitador asignado consulta solo el mapa de actividad de la persona
  vigente dentro de su alcance. Se audita cada consulta individual.
- El administrador técnico requiere un alcance de cohorte explícito en
  `dashboard_admin_scope`, administrado por el rol de mantenimiento, además
  de su grant. La investigadora con grant de estudio consulta los agregados de
  ese estudio. La exportación de investigación RF-16 se implementa en S10.
- La persona cuidadora carece de acceso. Se usa 404 para recursos ajenos.
  Las operaciones consultan la vigencia de la sesión y del grant. El
  catálogo de consentimientos se revalida en la transacción.

## Publicación y supresión

El informe se congela una vez por cohorte sobre las semanas programadas,
después de un día de margen para asistencia. HTML y CSV leen el mismo
informe. Los filtros aceptan cohortes autorizadas y, para una vista
individual, el identificador asignado. El servidor rechaza fechas,
subtotales personalizados y combinaciones arbitrarias de filtros. Si cambia
la población elegible o la evidencia de consentimiento, retira el informe
completo de las consultas. La misma cohorte no obtiene una segunda versión.

Cada semana usa la población con pertenencia en algún momento de esa
semana. La tasa del check-in atribuye la respuesta a la fecha de su oferta.
Incluye respuestas recibidas hasta el último día del programa; las que
entran más tarde conservan el registro de S7 y quedan fuera del informe
congelado. El denominador de ruta usa el catálogo publicado cuando se
crea el informe.

- Cada porcentaje semanal exige apoyo en ambos lados, con un mínimo de
  cinco personas por lado. El denominador semanal queda oculto.
- El embudo revisa las diferencias entre escalones. Si una diferencia
  identifica un grupo pequeño, se ocultan los escalones y el resumen de
  completitud.
- Estrés y sentimiento se contabilizan por persona y revisan también el
  grupo sin dato. Los indicadores del asistente se ocultan en conjunto
  si combinaciones de principio, escalamiento y autonomía tienen poco
  apoyo por persona.
- El CSV contiene únicamente agregados publicados, se descarga sin caché
  y protege las celdas activas. El reporte anterior no se puede revocar
  fuera de la aplicación. La visibilidad de participantes y los cruces
  con conocimiento externo conservan riesgo de inferencia. La política
  es provisional y requiere revisión para el piloto.

La migración 0011 conserva permisos explícitos. Las funciones de consulta
de pertenencia y turnos devuelven datos seudonimizados y aplican los
grants sin conceder lectura directa del vínculo de identidad ni de los
turnos del asistente.
