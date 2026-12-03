// Check-ins de 1 clic (RC-10..12). Cada envío lleva una Idempotency-Key estable: si la red
// falla y se reintenta, el servidor cuenta un solo evento (T-ACTIVITY). El cliente no inventa
// actividad: solo envía lo que la persona eligió; los eventos pasivos los genera el servidor.

import { clave } from "./idempotencia.js";

function tokenCsrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

function preparar(caja) {
  const resultado = caja.querySelector("[data-resultado]");
  const botones = [...caja.querySelectorAll("[data-valor]")];
  const omitir = caja.querySelector("[data-omitir]");
  const acciones = omitir ? [...botones, omitir] : botones;
  let ultimoCuerpo = "";
  let idempotencia = "";

  async function enviar(cuerpo) {
    const serializado = JSON.stringify(cuerpo);
    if (serializado !== ultimoCuerpo) {
      idempotencia = clave();
      ultimoCuerpo = serializado;
    }
    acciones.forEach((b) => (b.disabled = true));
    resultado.textContent = "Guardando…";
    try {
      const respuesta = await fetch(caja.dataset.api, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": tokenCsrf(), "Idempotency-Key": idempotencia },
        body: serializado,
      });
      if (respuesta.ok) {
        resultado.textContent = cuerpo.omitido ? "Listo, lo omitimos por ahora." : "¡Gracias! Quedó guardado.";
        omitir?.remove();
        return;
      }
      if (respuesta.status === 409) {
        resultado.textContent = "Ya respondiste esta pregunta por hoy o se cerró el periodo.";
        return;
      }
      if (respuesta.status === 403) {
        resultado.textContent = "Revisa tus consentimientos. Puedes enviar la valoración sin comentario.";
        acciones.forEach((b) => (b.disabled = false));
        return;
      }
      throw new Error(String(respuesta.status));
    } catch {
      resultado.textContent = "No se pudo guardar. Inténtalo de nuevo.";
      acciones.forEach((b) => (b.disabled = false));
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
  omitir?.addEventListener("click", () => {
    enviar({ tipo: caja.dataset.tipo, momento: caja.dataset.momento, omitido: true, ...(caja.dataset.modulo ? { modulo: caja.dataset.modulo } : {}) });
  });
}

document.querySelectorAll("[data-checkin]").forEach(preparar);
