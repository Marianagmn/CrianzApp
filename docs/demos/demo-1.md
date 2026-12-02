# Demo 1 con la investigadora (S3)

- **Cuándo:** semana del 14 al 18 de diciembre de 2026 (hito del [plan](../plan/plan-de-trabajo.md#3-calendario)). Fecha y hora por confirmar con ella.
- **Duración:** 45 minutos: 25 de demo y 20 de decisiones.
- **Quién presenta:** Mariana muestra la interfaz y el asistente; Julián explica la seguridad, los datos y el consentimiento.
- **Acta:** [borrador](../actas/2026-12-demo-1.md). Se completa durante la reunión y se firma al final.
- **Regla:** solo datos sintéticos (SUP-19). Las cuentas son `demo-N@example.com` y no se usan datos de ninguna persona real.

## 1. Preparación (el día anterior)

1. Levantar PostgreSQL local (`docker compose up -d db`) y crear una base cuyo nombre contenga «prueba», por ejemplo `crianzapp_demo_prueba`.
2. Iniciar el servidor de demo:

   ```bash
   python scripts/demo/servir_demo.py --base postgresql+psycopg://USUARIO:CLAVE@127.0.0.1:5432/crianzapp_demo_prueba
   ```

   El servidor:
   - aplica las migraciones;
   - siembra 3 cohortes y los 3 módulos de ejemplo;
   - imprime 3 invitaciones sintéticas (válidas por 1 hora).

   Los enlaces de verificación y recuperación aparecen **en esa consola**: el buzón es sintético y no sale ningún correo.
3. Abrir `http://127.0.0.1:5000` en el navegador que se va a proyectar, con zoom al 125 % para que se lea en pantalla.
4. Ensayo completo una vez (abajo) y luego reiniciar el servidor para tener invitaciones nuevas.

## 2. Guion

| # | Qué se muestra | Ruta | Qué decir | Requisito |
|---|---|---|---|---|
| 1 | Página de inicio y menú | `/` | Lenguaje sencillo, tipografía Atkinson Hyperlegible, contraste AA en tema claro y oscuro | RC-01, SUP-15 |
| 2 | Marco TBRI con el lugar del video | `/marco-tbri` | El video lo entrega ella (SUP-08); hoy hay un marcador | RC-01 |
| 3 | Transparencia de la IA | `/transparencia-ia` | Qué hace y qué no hace el asistente; que no reemplaza a un profesional | RC-04 |
| 4 | Registro con invitación | `/registro` | Nadie entra sin invitación; contraseña de 15 caracteres o más | RF-01, HU-01 |
| 5 | Verificar el correo | Enlace de la consola | El botón confirma; abrir el enlace solo no basta, por si lo abre un previsualizador | RF-01 |
| 6 | Ingresar con un error a propósito | `/ingresar` | El mensaje no dice si el correo existe | RF-01 |
| 7 | Mi cuenta: «Falta un paso» | `/mi-cuenta` | Sin aceptar el servicio no se abre nada del programa | RC-03 |
| 8 | **Consentimiento por capas** | `/consentimientos` | Cuatro finalidades separadas: servicio, investigación, contacto y WhatsApp. Resumen corto, texto completo desplegable, aceptar o retirar cada una. **Textos BORRADOR** | RC-03, SUP-17 |
| 9 | Retirar un consentimiento | `/consentimientos` | Retirar es igual de fácil que aceptar y queda registrado | RC-03 |
| 10 | Avance (opcional, si sobra tiempo) | `/biblioteca` y un módulo | Tres módulos de ejemplo, uno por principio, **redactados por el equipo** mientras llegan los suyos | RC-05 |
| 11 | Avance (opcional) | `/caracterizacion` | Las preguntas de SUP-05 en borrador. Sin vínculo a un grupo ni consentimiento de investigación, no se guardan | RC-02, SUP-05 |

**Si algo falla en vivo:** seguir con las capturas de `docs/diseno/` y anotar el fallo en el acta. No se depura delante de ella.

## 3. Qué le pedimos (sección de decisiones del acta)

1. **Textos de consentimiento y política de datos** (SUP-17). Sin ellos no hay prueba con personas.
2. **Video** del marco TBRI y dónde se aloja (SUP-08).
3. **Tres micro-módulos reales**, uno por principio (plan S5). Si no llegan antes del 18 de enero, se usan los de ejemplo y queda en el acta.
4. **Caracterización mínima** (SUP-05): revisar las 4 preguntas y sus opciones.
5. **Permiso para usar y citar los libros de trabajo TBRI** dentro de la plataforma (SUP-20).
6. Confirmar los supuestos tipo E que se adoptan si no hay objeción: SUP-02, 03, 04, 06, 07, 13, 15 y 16 ([supuestos](../requisitos/02-supuestos-y-pendientes.md)).
7. **Instrumentos y escalas** (SUP-01 y SUP-10): avisar que se definen antes de la S9.

## 4. Lista de verificación al cerrar

- [ ] Acta completa, leída en voz alta y aprobada (o con observaciones escritas).
- [ ] Cada decisión con responsable y fecha. Lo que quede abierto pasa a la tabla de supuestos con su nueva fecha límite.
- [ ] Actualizar `docs/requisitos/02-supuestos-y-pendientes.md` y los issues afectados en un PR que enlace el acta.
- [ ] Apagar el servidor de demo y borrar la base `crianzapp_demo_prueba`.
