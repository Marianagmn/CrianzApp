# ADR-009 — Sesión en el servidor con cookie opaca, no JWT ni cookie firmada con datos

- **Estado:** Aceptada el 2026-12-02. La propuso Julián y la aprobó Mariana. Ya está implementada desde S3: `presentation/auth/sesiones.py`, tabla `identity_session` y revocación al cambiar privilegios.
- **Fecha:** 2026-12-01
- **Decisores:** Julián Cristancho (propone), Mariana Gordillo (revisa)
- **Requisitos/ADR relacionadas:** ADR-001 (monolito Flask), ADR-002 (Jinja), ADR-005 (sin transcripciones), ADR-007 (Flask-Login, Flask-WTF, Talisman), RF-01, RF-02, RNF-SEC-01..03, R-01, R-02, R-08 y R-26 del [modelo de amenazas](../../seguridad/modelo-amenazas.md)

## Contexto y problema

En S3 llegan el registro, el login, el logout y la recuperación de cuenta (RF-01); en S4, los roles (RF-02). Antes de escribirlos hay que decidir **dónde vive el estado de la sesión autenticada** y cómo se revoca. La decisión afecta a CSRF, al cierre de sesión, a qué pasa cuando alguien cambia su contraseña o pierde un rol, y a qué datos personales quedan en el navegador.

Condiciones de CrianzApp que pesan en la decisión:

- Monolito Flask con Jinja (ADR-001, ADR-002): la UI y la API comparten **el mismo origen**. No hay SPA, app móvil ni terceros que consuman la API.
- Usuarios con datos sensibles (estrés parental, información de menores) y con roles de alcance distinto (cuidador, facilitador, investigador, editor, admin técnico).
- Equipos compartidos son plausibles (R-26): cerrar sesión tiene que cerrarla de verdad.
- PostgreSQL ya es parte del stack (ADR-003, S2), así que guardar sesiones no agrega infraestructura.

## Opciones consideradas

1. **Cookie de sesión firmada de Flask (estado en el cliente).** Es la sesión por defecto de Flask: los datos van serializados y firmados con `SECRET_KEY`.
   - Ventajas: cero infraestructura; ya funciona.
   - Desventajas: no se puede revocar una sesión concreta. Un logout borra la cookie del navegador, pero una copia robada sigue siendo válida hasta que expire o se rote `SECRET_KEY`, lo que cierra la sesión de todos. Los datos van legibles en base64, firmados pero no cifrados. El tamaño crece con lo que se guarde.
2. **Sesión en el servidor con identificador opaco en cookie.** El navegador solo guarda un identificador aleatorio; el estado (usuario, fechas, expiración) vive en PostgreSQL.
   - Ventajas: revocación inmediata y por sesión (logout, cambio de contraseña, retiro de rol, «cerrar las demás sesiones»); nada personal en el navegador; expiración por inactividad y absoluta controladas por el servidor.
   - Desventajas: una consulta por petición autenticada; hay que escribir y probar la capa de sesión y una tarea que purgue las expiradas.
3. **JWT como token de acceso** (en `localStorage` o en cookie).
   - Ventajas: sin estado en el servidor; útil cuando varios servicios u orígenes validan el mismo token.
   - Desventajas para este caso: revocar exige una lista de bloqueo en el servidor, lo que vuelve a crear estado y anula la ventaja principal. En `localStorage`, un XSS puede leer el token; en cookie, necesita la misma defensa CSRF que una sesión. Elegir algoritmo, rotar claves y controlar la expiración agrega superficie (confusión de algoritmo, `alg: none` en bibliotecas mal configuradas, tokens largos difíciles de invalidar). No hay un segundo servicio ni un segundo origen que justifique ese costo.

JWT no es inseguro por definición: con buenas bibliotecas y expiraciones cortas es una opción válida para APIs entre servicios. Aquí no aporta lo que cuesta.

## Decisión

Opción 2: **sesión en el servidor, con un identificador opaco en una cookie.**

| Aspecto | Decisión |
|---|---|
| Identificador | Aleatorio de 256 bits (`secrets.token_urlsafe(32)`). En la base se guarda **su hash SHA-256**, no el valor, para que una copia de la tabla no sirva para entrar |
| Cookie | `HttpOnly`, `SameSite=Lax`, `Path=/`. Con HTTPS (staging y producción), `Secure` y el prefijo `__Host-`, que impide fijarla desde un subdominio. Sin `Domain` |
| Almacenamiento | Tabla de sesiones en PostgreSQL, ligada a la **identidad** (no al seudónimo del estudio). Solo usuario, fechas de creación, último uso y expiración. Sin contenido de conversaciones (ADR-005) |
| Expiración | Por inactividad y absoluta, configurables. Valores iniciales de referencia de OWASP ASVS nivel 2: 30 minutos de inactividad y 12 horas absolutas. Se ajustan con la investigadora si afectan la adherencia |
| Rotación | Identificador nuevo al iniciar sesión y al cambiar de privilegios (contra la fijación de sesión, R-08) |
| Revocación | Logout borra la fila. Cambiar o recuperar la contraseña y retirar un rol revocan **todas** las sesiones de esa cuenta |
| CSRF | Token sincronizador de Flask-WTF en cada formulario y petición que cambia estado. `SameSite=Lax` es una segunda capa, no la defensa principal |
| Integración | Flask-Login carga el usuario a partir de la sesión del servidor. La cookie firmada por defecto de Flask no guarda datos de autenticación |
| Purga | Una tarea idempotente borra las sesiones expiradas |

**Lo que corresponde a cada semana:**
- **S2:** la configuración base de cookies (`HttpOnly`, `SameSite`, `Secure` y `__Host-` según el entorno) y la base de CSRF con Flask-WTF. No hay sesiones de usuario todavía.
- **S3:** la tabla, la interfaz de sesión sobre SQLAlchemy, su migración, Flask-Login y las pruebas T-AUTH (rotación, expiración, revocación y cookie robada tras el logout).

No se agrega una dependencia nueva como Flask-Session: la interfaz de sesión es pequeña, está en el stack de ADR-007 (Flask y SQLAlchemy) y se prueba en este repositorio.

## Consecuencias

- **Beneficios:** logout y cambio de contraseña efectivos al instante; ninguna información personal en el navegador; expiración y revocación bajo control del servidor; coherente con un monolito same-origin.
- **Costes y deuda aceptada:** una consulta indexada por petición autenticada; la capa de sesión y la purga son código propio que hay que mantener y probar; la base de datos pasa a ser necesaria para cualquier petición autenticada (ya lo es para el resto de la app).
- **Seguridad/privacidad/investigación:** reduce R-08 (robo y fijación de sesión) y R-26 (equipo compartido). No elimina el riesgo de XSS: un script inyectado puede actuar dentro de la sesión aunque no pueda leer la cookie, por eso siguen siendo necesarias la CSP estricta (S2) y la sanitización (S5). La tabla de sesiones guarda datos de uso (fechas): entra en `docs/datos/diccionario.md` (S4) con su retención, y no se usa como dato de adherencia del estudio sin pasar por los eventos definidos en `metricas-adherencia.md` (S7).
- **Migración y compatibilidad:** si en el futuro aparece un cliente que no sea un navegador (por ejemplo, una app móvil), se evalúa un mecanismo de tokens para ese cliente en otro ADR, sin cambiar el de la web.

## Evidencia / supuestos

- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): identificadores opacos con suficiente entropía, rotación al autenticar, expiración en el servidor e invalidación al cerrar sesión.
- [OWASP JSON Web Token Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): la revocación de JWT necesita una lista de bloqueo en el servidor.
- [MDN: cookies `__Host-`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies#cookie_prefixes).
- Supuesto: CrianzApp sigue siendo una sola aplicación web en un solo origen durante el proyecto.

## Revisión

Reabrir si aparece un cliente que no sea un navegador, si la aplicación se separa en servicios que validan identidad por su cuenta, o si la consulta de sesión por petición se vuelve un cuello de botella medido.
