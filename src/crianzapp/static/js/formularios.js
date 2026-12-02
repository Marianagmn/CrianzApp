// Formularios accesibles que hablan con la API same-origin (docs/seguridad/autenticacion.md).
//
// Cada <form data-api="/api/..."> se envía como JSON con X-CSRFToken. Los errores
// se muestran junto al campo y en un resumen que recibe el foco; el éxito navega
// a una ruta interna conocida (data-exito) o muestra un mensaje neutro.
// Sin código en línea: este módulo se carga como archivo propio (CSP 'self').

import { tomarTokenDeEnlace } from "./identidad.js";

const MENSAJES = {
  invalid_request: "Revisa los datos e inténtalo de nuevo.",
  unauthorized: "No pudimos confirmar tus datos. Revisa el correo y la contraseña.",
  forbidden: "No tienes permiso para hacer esto.",
  conflict: "La versión de este texto cambió. Recarga la página para ver la vigente.",
  consent_version: "La versión de este texto cambió. Recarga la página para ver la vigente.",
  rate_limited: "Hiciste muchos intentos seguidos. Espera unos minutos e inténtalo de nuevo.",
  unavailable: "Esta función todavía no está disponible.",
  too_large: "El formulario es demasiado grande.",
};
const ERROR_RED = "No hay conexión con el servidor. Revisa tu internet e inténtalo de nuevo.";
const ERROR_INESPERADO = "No pudimos completar la solicitud. Inténtalo de nuevo en unos minutos.";

function tokenCsrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

function actualizarCsrf(token) {
  const meta = document.querySelector('meta[name="csrf-token"]');
  if (meta && typeof token === "string" && token) meta.content = token;
}

// Solo rutas internas: nunca una URL absoluta ni de otro origen.
function rutaInterna(valor) {
  return typeof valor === "string" && valor.startsWith("/") && !valor.startsWith("//") ? valor : null;
}

function limpiarErrores(form) {
  for (const error of form.querySelectorAll(".campo__error")) {
    error.hidden = true;
    error.textContent = "";
  }
  for (const entrada of form.querySelectorAll("[aria-invalid]")) entrada.removeAttribute("aria-invalid");
  const resumen = form.querySelector("[data-resumen-errores]");
  if (resumen) {
    resumen.hidden = true;
    resumen.querySelector("ul").replaceChildren();
  }
}

function mostrarErrores(form, errores) {
  const resumen = form.querySelector("[data-resumen-errores]");
  const lista = resumen?.querySelector("ul");
  for (const { campo, texto } of errores) {
    const item = document.createElement("li");
    if (campo) {
      const entrada = form.elements.namedItem(campo);
      const destino = form.querySelector(`#error-${CSS.escape(campo)}`);
      if (entrada) entrada.setAttribute("aria-invalid", "true");
      if (destino) {
        destino.textContent = texto;
        destino.hidden = false;
      }
      const enlace = document.createElement("a");
      enlace.href = `#campo-${campo}`;
      enlace.textContent = texto;
      item.append(enlace);
    } else {
      item.textContent = texto;
    }
    lista?.append(item);
  }
  if (resumen) {
    resumen.hidden = false;
    resumen.focus();
  }
}

function mostrarResultado(form, texto) {
  const caja = form.closest("[data-zona-formulario]")?.querySelector("[data-resultado]") ?? form.querySelector("[data-resultado]");
  if (!caja) return;
  caja.querySelector("[data-resultado-texto]").textContent = texto;
  caja.hidden = false;
}

// Validación local con las mismas reglas que el servidor, para avisar antes de gastar un intento.
function validar(form) {
  const errores = [];
  for (const entrada of form.querySelectorAll("input")) {
    if (entrada.type === "hidden" || entrada.disabled) continue;
    const etiqueta = form.querySelector(`label[for="${entrada.id}"]`)?.textContent.replace("(opcional)", "").trim() ?? entrada.name;
    if (entrada.required && !entrada.value.trim()) {
      errores.push({ campo: entrada.name, texto: `Escribe ${etiqueta.toLowerCase()}.` });
    } else if (entrada.value && entrada.minLength > 0 && entrada.value.length < entrada.minLength) {
      errores.push({ campo: entrada.name, texto: `${etiqueta} debe tener al menos ${entrada.minLength} caracteres.` });
    } else if (entrada.type === "email" && entrada.value && !entrada.checkValidity()) {
      errores.push({ campo: entrada.name, texto: "Escribe un correo con el formato nombre@dominio.com." });
    }
  }
  const confirmacion = form.elements.namedItem("confirmacion");
  const clave = form.elements.namedItem("password");
  if (confirmacion && clave && confirmacion.value && confirmacion.value !== clave.value) {
    errores.push({ campo: "confirmacion", texto: "Las dos contraseñas no coinciden." });
  }
  return errores;
}

function datosDe(form, enviador, tokenEnlace) {
  const datos = {};
  for (const entrada of form.querySelectorAll("input[name], select[name][data-enviar]")) {
    if (entrada.hasAttribute("data-no-enviar") || entrada.type === "hidden") continue;
    datos[entrada.name] = entrada.value;
  }
  for (const fijo of form.querySelectorAll("input[type=hidden][data-json]")) {
    datos[fijo.name] = fijo.value;
  }
  // Botones con data-valor: el booleano de aceptar o retirar un consentimiento.
  if (enviador?.dataset.campo) datos[enviador.dataset.campo] = enviador.dataset.valor === "true";
  if (form.dataset.token !== undefined) datos.token = tokenEnlace;
  return datos;
}

async function enviar(form, datos) {
  return fetch(form.dataset.api, {
    method: form.dataset.metodo ?? "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRFToken": tokenCsrf() },
    body: JSON.stringify(datos),
  });
}

function preparar(form) {
  let tokenEnlace = null;
  if (form.dataset.token !== undefined) {
    tokenEnlace = tomarTokenDeEnlace(); // quita el fragmento del historial antes de cualquier solicitud
    if (!tokenEnlace) {
      mostrarErrores(form, [{ texto: form.dataset.tokenInvalido ?? "El enlace no es válido o ya se usó. Pide uno nuevo." }]);
      for (const control of form.querySelectorAll("input, button")) control.disabled = true;
      return;
    }
  }

  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const boton = evento.submitter ?? form.querySelector("button[type=submit]");
    limpiarErrores(form);
    const errores = validar(form);
    if (errores.length) {
      mostrarErrores(form, errores);
      return;
    }
    boton?.setAttribute("aria-disabled", "true");
    boton?.setAttribute("disabled", "");
    form.setAttribute("aria-busy", "true");
    try {
      const respuesta = await enviar(form, datosDe(form, boton, tokenEnlace));
      if (respuesta.ok) {
        if (respuesta.headers.get("Content-Type")?.includes("application/json")) {
          const cuerpo = await respuesta.json();
          actualizarCsrf(cuerpo.csrf_token); // el login rota el token
        }
        const destino = rutaInterna(form.dataset.exito);
        if (destino) {
          window.location.assign(destino);
          return;
        }
        if (form.dataset.mensajeExito) mostrarResultado(form, form.dataset.mensajeExito);
        if (form.dataset.recargar !== undefined) window.location.reload();
        form.reset();
        return;
      }
      let codigo = null;
      try {
        codigo = (await respuesta.json())?.error?.code ?? null;
      } catch {
        codigo = null;
      }
      const propio = form.dataset[`error${respuesta.status}`];
      mostrarErrores(form, [{ texto: propio ?? MENSAJES[codigo] ?? ERROR_INESPERADO }]);
    } catch {
      mostrarErrores(form, [{ texto: ERROR_RED }]);
    } finally {
      boton?.removeAttribute("aria-disabled");
      boton?.removeAttribute("disabled");
      form.removeAttribute("aria-busy");
    }
  });
}

for (const form of document.querySelectorAll("form[data-api]")) preparar(form);
