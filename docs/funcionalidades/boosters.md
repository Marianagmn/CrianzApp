# Boosters por WhatsApp: aterrizaje y medición (S13, RC-13, RC-19.4)

- **Dueños:**
  - Mariana (lidera): página de aterrizaje y medición de clics en el tablero;
  - Julián: enlaces firmados con HMAC y expiración, sin identidad en la URL, plantillas sin datos sensibles y opt-in por canal (SUP-09). Propuesta y riesgo verificado del token en los logs: [enlaces firmados](../seguridad/enlaces-firmados.md).
- **Código:**
  - puertos: `application/booster.py`;
  - rutas: `presentation/fase4.py`;
  - plantillas: `templates/booster/`.

## Flujo

```mermaid
sequenceDiagram
  actor C as Cuidador/a
  participant W as WhatsApp (click-to-chat del facilitador, SUP-09)
  participant A as /b/<token>
  participant V as VerificadorEnlaces (Julián, HMAC)
  participant R as RegistroClics
  W->>C: «Tu módulo de esta semana te espera: https://…/b/<token>»
  C->>A: GET /b/<token>
  A->>V: verificar(token)
  alt inválido, manipulado o vencido
    A-->>C: 410 «Este enlace ya no funciona» + ir a la biblioteca
  else válido
    A->>R: registrar(booster_id)   (sin identidad)
    A-->>C: 303 → /recordatorio?modulo=<slug>   (el token sale de la URL)
    C->>C: «Ir al módulo» → /biblioteca/modulo/<slug> (pide sesión)
  end
```

- **El token no llega más allá de la primera petición:** el 303 lo saca de la barra de direcciones, del historial y del `Referer`, y las respuestas llevan `no-store`.
- **El enlace no da sesión:** solo lleva al módulo; ver el módulo sigue pidiendo ingresar.
- **RC-19.4 en el tablero:** «Respuesta a recordatorios» = clics ÷ boosters enviados (`metricas.resumen`).

## Pruebas

En `tests/fase4/test_muro_booster.py`:
- un token inválido o manipulado da 410 o 404 y **no** registra el clic;
- uno válido registra el clic, redirige con 303 sin el token y lleva al módulo;
- `/recordatorio` rechaza slugs manipulados.
