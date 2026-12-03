# SUP-18 · Protocolo de escalamiento humano en borrador

S9 implementa una cola sintética. El protocolo necesita aval institucional,
responsables designados, custodia, horarios, plazos de atención y revisión
de rutas de ayuda antes de abrir el servicio a participantes.

## Disparadores y protección del dato

- Riesgo detectado en el asistente simulado. Se registra solo participante
  seudonimizado, estudio, cohorte, categoría, origen y fechas de la cola.
  El asistente conserva el mensaje de orientación de su detector.
- Estrés de nivel 5 una vez o dos respuestas consecutivas de nivel 4 o 5
  de la misma cohorte. Las ofertas omitidas se excluyen. La señal y la
  respuesta comparten transacción, de modo que el fallo permite reintentar.
- Siete días sin evento activo durante la cohorte. Es seguimiento, con una
  señal por episodio. Los disparadores SUP-03 y SUP-04 siguen provisionales.
- La cola oculta los datos cuando se pierde la asignación, la pertenencia
  o el consentimiento vigente. Los eventos de auditoría guardan el ID
  de la señal y la transición. Los registros carecen de pregunta, respuesta
  y narrativa.

## Equipo y respuesta

En pruebas, solo facilitadores explícitamente asignados al participante pueden
consultar la cola y tomar una señal libre. La persona que la toma marca la
revisión y el cierre. Se registra el tiempo entre recepción y revisión.
Retirar el grant de quien tomó una señal permite que otro facilitador
autorizado la tome. La cuenta técnica y el operador carecen de acceso a la cola.
Los canales reales de contacto y el procedimiento de guardia están pendientes.

El mensaje informa si el registro pudo guardarse. Mientras el horario sea
desconocido, se muestra que la atención humana no está confirmada. El
formateador contempla dentro y fuera de horario cuando reciba una franja
validada. El texto nunca promete que alguien haya leído la señal.

## Ejecución sintética de inactividad

Programar una ejecución diaria por estudio en el entorno sintético con el
rol de operador y sus secretos de prueba. Este comando imprime un total:

```sh
flask --app crianzapp estudio senales-inactividad --estudio UUID --operador CORREO_SINTETICO
```

Repetir o solapar ejecuciones no duplica episodios. La falla de la tarea
debe quedar visible en los logs del programador y permite reintento.
El calendario de producción y el responsable de atender fallos son
pendientes de SUP-18.
