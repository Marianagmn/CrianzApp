# Alt-text de infografías con visión

- **Dueña:** Mariana · **Semana:** S5 · **Requisito:** RC-06, WCAG 2.2 1.1.1
- **Código:**
  - `application/content/alt_text.py` (pipeline);
  - `infrastructure/llm/vision.py` (adaptador Groq);
  - `flask proponer-alt-text`.

## Regla principal

**El modelo propone; una persona decide.** Una infografía cuyo alt-text está solo en `propuesto` no puede publicarse. `ContentVersion.problemas_para_publicar()` lo bloquea, y el flujo editorial de Julián (RF-17) consulta esa regla antes de publicar.

| Estado | Significa | ¿Publicable? |
|---|---|---|
| `pendiente` | Sin descripción | No |
| `propuesto` | La escribió el modelo, nadie la revisó | No |
| `aprobado` | Una persona la aceptó **sin cambios** | Sí |
| `corregido` | Una persona la reescribió, o la escribió desde cero | Sí |

## Modelo y parámetros

- Reutiliza la configuración del taller multimodal del Avance 3: modelo de visión `qwen/qwen3.8-27b` en Groq, temperatura 0, imagen en base64 como data URI y un máximo de 300 tokens.
- La imagen solo sale hacia Groq, uno de los dos destinos permitidos (S6).
- Antes de enviarla se valida:
  - el tipo real, por la firma del archivo y no por la extensión: PNG, JPEG o WebP;
  - el tamaño: hasta 4 MB.
- Un archivo disfrazado no sale del servidor.

## Prompt

Está en `PROMPT_ALT_TEXT`. Pide:
- una o dos frases de hasta 250 caracteres;
- **qué comunica** la imagen, no cómo se ve;
- incluir el texto importante;
- no empezar con «Imagen de…»;
- no inventar ni describir personas reales.

El título de la infografía va como contexto. `normalizar()` limpia la salida: quita comillas y muletillas y corta en una frase si se pasa del límite.

## Revisión humana y tasa de aceptación

`revisar(infografia, texto_final)` compara el texto final con la propuesta guardada (`alt_propuesta`). Si son iguales, sin contar los espacios, queda `aprobado`; si cambia, queda `corregido`. El texto del modelo se conserva para poder medir.

```text
tasa de aceptación = aprobadas sin cambios / revisadas que tuvieron propuesta
```

Las que se escribieron a mano no cuentan. La meta para la tesis es reportar esta tasa sobre las infografías reales de la investigadora. No hay umbral: aunque la tasa sea baja, el modelo puede ahorrar tiempo como borrador.

## Uso

```bash
GROQ_API_KEY=... flask --app crianzapp:create_app proponer-alt-text infografia.png --titulo "Tres pasos para reconectar"
```

El comando imprime la propuesta marcada como pendiente de revisión. La pantalla de revisión del editor llega con el flujo editorial de Julián, que usa `con_propuesta` y `revisar`.

## Pruebas

En `tests/contenido/test_alt_text.py`, con un descriptor simulado y un PNG mínimo generado en la prueba (sin imágenes de terceros):
- la propuesta queda sin revisar;
- un archivo disfrazado o demasiado grande nunca llega al modelo;
- la normalización respeta el límite;
- se distingue aprobado de corregido;
- se calcula la tasa;
- el adaptador arma el data URI.

## Limitaciones

- Las infografías SVG del ejemplo (`static/contenido/ejemplo/`) tienen alt-text escrito a mano. El modelo de visión necesita una imagen rasterizada.
- La descripción larga de infografías muy densas (WCAG 1.1.1, alternativa extendida) se resuelve con un bloque de texto o resumen en el mismo módulo, no en el `alt`.
