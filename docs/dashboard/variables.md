# Variables del tablero (S8, RC-14, RC-19, RC-20)

- **Dueños:**
  - Mariana: métricas, consultas y gráficas;
  - Julián: autorización por rol y cohorte, supresión revisada, auditoría de accesos, asistencia y export.
- **Código:**
  - `application/dashboard/metricas.py` (funciones puras);
  - `presentation/graficas.py` y `templates/tablero/` (SVG generado en el servidor);
  - `sinteticos/tablero.py` (fuente sintética).
- **Definiciones:** [metricas-adherencia.md](../datos/metricas-adherencia.md).

## Variable → cálculo → gráfica → permiso

| Variable de la investigadora | Cálculo | Gráfica | Quién la ve |
|---|---|---|---|
| RC-19.1 Tasa de respuesta a check-ins | `serie_semanal`: respondidos ÷ enviados por semana completa | Línea (serie 2, marcador cuadrado) | Facilitador de la cohorte (agregado) |
| RC-19.2 Frecuencia (días activos) | `serie_semanal`: días con evento activo ÷ (7 × personas) | Línea (serie 1, marcador circular) | Facilitador de la cohorte (agregado) |
| RC-19.3 Completitud | `embudo_completitud` y `resumen.completitud_pct` | Barras del embudo y cifra destacada | Facilitador de la cohorte (agregado) |
| RC-20.1 Asistencia sincrónica | `resumen.asistencia_pct`: asistencias ÷ (personas × sesiones programadas) | Cifra destacada | Facilitador de la cohorte |
| Estrés (SUP-03) | `distribucion_estres`: último check-in de cada persona, en tres bandas | Barras | Facilitador de la cohorte (agregado) |
| Actividad individual (RF-15) | `mapa_de_calor`: eventos activos por seudónimo y día, últimos 28 días | Mapa de calor de un tono, 5 niveles | **Solo el facilitador asignado**, con auditoría de cada acceso (Julián) |
| RC-22.1 Consultas por principio | `motor_ia.por_principio`: turnos con etiqueta por principio | Barras | Facilitador de la cohorte (agregado) |
| RC-22.2 Escalamiento | `motor_ia.escalamiento_pct`: turnos escalados ÷ turnos con modelo | Cifra destacada | Facilitador de la cohorte (agregado) |
| RC-22.3 Autonomía de la IA | `motor_ia.autonomia_pct`: turnos `agent` sin abstención ni escalado ÷ turnos con modelo | Cifra destacada | Facilitador de la cohorte (agregado) |
| RC-21.5 Sentimiento del micro-feedback | `distribucion_sentimiento`: etiquetas positivo, neutral y negativo, sin texto | Barras | Facilitador de la cohorte (agregado) |
| RC-19.4 Boosters | — | — | Fase 4 |
| RC-20.2 Retención | Semanas seguidas activas (derivada de RC-19.2) | Pendiente | — |

## Privacidad

- **Supresión k = 5:**
  - toda cohorte con menos de 5 personas se oculta entera;
  - una banda o escalón con 1 a 4 personas se rotula «Oculto: menos de 5 personas»;
  - los ceros sí se muestran.
- **Estrés en bandas:** los 5 niveles se agrupan en tres bandas (bajo, medio, alto) porque, con cohortes de 12 a 20 personas, casi todos los niveles quedarían suprimidos.
- **Seudónimos:** el tablero solo usa seudónimos (`P-0001`); nunca correo ni nombre.
- **Pendiente de Julián:** que el admin técnico no pueda ver filas individuales por ningún filtro (T-AGG).

## Decisiones de visualización

Siguen la guía de visualización del proyecto.

- **Colores:**
  - Paleta de datos propia: `dato-serie-1`, `dato-serie-2` y la rampa `dato-sec-1..5` en `design/tokens.json`.
  - Está validada con el script de la guía en tema claro y oscuro: banda de luminosidad, croma, separación para daltonismo ≥ 8 y contraste ≥ 3:1.
  - Los tonos de marca se rechazaron para datos: su croma es demasiado bajo y se leen grises.
- **Un solo eje:** las dos series son porcentajes de 0 a 100. Nunca se usa doble eje.
- **Identidad nunca solo por color:** cada serie tiene leyenda, etiqueta directa al final y su forma de marcador (círculo o cuadrado). Las barras llevan su valor escrito.
- **Tabla alternativa:** cada gráfica tiene «Ver como tabla» con los mismos datos.
- **Sin JavaScript ni librerías:** el SVG se genera en el servidor (CSP `'self'`). El hover es el `<title>` nativo de cada marca.
- **Solo semanas completas:** una semana en curso subcontaría los días activos, y las futuras no se dibujan en 0.

## Pruebas

- `tests/tablero/test_metricas.py`: cálculo a mano, supresión, bandas, embudo, mapa de calor y geometría.
- `tests/e2e/test_tablero.py`:
  - ninguna etiqueta del SVG se tapa con otra, en claro y oscuro;
  - 6 gráficas y 6 tablas;
  - una forma de marcador por serie.
  - Con `CRIANZAPP_CAPTURAS=<carpeta>` guarda capturas para revisarlas a ojo.
- Además, axe (WCAG 2.2 AA) corre sobre `/_tablero`. La prueba de accesibilidad ahora falla si una página responde 500; antes, axe habría revisado la página de error sin avisar.
