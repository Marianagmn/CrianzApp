# Proxies, cabeceras reenviadas y hosts permitidos

- **Dueño:** Julián · **Riesgos:** R-08 y R-24 del [modelo de amenazas](modelo-amenazas.md)
- **Código:** `presentation/seguridad.py` (cabeceras reenviadas), `config.py` (variables), `gunicorn.conf.py`
- **Regla:** una cabecera que describe la petición original (`X-Forwarded-*`, `Forwarded`, `Host`) solo cuenta si quien la envía es de confianza. Lo que no se pudo comprobar todavía queda marcado **por verificar**.

## 1. Cadena de una petición

| Entorno | Camino | Quién termina TLS |
|---|---|---|
| Desarrollo y pruebas | navegador → Gunicorn o servidor de Flask (HTTP local) | Nadie: es HTTP en `127.0.0.1`. Sin redirección ni HSTS |
| Staging y producción | navegador → proxy de la plataforma (HTTPS) → Gunicorn (HTTP en la red interna) → app | El proxy de la plataforma (Railway, S15). **Por verificar en S15:** qué IP o red usa para llegar a la app y cómo trata cada cabecera |

## 2. Cómo se interpretan las cabeceras

La app decide en un único lugar, antes de Flask y de Talisman:

1. Si `CRIANZAPP_PROXIES_CONFIABLES` es 0, o la conexión directa (`REMOTE_ADDR`) **no** viene de una red de `CRIANZAPP_PROXIES_REDES`, se **quitan** todas las `X-Forwarded-*` y `Forwarded`. Para la app, esa petición es lo que se ve en la conexión.
2. Si viene de una de esas redes, se usa `ProxyFix` de Werkzeug con exactamente `CRIANZAPP_PROXIES_CONFIABLES` saltos.

| Cabecera | Con la conexión desde un proxy configurado (N proxies) | En cualquier otro caso |
|---|---|---|
| `X-Forwarded-Proto` | Define `http`/`https` con el valor N desde la derecha. Con `https`, no hay redirección y sí HSTS | Se quita |
| `X-Forwarded-Host` | Define el host con el valor N desde la derecha. **Igual tiene que estar en los hosts permitidos**: si no, 400 | Se quita |
| `X-Forwarded-For` | La IP del cliente es la N-ésima desde la derecha (la que agregó el proxy), no la que el cliente escribió | Se quita |
| `X-Forwarded-Port` | Puerto, con la misma regla | Se quita |
| `X-Forwarded-Prefix`, `Forwarded` | No se usan | Se quitan |

Por qué no basta con contar proxies: si alguien llega directo a Gunicorn (por ejemplo, porque el servicio quedó expuesto), podría enviar `X-Forwarded-Proto: https` y `X-Forwarded-Host` a su gusto. Por eso se exige `CRIANZAPP_PROXIES_REDES` y se compara con la dirección real de la conexión.

**Lo que se espera del proxy** (por verificar en S15 para Railway): que reemplace `X-Forwarded-Proto` y `X-Forwarded-Host` con sus propios valores y que agregue, sin confiar en ellas, las direcciones de `X-Forwarded-For`. Si agregara valores a `Proto` o `Host` en lugar de reemplazarlos, la regla «N desde la derecha» igual toma el suyo.

## 3. Gunicorn, Werkzeug y Flask-Talisman

- **Gunicorn** no interpreta cabeceras reenviadas: `secure_scheme_headers = {}` en `gunicorn.conf.py`. Toda la decisión es de la app.
- **Werkzeug `ProxyFix`** solo corre para conexiones desde las redes de los proxies.
- **Flask-Talisman** decide la redirección a HTTPS mirando `request.is_secure` **y** la cabecera `X-Forwarded-Proto` sin preguntar quién la envió. Por eso las cabeceras se quitan antes: si no, cualquier cliente evitaría la redirección.
- **Flask `TRUSTED_HOSTS`** valida el host final, después de `ProxyFix`. Un host que no está en la lista responde 400 antes de cualquier redirección: nunca se redirige a un dominio inyectado.

## 4. Hosts permitidos

| Entorno | `CRIANZAPP_HOSTS_PERMITIDOS` |
|---|---|
| Desarrollo y pruebas | Opcional; por defecto `localhost,127.0.0.1` (incluye el healthcheck del contenedor) |
| Staging y producción | **Obligatoria**: sin ella la app no arranca. El dominio de cada uno se define en S15 |

Sin comodines, esquema ni puerto. El healthcheck del contenedor envía como `Host` el primer valor de la lista, así que debe ser un dominio que la app atiende.

Pruebas: `tests/security/test_proxies_y_hosts.py` y `test_cabeceras.py` (cabeceras falsas desde una IP que no es proxy, `X-Forwarded-Host` hacia un host no autorizado, varios saltos, hosts inyectados) y `tests/config` (proxies sin redes, redes inválidas o `/0`, hosts con comodín).

## 5. Mantenimiento de Flask-Talisman

Flask-Talisman es parte del stack de [ADR-007](../arquitectura/adr/ADR-007-stack-y-herramientas.md).

| Qué | Estado (2026-12-01) |
|---|---|
| Versión | 1.1.0, publicada el 2023-08-03; no hay versiones posteriores |
| Repositorio | `wntrblm/flask-talisman`, no archivado; último cambio el 2024-04-17 |
| Vulnerabilidades conocidas | Ninguna en OSV ni en las advertencias del repositorio; pip-audit sin hallazgos |
| Compatibilidad | Funciona con Flask 3.1.3, sin advertencias de obsolescencia (`python -W error::DeprecationWarning`) |
| Comportamiento | Verificado por pruebas: CSP con nonce, HSTS, cabeceras y redirección. Hallazgo: confía en `X-Forwarded-Proto` (ver §3), mitigado en la app |

**Riesgo:** bajo hoy, creciente si Flask cambia y el proyecto no publica una versión. **Se reabre** (con un ADR nuevo, no reemplazándolo en silencio) si aparece una vulnerabilidad sin corrección, si una versión de Flask lo rompe o si el repositorio se archiva.

**Alternativas evaluadas, sin adoptar:**
1. Escribir las cabeceras en un `after_request` propio, con el nonce por petición. Son pocas líneas y las pruebas de `tests/security` ya describen el comportamiento esperado, así que el cambio se verificaría solo.
2. Otra biblioteca mantenida de cabeceras para WSGI, evaluada en ese ADR.

## 6. Riesgo residual

- La cabecera `Server: gunicorn` (sin versión) dice qué servidor es. Es de impacto bajo; el proxy de la plataforma puede reemplazarla (por verificar en S15).
