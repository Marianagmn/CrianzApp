# Datos sintéticos

- **Dueña:** Mariana · **Semana:** S4 · **Código:** `src/crianzapp/sinteticos/`
- **Por qué:** hasta tener el aval de ética, **solo se trabaja con datos sintéticos** (SUP-19). Este generador los produce para todo el proyecto.

```bash
python -m crianzapp.sinteticos --semilla 42 --cohortes 3 --por-cohorte 12 --semanas 12 --salida data/sinteticos.json
```

Sin `--salida` solo imprime un resumen. `data/` está en `.gitignore`: los datos se regeneran, no se versionan.

## Qué genera

| Entidad | Campos | Para qué |
|---|---|---|
| Cohorte | `cohorte_id`, `inicio`, `semanas`, `facilitador_id` | Permisos por cohorte (S4) y filtros del dashboard (S8) |
| Sesión del programa | `sesion_id`, `cohorte_id`, `semana`, `fecha`, `principio` | Calendario semanal; principio rotando Conexión → Empoderamiento → Corrección |
| Participante | `participant_id` (seudónimo `P-0001`), `cohorte_id`, `perfil` y la caracterización **por rangos** (SUP-05), con los mismos códigos de `recursos/onboarding/caracterizacion.yaml` (p. ej. `r25_34`, `abuela_abuelo`) | Cuentas A/B para las pruebas negativas de Julián, onboarding y dashboard |
| Evento | `inicio_sesion`, `checkin_enviado`, `checkin_respondido` (estrés 1-5), `modulo_completado`, `practica_hogar`, `booster_enviado`, `booster_clic` | Variables RC-19.1 a RC-19.4 |
| Asistencia | una por participante y sesión, marcada «por el facilitador» (SUP-07) | RC-20.1 |

**Nunca** genera nombres, correos, teléfonos, documentos, direcciones ni fechas de nacimiento. Una prueba lo verifica sobre el JSON completo.

## Perfiles de adherencia

| Perfil | Proporción | Días activos/semana | Responde check-ins | Particularidad |
|---|---:|---:|---:|---|
| Comprometido | 45 % | 3-6 | 90 % | Estrés bajo |
| Irregular | 35 % | 1-3 | 55 % | Estrés medio |
| Abandono | 20 % | 2-4 | 60 % | Deja de participar entre la semana 3 y la 6, y su estrés sube |

Con esto, cada métrica y cada alerta tiene casos que la disparan:
- **RC-19.1:** la tasa de respuesta es distinta según el perfil.
- **SUP-04:** quien abandona pasa más de 7 días sin actividad.
- **SUP-03:** hay check-ins con estrés de 4 o 5.

Las proporciones son supuestos del equipo para probar, **no** una predicción del estudio.

## Reglas que respeta

- Como máximo un check-in al iniciar sesión por día (SUP-02); se puede omitir.
- Escala de estrés de 1 a 5 (SUP-03).
- Cohortes escalonadas cada dos semanas, con sesión sincrónica los miércoles.
- La misma semilla produce exactamente los mismos datos, para que una prueba o una gráfica sean reproducibles.

## Cargar el programa en la base (S4)

```bash
flask --app crianzapp:create_app sembrar-programa --semilla 42
```

Crea las cohortes y sesiones en `program_cohort` y `program_session` (migración 0005) bajo un estudio sintético fijo (`ESTUDIO_SINTETICO`). Los UUID salen de `uuid5` sobre el código, así que sembrar dos veces deja lo mismo. Se niega fuera de desarrollo y pruebas, y debe correrse con el rol de migraciones: el rol de la app solo puede leer el catálogo.

Una prueba exige que los perfiles sintéticos pasen la validación del esquema real, para que los códigos del generador y del YAML no se separen.

## Contenido de ejemplo (S5)

`flask sembrar-contenido` publica los tres micro-módulos de ejemplo de `sinteticos/contenido_ejemplo.py` ([guía editorial](../contenido/guia-editorial.md)). También es idempotente y solo funciona en desarrollo y pruebas.

## Pendiente

- Cargar los eventos de actividad cuando existan sus tablas (S6–S7).
- Ajustar la caracterización cuando la investigadora firme SUP-05: se edita el YAML (nueva `version`, `draft: false`) y las etiquetas en `templates/onboarding/_preguntas.html`.
