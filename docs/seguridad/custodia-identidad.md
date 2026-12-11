# Custodia del enlace de identidad y de las claves (D8)

- **Estado:** DISEÑO PROPUESTO por Julián. **No aprobado.** Mientras no se acuerde, todo uso con datos reales sigue bloqueado.
- **Alcance:** `identity_study_link` (cuenta ↔ seudónimo), las credenciales de los roles de PostgreSQL, las claves de la aplicación (`SECRET_KEY`, clave de enlaces de boosters) y las claves de los backups (S14).

## 1. Qué protege hoy el sistema (implementado)

- **Separación física:** el enlace vive en su propia tabla; `crianzapp_app` no puede leerla y solo usa `study_own_participant(cuenta)` (S4). El operador solo la escribe a través de `study_enroll` (0008).
- **Separación de roles de BD:** dueño del esquema (migraciones), app, operador. Ninguna credencial de mantenimiento está en el entorno de la app.
- **Exportaciones (S10):** nunca incluyen el enlace ni identificadores de cuenta.

## 2. Qué falta decidir

| Tema | Opciones | Propuesta | Quién decide |
|---|---|---|---|
| Cifrado del enlace | a) tabla en claro con roles restringidos (hoy); b) `account_id` cifrado con una clave fuera de la base (envelope encryption con un KMS o gestor de secretos); c) tabla en otra base/servicio | b) si la plataforma ofrece un gestor de secretos; si no, a) con auditoría de cada acceso de mantenimiento | Ambos + institución |
| Quién custodia la clave | Equipo técnico, investigadora principal, dependencia institucional | Clave en el gestor de secretos de la plataforma, con acceso de dos personas para recuperarla | Institución |
| Rotación | Por calendario o ante incidente | Ante incidente o cambio de personal; procedimiento en el runbook (S15) | Ambos |
| Destrucción del enlace al cierre | Borrar el enlace deja los datos seudonimizados sin vuelta atrás | Al terminar la retención aprobada (D7) | Institución |
| Credencial del operador | Personal por operador o compartida | Personal, con su cuenta `study_operator` y rotación al cambiar de rol | Ambos |

## 3. Requisitos antes de cualquier uso real

1. Decisión escrita sobre la opción de cifrado y la custodia de la clave.
2. Retención aprobada (D7) y procedimiento de destrucción.
3. Credenciales del operador y de mantenimiento personales, guardadas en el gestor de secretos, nunca en el repositorio ni en el entorno de la app.
4. Backup cifrado con clave distinta de la del enlace (S14) y restauración probada.
