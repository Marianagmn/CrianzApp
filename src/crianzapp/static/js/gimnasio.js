// Reto del gimnasio (RC-17). El navegador no conoce la respuesta correcta: la decide el
// servidor (Julián) con domain/gimnasio/banco.corregir y devuelve la explicación.
const reto = document.querySelector("[data-reto]");

function tokenCsrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

if (reto) {
  const resultado = reto.querySelector("[data-resultado]");
  const botones = [...reto.querySelectorAll("[data-respuesta]")];
  for (const boton of botones) {
    boton.addEventListener("click", async () => {
      botones.forEach((b) => {
        b.disabled = true;
        b.setAttribute("aria-pressed", String(b === boton));
      });
      const valor = reto.dataset.tipo === "verdadero_falso" ? boton.dataset.respuesta === "true" : boton.dataset.respuesta;
      try {
        const respuesta = await fetch(reto.dataset.api, {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json", "X-CSRFToken": tokenCsrf() },
          body: JSON.stringify({ item: reto.dataset.item, respuesta: valor }),
        });
        if (!respuesta.ok) throw new Error(String(respuesta.status));
        const datos = await respuesta.json();
        const titulo = document.createElement("p");
        titulo.className = "reto__veredicto";
        titulo.textContent = datos.correcta ? "¡Bien visto!" : `Respuesta esperada: ${datos.respuesta_correcta}.`;
        const explicacion = document.createElement("p");
        explicacion.textContent = datos.explicacion;
        resultado.replaceChildren(titulo, explicacion);
        if (Array.isArray(datos.insignias_nuevas)) {
          for (const nombre of datos.insignias_nuevas) {
            const aviso = document.createElement("p");
            aviso.textContent = `Ganaste la insignia «${nombre}».`;
            resultado.append(aviso);
          }
        }
      } catch {
        resultado.textContent = "No se pudo enviar. Inténtalo de nuevo.";
        botones.forEach((b) => (b.disabled = false));
      }
    });
  }
}
