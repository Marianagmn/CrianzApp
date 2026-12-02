// Chat del asistente (RC-07). Todo el texto se inserta con textContent: nunca HTML
// del modelo ni de la persona. El historial vive en el servidor (ADR-010); aquí solo
// se pinta. Sin código en línea (CSP 'self').

const raiz = document.querySelector("[data-chat]");
const API = "/api/v1/assistant";
const MENSAJES_ERROR = {
  400: "Revisa tu pregunta: debe tener entre 1 y " + (raiz?.dataset.maximo ?? "1000") + " caracteres.",
  401: "Tu sesión se cerró. Vuelve a ingresar.",
  403: "Para usar el asistente, acepta el uso del servicio en tus consentimientos.",
  409: "La conversación cambió en otra pestaña. Puedes volver a enviar tu pregunta.",
  429: "Hiciste muchas preguntas seguidas. Espera unos minutos e inténtalo de nuevo.",
  503: "El asistente no está disponible en este momento.",
};

function tokenCsrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

function solicitar(metodo, ruta, cuerpo) {
  return fetch(API + ruta, {
    method: metodo,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRFToken": tokenCsrf() },
    body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  });
}

function nodo(etiqueta, clase, texto) {
  const elemento = document.createElement(etiqueta);
  if (clase) elemento.className = clase;
  if (texto !== undefined) elemento.textContent = texto;
  return elemento;
}

function describirFuente(fuente) {
  if (fuente.origen === "web") return [fuente.titulo || fuente.url, fuente.url].filter(Boolean).join(" — ");
  const lugar = fuente.pagina ? `p. ${fuente.pagina}` : fuente.seccion;
  return [fuente.documento, lugar].filter(Boolean).join(", ");
}

function pintarRespuesta(datos) {
  const item = nodo("li", "chat__mensaje chat__mensaje--asistente");
  item.append(nodo("p", "chat__autor", "Asistente"));
  for (const parrafo of String(datos.answer ?? "").split(/\n{2,}/)) {
    const bloque = nodo("p", "chat__texto");
    // Las viñetas «•» llegan como líneas: se respetan con saltos de línea (CSS pre-line).
    bloque.textContent = parrafo;
    item.append(bloque);
  }
  if (datos.notice) item.append(nodo("p", "chat__aviso", datos.notice));
  if (Array.isArray(datos.sources) && datos.sources.length) {
    const tabla = nodo("table", "chat__fuentes");
    tabla.append(nodo("caption", "", "Fuentes citadas"));
    const cabeza = nodo("tr");
    cabeza.append(nodo("th", "", "N.º"), nodo("th", "", "Fuente"));
    cabeza.firstChild.scope = "col";
    cabeza.lastChild.scope = "col";
    const encabezado = nodo("thead");
    encabezado.append(cabeza);
    tabla.append(encabezado);
    const cuerpo = tabla.appendChild(nodo("tbody"));
    for (const fuente of datos.sources) {
      const fila = nodo("tr");
      const numero = nodo("th", "", `[Fuente ${fuente.fuente}]`);
      numero.scope = "row";
      fila.append(numero, nodo("td", "", describirFuente(fuente)));
      cuerpo.append(fila);
    }
    item.append(tabla);
  }
  const recomendaciones = Array.isArray(datos.recommendations) ? datos.recommendations : [];
  const validas = recomendaciones.filter((r) => /^[a-z0-9]+(-[a-z0-9]+)*$/.test(r.slug ?? ""));
  if (validas.length) {
    const caja = nodo("div", "chat__recomendaciones");
    caja.append(nodo("p", "chat__autor", "Para profundizar en la biblioteca"));
    const lista = nodo("ul");
    for (const r of validas) {
      const enlace = nodo("a", "", r.titulo);
      enlace.href = `/biblioteca/modulo/${r.slug}`; // ruta interna construida aquí, nunca una URL recibida
      const elemento = nodo("li");
      elemento.append(enlace, document.createTextNode(` · ${r.minutos} minutos`));
      lista.append(elemento);
    }
    caja.append(lista);
    item.append(caja);
  }
  return item;
}

if (raiz) {
  const lista = raiz.querySelector("[data-mensajes]");
  const estado = raiz.querySelector("[data-estado]");
  const formulario = raiz.querySelector("[data-formulario]");
  const entrada = formulario.elements.namedItem("message");
  const enviar = raiz.querySelector("[data-enviar]");
  const error = raiz.querySelector("#error-mensaje");
  const contador = raiz.querySelector("[data-contador]");
  const maximo = Number(raiz.dataset.maximo);

  const actualizarContador = () => {
    contador.textContent = `Llevas ${entrada.value.length}.`;
  };
  entrada.addEventListener("input", actualizarContador);
  actualizarContador();

  function mostrarError(texto) {
    error.textContent = texto;
    error.hidden = false;
    entrada.setAttribute("aria-invalid", "true");
    entrada.focus();
  }

  // Enter envía; Mayús+Enter hace un salto de línea.
  entrada.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter" && !evento.shiftKey && !evento.isComposing) {
      evento.preventDefault();
      formulario.requestSubmit();
    }
  });

  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const texto = entrada.value.trim();
    error.hidden = true;
    entrada.removeAttribute("aria-invalid");
    if (!texto || texto.length > maximo) return mostrarError(MENSAJES_ERROR[400]);

    const propio = nodo("li", "chat__mensaje chat__mensaje--persona");
    propio.append(nodo("p", "chat__autor", "Tú"), nodo("p", "chat__texto", texto));
    lista.append(propio);
    entrada.value = "";
    actualizarContador();
    enviar.disabled = true;
    raiz.setAttribute("aria-busy", "true");
    estado.textContent = "El asistente está buscando en la guía…";
    try {
      const respuesta = await solicitar("POST", "/messages", { message: texto });
      if (!respuesta.ok) {
        propio.remove();
        entrada.value = texto;
        return mostrarError(MENSAJES_ERROR[respuesta.status] ?? "No pudimos responder. Inténtalo de nuevo.");
      }
      lista.append(pintarRespuesta(await respuesta.json()));
      estado.textContent = "Respuesta recibida.";
    } catch {
      propio.remove();
      entrada.value = texto;
      mostrarError("No hay conexión con el servidor. Revisa tu internet e inténtalo de nuevo.");
    } finally {
      enviar.disabled = false;
      raiz.removeAttribute("aria-busy");
    }
  });

  raiz.querySelector("[data-nueva]").addEventListener("click", async () => {
    try {
      await solicitar("DELETE", "/conversation");
    } finally {
      lista.replaceChildren();
      estado.textContent = "Empezaste una conversación nueva.";
      entrada.focus();
    }
  });
}
