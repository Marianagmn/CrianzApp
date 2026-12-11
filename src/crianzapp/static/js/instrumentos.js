// Cuestionarios (RC-21). Valida que todo esté respondido, envía enteros y muestra un
// resumen de errores con enlaces a cada pregunta sin responder (WCAG 3.3.1).

import { clave } from "./idempotencia.js";

const form = document.querySelector("form[data-cuestionario]");

function tokenCsrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

if (form) {
  const items = [...form.querySelectorAll("[data-item]")];
  const resumen = form.querySelector("[data-resumen-errores]");
  const resultado = form.querySelector("[data-resultado]");
  let ultimoCuerpo = "";
  let idempotencia = "";

  function mostrarFaltantes(faltantes) {
    const lista = resumen.querySelector("ul");
    lista.replaceChildren();
    for (const item of items) {
      const error = item.querySelector(".campo__error");
      const falta = faltantes.includes(item);
      error.hidden = !falta;
      error.textContent = falta ? "Elige una opción." : "";
      if (falta) {
        const enlace = document.createElement("a");
        enlace.href = `#${item.querySelector("input").id || ""}`;
        enlace.textContent = `Falta responder: ${item.querySelector("legend").textContent.trim()}`;
        enlace.addEventListener("click", (e) => {
          e.preventDefault();
          item.querySelector("input").focus();
        });
        const li = document.createElement("li");
        li.append(enlace);
        lista.append(li);
      }
    }
    resumen.hidden = faltantes.length === 0;
    if (faltantes.length) resumen.focus();
  }

  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const faltantes = items.filter((item) => !item.querySelector("input:checked"));
    mostrarFaltantes(faltantes);
    if (faltantes.length) return;
    const respuestas = Object.fromEntries(
      items.map((item) => [item.dataset.item, Number(item.querySelector("input:checked").value)]),
    );
    const cuerpo = JSON.stringify({ version: form.dataset.version, respuestas });
    if (cuerpo !== ultimoCuerpo) {
      idempotencia = clave();
      ultimoCuerpo = cuerpo;
    }
    const boton = form.querySelector("button[type=submit]");
    boton.disabled = true;
    resultado.textContent = "Enviando…";
    try {
      const respuesta = await fetch(form.dataset.guardar, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": tokenCsrf(), "Idempotency-Key": idempotencia },
        body: cuerpo,
      });
      resultado.textContent = respuesta.ok
        ? "¡Gracias! Tus respuestas quedaron guardadas."
        : respuesta.status === 409
          ? "Ya respondiste este cuestionario en esta etapa."
          : "No se pudieron guardar. Inténtalo de nuevo.";
      boton.disabled = respuesta.ok;
    } catch {
      resultado.textContent = "No hay conexión con el servidor. Inténtalo de nuevo.";
      boton.disabled = false;
    }
  });
}
