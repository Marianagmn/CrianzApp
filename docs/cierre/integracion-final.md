# Ensayo de integración definitiva

## Estado y autorización

GitHub mostraba `main` en `683aecd` con #54 fusionado. #55–#58 y #64
seguían en borrador. Los cinco PR de Mariana seguían abiertos con revisión
requerida. El ensayo local preserva todas las puntas y el historial de
autoría, incluida la actualización `bed300d` de #55. La rama de revisión
definitiva se prepara cuando los cambios aprobados de Mariana estén en
`main`. La aprobación, fusión y publicación de versiones corresponden a
sus responsables.

| PR | Aporte conservado y verificado |
|---|---|
| #59 | Corte preliminar 0.9.0 y matriz histórica. Se agregó el estado del ensayo sin mover el corte original. |
| #60 | Huecos entre semanas y mensaje si todas están ocultas. Se preservaron ambas pruebas con supresión complementaria. |
| #61 | Arquitectura, auditoría histórica y plan. Se agregó la clasificación A1–A10 actual. |
| #62 | Configuración IANA y fecha del estudio. Se propagó a períodos y agenda de la implementación persistente. |
| #63 | Gunicorn con un proceso y cuatro hilos, unido a puerto configurable, IPv6 y logs redactados. El presupuesto de aplicación sigue vigente. |

## Controles añadidos

- 0018 acota y audita la consulta de cuentas, protege cambios del alcance
  y conserva el rechazo de reinscripción y el tratamiento conservador de
  grants de equipo vencidos. Mariana y Julián acordaron D1–D6. D7/D8 quedan
  sujetos a la institución. [Ingreso al estudio](../seguridad/inscripcion-participantes.md).
- 0019 usa la zona configurable en la tarea de inactividad. El día y la
  semana locales se calculan desde instantes con zona. 0021 aplica la
  agenda de envío simulada con consentimiento y caducidad.
- 0020 habilita el seguimiento individual de solicitudes de acceso,
  corrección, retiro y supresión en la demo. Mantenimiento registra
  la remisión. La resolución y su propagación dependen del procedimiento
  institucional. [Matriz de permisos](../seguridad/matriz-permisos.md).
- El respaldo de PostgreSQL y el volumen editorial comparte manifiesto
  firmado. Una copia alterada fue rechazada. Se verificaron bytes y hash
  de un PNG cargado por la API, esquema 0021 y permisos del destino.
  RPO observado de 0,640 s y RTO observado de 1,134 s, en laboratorio.
  [Recuperación](../operacion/respaldo-y-recuperacion.md).

## Demostración reproducible

Usar PostgreSQL 16 local sintético con `crianzapp_app` y `crianzapp_operador`.
Con la venv del proyecto y una URL local de mantenimiento autorizada:

```sh
python scripts/demo/servir_demo.py --servidor "$CRIANZAPP_PRUEBAS_DATABASE_URL" --integral --invitaciones 8
```

El servidor crea su propia base marcada y volumen temporal. El buzón
sintético y la consola permiten usar los puntos de entrada de la aplicación.
La semilla carga el catálogo y módulos de ejemplo. Las cuentas y
respuestas se crean en la aplicación. Usar un correo distinto por rol.

| Rol | Recorrido |
|---|---|
| Cuidador | Registrar, verificar, inscribir por consola, ingresar y aceptar finalidades. Recorrer caracterización, biblioteca, check-ins, asistente simulado, práctica, gimnasio, muro, cuestionarios y solicitudes de privacidad. |
| Operador | Consola `inscribir`, `facilitador`, `trasladar` y `retirar`. Reingresar tras cambios de privilegios y verificar revocación. |
| Facilitador | Con grant de cohorte, revisar agregados y asistencia. Con grant por participante, consultar vista y señales asignadas. |
| Equipo editorial y moderación | Consola `equipo <correo> <rol>`. Cargar recurso y crear borrador, enviar, revisar, aprobar, publicar y retirar con distintas cuentas. Moderar bajo el rol correspondiente. |
| Investigadora | Asignar `researcher`, reingresar, comprobar agregados y obtener el permiso de exportación del estudio sintético. Programar un cuestionario con `instrumento nps C-01`. |

El recorrido multirrol registra y verifica cuentas por API y usa la consola
para inscripción, roles, instrumento, traslado y retiro. Comprueba un
check-in, el asistente simulado, asistencia, flujo editorial con subida,
cuestionario y exportación. Chromium y axe-core recorren las pantallas
del cuidador. La suite separada comprueba señales, vista asignada,
moderación y operaciones concurrentes con retirada de consentimiento.
El flujo de requisitos y el alcance de seguridad se detallan en la
[trazabilidad](../requisitos/04-trazabilidad-v1.md#6-ensayo-de-integración-definitivo)
y la [revisión interna](../seguridad/pentest-2.md).

## Revisión y cierre

1. Julián y Mariana revisan #59–#63 y la propietaria integra los cambios
   aprobados. Validar que cada punta o árbol equivalente está en `main`.
2. Preparar `integration/final-s4-s16` desde ese `main`, conciliar
   diferencias de squash y verificar que los requisitos del ensayo siguen
   cubiertos. Publicar un PR final y pedir revisión a Marianagmn.
3. Confirmar los nueve checks sobre el commit publicado, la matriz de
   privilegios y el ruleset de `main`. Verificar el contenido ya integrado
   en `main` antes de cerrar los PR originales.
4. Para el cierre académico, acordar el alcance sintético y dejar en la tesis
   las mediciones del commit final, requisitos condicionados, usabilidad,
   demos y actas pendientes. El tag requiere revisión y autorización.
5. Para el piloto, cerrar aval, retención y custodia D7/D8, licencias,
   módulos y textos, SUP-01/05/08/09/10/11/12/17/18/20, ADR-010 y ADR-011,
   rotación, correo, cobertura de escalamiento, pruebas con corpus y
   validación de Railway. Mantener las guardas hasta aprobar cada función.

[Lista de publicación](publicacion-v1.md) ·
[Estado del plan](../plan/estado.md) ·
[A1–A10](../auditoria/auditoria-integral.md#10-revisión-de-a1a10-en-el-ensayo)

## Último cierre del alcance técnico

La rama local `integration/final-s4-s16` parte de `0d77763` con una
referencia de respaldo en Git. Alembic 0022 agrega RF-13. Se pueden
registrar solicitudes voluntarias, consultar su estado, asignarlas
dentro del alcance individual y cerrarlas. La demo añade el envío y
el cierre en Chromium con dos sesiones. Los resultados de GitHub
Actions de los PR originales corresponden a sus propias puntas.
El resultado de esta rama se verifica localmente hasta que
#59–#63 entren a `main` y se pueda publicar el PR definitivo.

RF-20 mantiene el registro, seguimiento y remisión de derechos
del titular. La atención real de RF-13 y la resolución de RF-20
requieren el procedimiento institucional. Para el piloto también
se mantienen guardas y los pendientes de licencias, corpus, rotación,
correo, WhatsApp, Ragas, usabilidad, Railway, demos y actas.
