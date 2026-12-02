// Check-ins de 1 clic (RC-10..12). Cada envío lleva una Idempotency-Key estable: si la red
// falla y se reintenta, el servidor cuenta un solo evento (T-ACTIVITY). El cliente no inventa
// actividad: solo envía lo que la persona eligió; los eventos pasivos los genera el servidor.

function tokenCsrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

function clave() {
  return crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function preparar(caja) {
  const resultado = caja.querySelector("[data-resultado]");
  const botones = [...caja.querySelectorAll("[data-valor]")];
  let idempotencia = clave(); // misma clave para los reintentos de este check-in

  async function enviar(cuerpo) {
    botones.forEach((b) => (b.disabled = true));
    resultado.textContent = "Guardando…";
    try {
      const respuesta = await fetch(caja.dataset.api, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": tokenCsrf(), "Idempotency-Key": idempotencia },
        body: JSON.stringify(cuerpo),
      });
      if (respuesta.ok) {
        resultado.textContent = cuerpo.omitido ? "Listo, lo omitimos por ahora." : "¡Gracias! Quedó guardado.";
        caja.querySelector("[data-omitir]")?.remove();
        return;
      }
      if (respuesta.status === 409) {
        resultado.textContent = "Ya respondiste esta pregunta por hoy. ¡Gracias!";
        return;
      }
      throw new Error(String(respuesta.status));
    } catch {
      resultado.textContent = "No se pudo guardar. Inténtalo de nuevo.";
      botones.forEach((b) => (b.disabled = false)); // se reintenta con la MISMA clave
    }
  }

  for (const boton of botones) {
    boton.addEventListener("click", () => {
      botones.forEach((b) => b.setAttribute("aria-pressed", String(b === boton)));
      const cuerpo = { tipo: caja.dataset.tipo, momento: caja.dataset.momento, valor: Number(boton.dataset.valor) };
      if (caja.dataset.modulo) cuerpo.modulo = caja.dataset.modulo;
      const comentario = caja.querySelector("[data-comentario]")?.value.trim();
      if (comentario) cuerpo.comentario = comentario;
      enviar(cuerpo);
    });
  }
  caja.querySelector("[data-omitir]")?.addEventListener("click", () => {
    idempotencia = clave();
    enviar({ tipo: caja.dataset.tipo, momento: caja.dataset.momento, omitido: true, ...(caja.dataset.modulo ? { modulo: caja.dataset.modulo } : {}) });
  });
}

document.querySelectorAll("[data-checkin]").forEach(preparar);
