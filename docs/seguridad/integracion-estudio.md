# Contrato de integración del estudio

El control de S4 reconoce una cuenta, un grant vigente y el recurso resuelto
por persistencia. Los UUID de estudio y cohorte son referencias de integración.
Mariana define `Cohort` y las sesiones del programa y coordina con Julián la
migración siguiente a la cabeza 0004 para vincular esas referencias. La migración 0003
solo incorpora participantes, vínculo, grants, respuestas y auditoría.

Para conectar un catálogo, inyectar `CatalogoPrograma` en `create_app`.
`sesiones(study, cohort)` debe filtrar exactamente por los UUID entregados
y devolver solo las sesiones publicables de esa cohorte, con DTO
`SesionPrograma(id, number)`. Al configurarse, la app registra
`GET /api/v1/program/sessions`. Usa por defecto la titularidad del cuidador.
El facilitador proporciona el UUID de un participante asignado como
`participant_id`. La autorización resuelve el estudio y la cohorte en el
servidor y aplica consentimiento del titular.

Para caracterización, `cargar_esquema(path)` lee un YAML del repositorio y
devuelve un `Esquema` que se inyecta en `create_app`. La estructura es
`version`, `draft`, `fields` y `required`, con claves de SUP-05 y listas de códigos
de opción. En esquemas nuevos, incluir explícitamente `required`, que puede
estar vacío. Su omisión conserva el comportamiento de los esquemas de
prueba anteriores, con todos sus campos obligatorios. Mantener códigos estables para persistencia y presentar etiquetas
humanas en la interfaz. `PUT /api/v1/me/onboarding` recibe
`{"version": "...", "answers": {"campo": "codigo"}}`. El formulario envía los campos obligatorios y los opcionales que la persona
decida contestar. La carga reemplaza la instantánea previa y preserva
los límites de 8 KiB por solicitud y 4 KiB de respuestas en PostgreSQL. `GET` devuelve `{"onboarding": null}`
o una instantánea con `version` y `answers`. El frontend decide el recorrido
multipaso y envía la instantánea final; el backend obtiene participante y
cohorte desde el enlace y el grant. Las solicitudes mutativas requieren CSRF.

El adaptador de pruebas demuestra el contrato con el generador sintético.
El despliegue mantiene deshabilitados los datos de estudio hasta integrar
el catálogo, el YAML, las plantillas y las decisiones de SUP-05 y SUP-17.

## Integración S4 (Mariana)

- **Migración 0005** (`program_cohort`, `program_session`): siguiente a la cabeza
  0004, solo `SELECT` para `crianzapp_app`. No agrega todavía la FK
  `study_participant.cohort_id → program_cohort`: las filas sintéticas de 0003
  usan UUID de cohorte sin catálogo, y la FK se acuerda con Julián cuando el
  aprovisionamiento real cree participantes desde el catálogo.
- **`CatalogoProgramaPostgres`** (`infrastructure/db/programa.py`) implementa
  `CatalogoPrograma`: filtra por cohorte **y** estudio, solo publicadas, en orden.
- **Valores por defecto de `create_app`:** sin pasar `esquema` ni
  `catalogo_programa` se usan `recursos/onboarding/caracterizacion.yaml` y el
  catálogo en PostgreSQL. Pasar `None` explícitamente los desactiva (lo hacen las
  pruebas que no los necesitan).
- **Pantalla:** `/caracterizacion` hace el recorrido multipaso y envía la
  instantánea final (ver `docs/diseno/plantillas.md` §3.2).
- **Sembrado:** `flask sembrar-programa` (solo desarrollo y pruebas).
