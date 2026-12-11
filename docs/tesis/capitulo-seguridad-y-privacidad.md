# Seguridad y privacidad

## Diseño y alcance

CrianzApp acompaña un programa de parentalidad y registra indicadores de adherencia para el estudio. El diseño separa la identidad de la cuenta, la participación seudonimizada y los accesos del equipo. Define el alcance del prototipo con datos sintéticos y mantiene las funciones del piloto sujetas a consentimiento, permisos y aval institucional. [Arquitectura implementada](../arquitectura/08-arquitectura-implementada.md), [custodia de identidad](../seguridad/custodia-identidad.md).

La aplicación usa Flask y Jinja en un monolito modular, PostgreSQL 16 para datos transaccionales y SQLAlchemy y Alembic para persistencia y migraciones. La presentación comprueba la sesión opaca y CSRF. La autorización combina roles, pertenencia, asignación y finalidad de consentimiento. Las operaciones críticas vuelven a comprobar el alcance y la vigencia dentro de la transacción. El rol web, el de migraciones y el operador tienen permisos diferenciados. Los eventos de auditoría registran acción, objeto, resultado y correlación. [Matriz de permisos](../seguridad/matriz-permisos.md), [permisos de PostgreSQL](../seguridad/permisos-bd.md).

## Método de validación

Se partió del modelo STRIDE y se seleccionaron controles aplicables de OWASP ASVS 5.0, OWASP Top 10 y OWASP Top 10 for LLM Applications. Los casos sintéticos cubrieron accesos autorizados y ajenos, retirada de consentimiento, contención en la base, vencimientos, repetición de solicitudes, filtraciones y límites. Se ejecutaron pruebas de dominio, PostgreSQL 16 con roles reales, recorridos Chromium con Playwright y comprobaciones con axe-core. Las revisiones internas incluyeron ZAP Baseline pasivo en Docker y comprobaciones manuales en el código y la configuración. [Modelo de amenazas](../seguridad/modelo-amenazas.md), [revisión interna 1](../seguridad/pentest-1.md), [revisión interna 2](../seguridad/pentest-2.md).

| Control | Evidencia observada | Alcance de la evidencia |
|---|---|---|
| Inscripción y biblioteca | Retiro y traslado revocan accesos. La publicación necesita revisión independiente, usa almacenamiento privado y conserva versiones aprobadas inmutables. | Cuentas, archivos y contenidos sintéticos con PostgreSQL y Chromium. |
| Asistente y escalamiento | Cuotas antes de llamar a herramientas, redacción, destinos permitidos y presupuesto temporal. La cola conserva una categoría y metadatos mínimos. La transacción registra los cambios de estado. | Proveedores dobles, ejemplos sintéticos de inyección directa e indirecta y cola sin cobertura humana real. |
| Adherencia y tablero | El servidor genera telemetría y ofertas. El tablero limita acceso y congela un corte por cohorte con supresión complementaria. | Casos de celda pequeña, grupos complementarios y retirada de consentimiento. |
| Evaluación y exportación | Ventanas e instrumentos versionados, puntuación en servidor, permiso de exportación revocable y protección CSV. | Resultados sintéticos, sesión reciente y alcance de investigación. |
| Práctica y comunidad | Turnos, intentos y clics idempotentes. El muro muestra publicaciones aprobadas. Los enlaces vencen y su token se redacta en Gunicorn. | Simulador guionizado y canal simulado. Verificación del borde externo pendiente. |
| Operación | Respaldo cifrado y firmado, con restauración real en destino desechable y rechazo de la copia alterada. | Verificación de Alembic 0017, una fila sintética y los permisos del esquema. |

## Resultados

En el commit `4f83b0f` pasaron **1.165 pruebas locales** con PostgreSQL 16 y Chromium. Se ejecutaron 1.027 pruebas sin navegador y 138 E2E. Se conservaron 16 omisiones justificadas por el corpus privado SUP-20. La cobertura combinada del paquete fue **89 %**. Los nueve jobs de GitHub pasaron y publicaron el SBOM CycloneDX 1.4 de 50 componentes Python de runtime. [CI](https://github.com/Marianagmn/CrianzApp/actions/runs/47001381899), [Seguridad](https://github.com/Marianagmn/CrianzApp/actions/runs/47001385670).

ZAP informó **60 reglas aprobadas, dos observaciones informativas y cero alertas o fallos** en la revisión pasiva de S14. En el ensayo de restauración, la diferencia entre marcas de la base de origen y recuperada dio un **RPO observado de 2,679 s**. El tiempo hasta completar la restauración y verificar el esquema, una fila y sus permisos dio un **RTO observado de 3,194 s**. Docker comprobó PostgreSQL 16, el rol de migraciones, disponibilidad HTTP 200 y ejecución con UID 10001. [Restauración](../operacion/respaldo-y-recuperacion.md), [preparación de Railway](../operacion/railway.md).

## Discusión y limitaciones

La seudonimización reduce la exposición de identidad y exige custodia del vínculo de reidentificación. La supresión protege celdas pequeñas y sus complementos dentro del corte publicado. La repetición de informes puede revelar diferencias de composición. El diseño reduce esa vía con un corte y deja como riesgos residuales la información auxiliar, la composición entre informes y los futuros cambios de población. La retención y custodia deben definirse antes de operar. [Privacidad del tablero](../seguridad/tablero.md), [diccionario de datos](../datos/diccionario.md).

Las pruebas respaldan el comportamiento en escenarios definidos por el equipo. La evaluación de Ragas con corpus autorizado, la muestra real de sentimiento y la prueba de usabilidad siguen pendientes. También quedan la validación de escenarios, licencias de instrumentos y protocolos de moderación y escalamiento. El uso real requiere SUP-01, 05, 10, 11, 12, 17, 18 y 20 según la función, las decisiones de custodia y retención, la revisión de ADR-010 y ADR-011 y la rotación de las credenciales externas. La disponibilidad y el RPO/RTO de un entorno Railway requieren medición tras un despliegue autorizado. [Evaluación de IA](../ia/evaluacion-final.md), [usabilidad](../validacion/usabilidad.md), [estado del plan](../plan/estado.md).

## Conclusiones

El prototipo permite verificar de extremo a extremo inscripción, adherencia, atención de señales, práctica y exportación seudonimizada con datos sintéticos. PostgreSQL concentra la integridad de los cambios, la autorización acota el acceso y las pruebas reproducen los recorridos desde el navegador hasta la base. La evidencia permite describir qué variables están instrumentadas para OE-4, OE-6 y OE-8. Medir esos objetivos en participantes requiere el piloto aprobado y sus instrumentos. [Capítulos compartidos](capitulos-compartidos.md).

## Verificación posterior del ensayo

La conciliación con los PR de Mariana conserva el corte anterior como
evidencia. El ensayo añadió registro y remisión de solicitudes RF-20,
aplicó la zona del estudio y restauró en PostgreSQL los metadatos y el
volumen editorial asociado. Se verificaron un recurso cargado por la API,
su hash, el esquema 0021, permisos y rechazo de una copia alterada.
Esta medición de laboratorio observó RPO de 0,640 s y RTO de 1,134 s.
[Resultados y límites](../cierre/integracion-final.md).

La rama de cierre distingue el apoyo voluntario (RF-13), las señales de
protección y las solicitudes de derechos (RF-20). Los dos flujos de
solicitudes están acotados a la demostración sintética. La atención y
resolución institucional quedan condicionadas a sus procedimientos.
[Informe de cierre](../cierre/integracion-final.md).
