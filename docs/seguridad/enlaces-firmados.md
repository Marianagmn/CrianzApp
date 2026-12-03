# Enlaces firmados de los boosters (S13)

- **Estado:** PROPUESTA de Julián para S13. No hay implementación: la ruta `/b/<token>` solo existe si se inyecta `booster=` en `create_app`, y `create_app` lo rechaza en staging y producción (`PENDIENTES_DE_CONTROLES`). No se envía ningún mensaje real.
- **Lo citan:** `application/booster.py` (puerto `VerificadorEnlaces`), `presentation/fase4.py` y [boosters](../funcionalidades/boosters.md).
- **Decisión pendiente:** se acuerda con Mariana en el PR de S13, junto con el opt-in por canal (SUP-09).

## 1. Riesgo de la versión anterior: token en los logs

En la versión inicial, el aterrizaje redirigía con 303 a `/recordatorio?modulo=…`, una URL sin el token. Eso protege el historial, la barra y el `Referer` de la página siguiente, pero **no** la primera petición:

| Dónde | ¿Ve el token? | Evidencia |
|---|---|---|
| Log de acceso de Gunicorn | **Sí.** `access_log_format` usa `%(U)s` (ruta sin query) y el token va en la ruta | Comprobado el 2026-12-02 con el formateador real de Gunicorn y `gunicorn.conf.py`: `"GET /b/TOKEN_SINTETICO_… HTTP/1.1" 303` |
| Proxy de la plataforma (Railway, S15) | Probablemente sí: registra la URL de cada petición | Por confirmar al configurar staging |
| `Referer` de la página 410 (token inválido) | Las peticiones de CSS y fuentes de esa página envían `/b/<token>` como `Referer` al mismo origen (`Referrer-Policy: same-origin`) | Lectura de `presentation/fase4.py` y de las cabeceras |
| Herramientas de observabilidad | Sí, si copian la ruta o el `Referer` | — |

Mientras el token sea de un solo uso, expire pronto y no lleve identidad, que aparezca en un log no permite suplantar a nadie. Aun así, un log no debe ser una lista de enlaces válidos.

## 2. Requisitos para S13

1. **Formato:** `b/<payload>.<firma>` en base64url, sin relleno. `payload` = versión de clave, `booster_id` opaco (aleatorio de 128 bits, no derivado de la cuenta), `modulo_slug` y `exp` (epoch, UTC).
2. **Firma:** HMAC-SHA-256 con una clave propia (`CRIANZAPP_BOOSTER_CLAVE`, ≥ 32 bytes, distinta de `SECRET_KEY`). Comparación en tiempo constante (`hmac.compare_digest`). Rotación por versión de clave: se aceptan la actual y la anterior durante una ventana corta.
3. **Expiración:** 7 días como propuesta (se ajusta con SUP-09). Un token vencido da 410 y no cuenta el clic.
4. **Sin identidad en la URL:** ni cuenta, ni participante, ni teléfono, ni cohorte. La relación `booster_id → envío` vive en la base y solo la ve el rol que programa envíos.
5. **Replay:** el contrato actual cuenta **un clic por `booster_id`** (RC-19.4). Se registra el primero con `INSERT … ON CONFLICT DO NOTHING`; los siguientes redirigen igual pero no cuentan. No se bloquea el acceso al módulo, que es público dentro de la app autenticada.
6. **Redacción de logs:** un `logger_class` de Gunicorn (o un filtro del log de acceso) reemplaza `/b/<cualquier cosa>` por `/b/[redactado]` antes de escribir. Prueba: la línea de acceso de un aterrizaje no contiene el token.
7. **Cabeceras de `/b/`:** `Referrer-Policy: no-referrer` y `Cache-Control: no-store` también en la página 410.
8. **Opt-in por canal:** sin consentimiento vigente de `whatsapp` no se programa ningún envío. Retirarlo cancela los pendientes.
9. **Plantillas:** sin nombres, sin datos del niño o la niña y sin contenido sensible; solo el principio y el enlace.

## 3. Pruebas mínimas de S13

- Firma alterada, payload alterado, versión de clave desconocida y token vencido → 410, sin clic.
- Dos clics con el mismo token → un solo registro.
- La línea de acceso de Gunicorn no contiene el token (con el formateador real, como en §1).
- La 410 y la 303 llevan `no-store` y `no-referrer`.
- Sin opt-in de WhatsApp no se programa nada.
- La guarda de staging y producción sigue vigente mientras se valida SUP-09 y el proxy de despliegue.


## 4. Verificación de S13

`EnlacesBooster` aplica HMAC-SHA-256, comparación constante y vencimiento
por token y por versión retirada. `booster_record_click` cuenta el primer clic
de un envío vigente y opt-in. El rol web ejecuta la función sin leer las tablas
de envíos o clics. Retirar WhatsApp o servicio cancela los envíos pendientes.

El formateador de Gunicorn redacta enlaces en átomos de acceso y en los
mensajes de error. Las respuestas de `/b/` llevan `no-referrer` y
`no-store`. Los servicios externos de proxy y observabilidad requieren
verificación propia antes de habilitar enlaces reales.

La simulación se compone con claves locales separadas de la aplicación
y con `WhatsAppSimulado`. Mantenimiento programa un envío con
`infrastructure.db.booster.programar`, y `generar_simulacion` vuelve a
validar el canal antes de generar el texto sin identidad. El adaptador
sintético guarda el texto en memoria para la prueba.
