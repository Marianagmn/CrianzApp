# Flujo editorial, subidas y CSP de video (S5, RF-17)

- **Estado:** implementado (migración 0009, `domain/content/editorial.py`, `application/content/editorial.py`, `presentation/editorial.py`). Pendiente: la asignación de las personas editoriales reales (investigadora y equipo) y los 3 micro-módulos reales.
- **Pruebas:** `tests/contenido/test_editorial_reglas.py`, `tests/db/test_editorial.py`, `tests/db/test_editorial_navegador.py` (Chromium y axe).

## 1. Flujo y separación de funciones

| Acción | Desde → hacia | Rol | Regla adicional |
|---|---|---|---|
| Crear, editar borrador | — → borrador | `content_editor` | Solo los borradores se editan |
| Enviar | borrador → en_revision | `content_editor` | — |
| Solicitar cambios | en_revision → borrador | `content_reviewer` | Nunca el autor; nota obligatoria en la interfaz |
| Aprobar | en_revision → aprobada | `content_reviewer` | Nunca el autor, aunque tenga todos los roles |
| Publicar | aprobada → publicada | `content_publisher` | `problemas_para_publicar()` vacío; retira la publicada anterior |
| Retirar | publicada → retirada | `content_publisher` | El cuidador deja de verla (404) |

- Cada operación revalida sesión y roles **dentro** de su transacción, serializa por ítem con `pg_advisory_xact_lock` (la app no tiene `UPDATE` sobre `content_item`) y deja `content_transition` y un `audit_event`.
- La base repite lo crítico (disparador `content_version_reglas`): solo se editan borradores, solo se admiten esas transiciones, lo publicado no cambia y nada se borra. Sigue habiendo una sola versión publicada por ítem.
- Los roles editoriales se conceden hoy por mantenimiento (`OperadorGrants`). El rol técnico no recibe ninguno.

## 2. Texto enriquecido y XSS

El modelo de Mariana es **texto plano** por bloques; Jinja lo escapa al mostrarlo. No se agregó nh3 porque no hay HTML que sanear: introducirlo abriría superficie sin necesidad. Si algún día entra texto enriquecido, debe pasar por nh3 con lista blanca estricta antes de guardarse. Prueba de XSS almacenado en la interfaz editorial y en la biblioteca.

## 3. Subidas

| Control | Implementación |
|---|---|
| Lista blanca | PNG, JPEG, WebP (hasta 5 MB) y PDF (hasta 10 MB). SVG, HTML y cualquier otro tipo: rechazados |
| Contenido real | Firma de los primeros bytes (y estructura mínima: `IHDR`, `%%EOF`, fin de JPEG); debe coincidir con el tipo declarado y la extensión |
| PDF activo | Se rechaza si contiene `/JavaScript`, `/JS`, `/Launch`, `/EmbeddedFile`, `/OpenAction`, `/AA`, `/RichMedia` o `/XFA`. Es una heurística: no garantiza que un PDF sea inocuo, por eso se sirve como descarga en un origen opaco |
| Nombre | Clave aleatoria de 128 bits; el nombre recibido solo se guarda saneado para mostrar |
| Almacenamiento | `CRIANZAPP_ARCHIVOS_DIR`, fuera de la raíz web (la configuración lo exige); escritura atómica con permisos 0600; en Docker, volumen propio. Puerto `AlmacenArchivos` para cambiar a un servicio aprobado (no se contrató ninguno) |
| Integridad | SHA-256 guardado y comprobado al servir; si no coincide, 500 sin datos |
| Servir | `Content-Security-Policy: default-src 'none'; sandbox; frame-ancestors 'none'`, `nosniff`, `Content-Disposition` (`attachment` para PDF), `Cache-Control: private, no-store` |
| Lectura | El cuidador solo descarga recursos usados por una versión publicada; el equipo editorial, los suyos para la vista previa |
| Auditoría | `content_upload` en `audit_event` |

Límite conocido: no se decodifican las imágenes (no hay Pillow); una imagen con cabecera válida y cuerpo malformado se acepta, pero el navegador la trata como imagen y nunca la ejecuta.

## 4. Video y privacidad

`frame-src https://www.youtube-nocookie.com` se agrega **solo** a la respuesta de un módulo que contiene un video aprobado (`permitir_marcos`); nunca hay comodines y `script-src` no cambia. El dominio debe coincidir con `DOMINIOS_VIDEO` del modelo. El iframe conserva `sandbox` y `referrerpolicy`. Cargar el reproductor envía la IP de la persona a ese proveedor: es una **decisión institucional pendiente** (aviso en el consentimiento o transcripción como alternativa por defecto).

## 5. Completar un módulo

`POST /api/v1/content/modules/<slug>/completion` revalida sesión, consentimiento de servicio y versión publicada en la misma transacción que escribe; la cuenta se bloquea `FOR SHARE`, así una retirada concurrente del consentimiento (que la bloquea `FOR UPDATE`) no se cruza con la marca.
