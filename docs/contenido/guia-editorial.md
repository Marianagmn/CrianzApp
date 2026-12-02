# Guía editorial de la biblioteca

- **Dueña:** Mariana (modelo y formatos) · Julián (flujo autor → revisor → publicador, RF-17)
- **Semana:** S5 · **Requisitos:** RC-05, RC-06, RF-06/07

## Qué es un micro-módulo

- Una lectura de **10 a 15 minutos** sobre **un** principio TBRI: Conexión, Empoderamiento o Corrección.
- Tiene un `slug` estable (`reconectar-en-dos-minutos`) y versiones numeradas.
- El cuidador solo ve la versión **publicada**. Un borrador, una versión en revisión o un módulo retirado dan 404, igual que un módulo que no existe.

## Formatos (bloques)

Una versión es una secuencia de bloques. Debe tener al menos un bloque de texto.

| Formato | Campos | Reglas |
|---|---|---|
| Texto estructurado | `titulo`, `parrafos` | Texto plano (sin HTML). Un subtítulo por sección. Frases cortas |
| Infografía | `recurso`, `titulo`, `alt_text` | No se publica sin alt-text revisado por una persona ([alt-text](../ia/alt-text-vision.md)) |
| Video | `url`, `titulo`, `transcripcion` | Solo `https://www.youtube-nocookie.com` (RC-01); la transcripción es obligatoria |
| Resumen | `puntos` (1 a 7) | Se muestra como «Para recordar» al final |
| Descargable | `recurso`, `nombre`, `tipo`, `bytes` | Solo PDF de hasta 10 MB |

- `recurso` es una clave relativa del almacén. No admite rutas absolutas, `..` ni URLs.
- Los ejemplos se sirven desde `static/contenido/`. Los archivos subidos usarán el almacén seguro de Julián (S5).

## Cómo escribir

- **Lenguaje sencillo** (español de Colombia), en segunda persona y sin jerga clínica. Si un término TBRI es necesario, explícalo la primera vez.
- **Una idea por párrafo**, en la estructura «por qué importa → qué hacer → pruébalo hoy».
- **Sin culpa:** se habla del comportamiento, no de la persona.
- «Niño o niña», o «tu hijo o hija».
- **Sin datos de casos reales** ni nombres. Los ejemplos son genéricos.
- **No copiar el corpus** (SUP-20): el contenido se redacta con palabras propias o lo entrega la investigadora.

## Contenido de ejemplo (plan B de S5)

Mientras llegan los micro-módulos reales, hay tres de ejemplo, uno por principio, en `sinteticos/contenido_ejemplo.py`. Los redactó el equipo y llevan la marca de ejemplo en el código. Se cargan con:

```bash
flask --app crianzapp:create_app sembrar-contenido   # solo desarrollo y pruebas
```

Cuando la investigadora entregue los suyos, se cargan como nuevas versiones por el flujo editorial y los de ejemplo se retiran.

## Qué valida el sistema antes de publicar

`ContentVersion.problemas_para_publicar()` lista lo que falta:
- duración de 10 a 15 minutos;
- al menos un texto estructurado;
- todas las infografías con alt-text `aprobado` o `corregido`.

La base de datos garantiza además una sola versión publicada por módulo.
