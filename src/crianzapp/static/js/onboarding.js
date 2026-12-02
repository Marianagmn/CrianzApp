// Caracterización multipaso (wireframe 1b): una pregunta por paso, progreso visible,
// «Atrás» nunca borra lo respondido. Sin JavaScript se ven todas las preguntas juntas.
// Lee y guarda por la API same-origin (docs/seguridad/integracion-estudio.md).

const form = document.querySelector("form[data-onboarding]");
const API = "/api/v1/me/onboarding";
// La API responde 404 igual si falta el vínculo con un grupo o el consentimiento de investigación
// (no revela cuál); el texto cubre ambos y la página enlaza a «Tus consentimientos».
const SIN_ACCESO =
  "Todavía no puedes responder: tu cuenta debe estar vinculada a un grupo del programa y haber aceptado " +
  "la finalidad de investigación en «Tus consentimientos».";

function tokenCsrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

function mostrarError(texto, desactivar = false) {
  const resumen = form.querySelector("[data-resumen-errores]");
  const lista = resumen.querySelector("ul");
  const item = document.createElement("li");
  item.textContent = texto;
  lista.replaceChildren(item);
  resumen.hidden = false;
  resumen.focus();
  if (desactivar) for (const control of form.querySelectorAll("input, button")) control.disabled = true;
}

if (form) {
  const pasos = [...form.querySelectorAll("[data-paso]")];
  const progreso = form.querySelector("[data-progreso]");
  const anterior = form.querySelector("[data-anterior]");
  const siguiente = form.querySelector("[data-siguiente]");
  const guardar = form.querySelector("[data-guardar]");
  let actual = 0;

  function mostrar(indice, enfocar = true) {
    actual = indice;
    pasos.forEach((paso, i) => {
      paso.hidden = i !== indice;
    });
    progreso.textContent = `Paso ${indice + 1} de ${pasos.length}`;
    anterior.hidden = indice === 0;
    siguiente.hidden = indice === pasos.length - 1;
    guardar.hidden = indice !== pasos.length - 1;
    if (enfocar) pasos[indice].querySelector("legend").setAttribute("tabindex", "-1");
    if (enfocar) pasos[indice].querySelector("legend").focus();
  }

  function respondido(paso) {
    return paso.querySelector("input:checked") !== null;
  }

  function marcarFalta(paso) {
    const error = paso.querySelector(".campo__error");
    error.textContent = "Elige una opción. Si prefieres no responder, elige «Prefiero no decirlo».";
    error.hidden = false;
    paso.querySelector("input").focus();
  }

  function limpiar(paso) {
    paso.querySelector(".campo__error").hidden = true;
  }

  siguiente.addEventListener("click", () => {
    if (!respondido(pasos[actual])) return marcarFalta(pasos[actual]);
    limpiar(pasos[actual]);
    mostrar(actual + 1);
  });
  anterior.addEventListener("click", () => mostrar(actual - 1));

  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const pendiente = pasos.findIndex((paso) => !respondido(paso));
    if (pendiente !== -1) {
      mostrar(pendiente);
      return marcarFalta(pasos[pendiente]);
    }
    const answers = Object.fromEntries(pasos.map((paso) => [paso.dataset.campo, paso.querySelector("input:checked").value]));
    guardar.disabled = true;
    try {
      const respuesta = await fetch(API, {
        method: "PUT",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": tokenCsrf() },
        body: JSON.stringify({ version: form.dataset.version, answers }),
      });
      if (respuesta.ok) {
        window.location.assign(form.dataset.exito.startsWith("/") ? form.dataset.exito : "/");
        return;
      }
      const codigo = (await respuesta.json().catch(() => null))?.error?.code;
      if (codigo === "onboarding_version") mostrarError("Las preguntas cambiaron mientras respondías. Recarga la página.");
      else if (respuesta.status === 404 || respuesta.status === 403)
        mostrarError(SIN_ACCESO);
      else mostrarError("No pudimos guardar tus respuestas. Inténtalo de nuevo en unos minutos.");
    } catch {
      mostrarError("No hay conexión con el servidor. Revisa tu internet e inténtalo de nuevo.");
    } finally {
      guardar.disabled = false;
    }
  });

  // Respuestas guardadas: se marcan para poder corregirlas (RF-04).
  (async () => {
    try {
      const respuesta = await fetch(API, { credentials: "same-origin" });
      if (respuesta.status === 404 || respuesta.status === 403) {
        mostrarError(SIN_ACCESO, true);
        return;
      }
      const datos = respuesta.ok ? await respuesta.json() : null;
      for (const [campo, codigo] of Object.entries(datos?.onboarding?.answers ?? {})) {
        const opcion = form.querySelector(`input[name="${CSS.escape(campo)}"][value="${CSS.escape(codigo)}"]`);
        if (opcion) opcion.checked = true;
      }
    } catch {
      /* sin respuestas previas: se empieza en blanco */
    }
  })();

  mostrar(0, false);
}
