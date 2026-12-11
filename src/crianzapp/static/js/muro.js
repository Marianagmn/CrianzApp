// Muro de conexión (RC-18). Publicar envía a revisión (pre-moderación, SUP-11): nada aparece
// en el feed hasta que el equipo lo aprueba. Reaccionar y reportar van por la API de Julián.

function tokenCsrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

async function enviar(url, cuerpo) {
  return fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRFToken": tokenCsrf() },
    body: JSON.stringify(cuerpo),
  });
}

const publicar = document.querySelector("[data-muro-publicar]");
if (publicar) {
  const form = publicar.querySelector("form");
  const resultado = publicar.querySelector("[data-resultado]");
  const error = publicar.querySelector("#error-texto");
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const texto = form.elements.namedItem("texto").value.trim();
    error.hidden = true;
    if (!texto) {
      error.textContent = "Escribe tu mensaje.";
      error.hidden = false;
      form.elements.namedItem("texto").focus();
      return;
    }
    const cuerpo = { tipo: form.querySelector("input[name=tipo]:checked").value, texto, anonima: form.elements.namedItem("anonima").checked };
    try {
      const respuesta = await enviar(publicar.dataset.api, cuerpo);
      if (respuesta.status === 429) throw new Error("limite");
      if (!respuesta.ok) throw new Error(String(respuesta.status));
      form.reset();
      resultado.textContent = "¡Gracias! Tu publicación quedó en revisión; aparecerá cuando el equipo la apruebe.";
    } catch (e) {
      resultado.textContent = e.message === "limite" ? "Publicaste varias veces seguidas. Espera un rato." : "No se pudo enviar. Inténtalo de nuevo.";
    }
  });
}

for (const grupo of document.querySelectorAll("[data-reacciones]")) {
  for (const boton of grupo.querySelectorAll("[data-reaccion]")) {
    boton.addEventListener("click", async () => {
      if (boton.getAttribute("aria-pressed") === "true") return;
      const respuesta = await enviar(grupo.dataset.api, { tipo: boton.dataset.reaccion });
      if (respuesta.ok) {
        boton.setAttribute("aria-pressed", "true");
        const conteo = boton.querySelector("[data-conteo]");
        const datos = await respuesta.json().catch(() => ({}));
        conteo.textContent = String(datos.conteo ?? Number(conteo.textContent) + 1);
      }
    });
  }
  const reportar = grupo.querySelector("[data-reportar]");
  reportar?.addEventListener("click", async () => {
    const respuesta = await enviar(reportar.dataset.api, {});
    reportar.textContent = respuesta.ok ? "Reportado. Gracias por avisar." : "No se pudo reportar.";
    reportar.disabled = respuesta.ok;
  });
}
