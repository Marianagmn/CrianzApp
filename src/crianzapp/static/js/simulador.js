// Simulador de role-play (RC-16). Todo el texto se pinta con textContent.
import { clave } from "./idempotencia.js";

const raiz = document.querySelector("[data-simulador]");

function tokenCsrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

function nodo(etiqueta, clase, texto) {
  const e = document.createElement(etiqueta);
  if (clase) e.className = clase;
  if (texto !== undefined) e.textContent = texto;
  return e;
}

function lista(titulo, items) {
  if (!items.length) return null;
  const caja = nodo("div", "simulador__retro");
  caja.append(nodo("p", "chat__autor", titulo));
  const ul = nodo("ul");
  items.forEach((t) => ul.append(nodo("li", "", t)));
  caja.append(ul);
  return caja;
}

if (raiz) {
  const api = `/api/v1/simulador/${encodeURIComponent(raiz.dataset.escenario)}`;
  const mensajes = raiz.querySelector("[data-mensajes]");
  const estado = raiz.querySelector("[data-estado]");
  const form = raiz.querySelector("[data-formulario]");
  const entrada = form.elements.namedItem("respuesta");
  const error = raiz.querySelector("#error-respuesta");
  const boton = form.querySelector("button[type=submit]");
  let procesando = false;
  let ultimoTexto = "";
  let idempotencia = "";

  async function llamar(ruta, cuerpo, repeticion) {
    return fetch(api + ruta, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json", "X-CSRFToken": tokenCsrf(), "X-Practice-ID": raiz.dataset.practica,
        ...(repeticion ? { "Idempotency-Key": repeticion } : {}),
      },
      body: JSON.stringify(cuerpo ?? {}),
    });
  }

  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    if (procesando) return;
    const texto = entrada.value.trim();
    error.hidden = true;
    if (!texto) {
      error.textContent = "Escribe lo que le dirías.";
      error.hidden = false;
      entrada.focus();
      return;
    }
    if (texto !== ultimoTexto) {
      idempotencia = clave();
      ultimoTexto = texto;
    }
    procesando = true;
    boton.disabled = true;
    const propio = nodo("li", "chat__mensaje chat__mensaje--persona");
    propio.append(nodo("p", "chat__autor", "Tú"), nodo("p", "chat__texto", texto));
    mensajes.append(propio);
    entrada.value = "";
    try {
      const respuesta = await llamar("/turnos", { respuesta: texto }, idempotencia);
      if (!respuesta.ok) throw new Error(String(respuesta.status));
      const datos = await respuesta.json();
      ultimoTexto = "";
      if (datos.seguridad) {
        const alerta = nodo("li", "chat__mensaje chat__mensaje--asistente");
        alerta.append(nodo("p", "chat__autor", "Salimos de la práctica"), nodo("p", "chat__texto", datos.seguridad));
        mensajes.append(alerta);
        form.hidden = true;
        estado.textContent = "La práctica se detuvo por seguridad.";
        return;
      }
      const reaccion = nodo("li", "chat__mensaje chat__mensaje--asistente");
      reaccion.append(nodo("p", "chat__autor", "Personaje (ficción)"), nodo("p", "chat__texto", datos.reaccion));
      [lista("Lo que hiciste bien", datos.lo_hiciste), lista("Puedes probar", datos.prueba), lista("Conviene evitar", datos.evitar)]
        .filter(Boolean)
        .forEach((c) => reaccion.append(c));
      mensajes.append(reaccion);
      if (datos.terminado) {
        form.hidden = true;
        estado.textContent = datos.estado === "regulado" ? "¡Lo lograste! El personaje se calmó." : "Terminó la práctica. Puedes volver a intentarlo.";
      } else {
        estado.textContent = `Turno ${datos.turno} de 6.`;
      }
    } catch {
      propio.remove();
      entrada.value = texto;
      error.textContent = "No se pudo enviar. Inténtalo de nuevo.";
      error.hidden = false;
    } finally {
      procesando = false;
      boton.disabled = false;
    }
  });

  raiz.querySelector("[data-pista]").addEventListener("click", async () => {
    const respuesta = await llamar("/pista");
    if (respuesta.ok) estado.textContent = (await respuesta.json()).pista;
  });
}
