// Flujo editorial (RF-17): crear y editar borradores, subir recursos y crear versiones nuevas.
// Todo el contenido es texto plano: el servidor arma y valida los bloques. Los mensajes se
// escriben con textContent. Sin código en línea (CSP 'self').

const MENSAJES = {
  invalid_content: "Revisa los campos: hay datos que no cumplen las reglas del contenido.",
  invalid_state: "La versión cambió de estado. Recarga la página.",
  forbidden: "Tu rol no permite esta acción.",
  tipo_no_admitido: "Solo se aceptan PNG, JPEG, WebP o PDF.",
  tipo_no_coincide: "El tipo del archivo no coincide con su contenido.",
  extension_no_coincide: "La extensión del archivo no coincide con su contenido.",
  demasiado_grande: "El archivo supera el tamaño permitido.",
  pdf_activo: "El PDF contiene acciones activas (por ejemplo, JavaScript) y no se acepta.",
  too_large: "El archivo es demasiado grande.",
  unavailable: "Las subidas no están habilitadas en este entorno.",
};

function csrf() {
  return document.querySelector('meta[name="csrf-token"]')?.content ?? "";
}

function avisar(form, texto) {
  const caja = form.querySelector("[data-resultado-editorial]");
  if (caja) caja.textContent = texto;
}

async function pedir(url, metodo, cuerpo) {
  const json = !(cuerpo instanceof FormData);
  const respuesta = await fetch(url, {
    method: metodo,
    credentials: "same-origin",
    headers: { "X-CSRFToken": csrf(), ...(json ? { "Content-Type": "application/json" } : {}) },
    body: json ? JSON.stringify(cuerpo) : cuerpo,
  });
  let datos = {};
  try {
    datos = await respuesta.json();
  } catch {
    datos = {};
  }
  return { respuesta, datos };
}

function error(datos) {
  const codigo = datos?.error?.code;
  const problemas = datos?.error?.problems;
  if (Array.isArray(problemas) && problemas.length) return problemas.join(" ");
  return MENSAJES[codigo] ?? "No se pudo guardar. Inténtalo de nuevo.";
}

// Bloques de texto y resumen desde los campos; los demás bloques (infografías, videos, PDF) se conservan.
function bloques(form, previos) {
  const [primera, ...resto] = form.elements.namedItem("texto").value.trim().split(/\n\s*\n/);
  const lineas = primera.split("\n");
  const titulo = lineas.shift().trim();
  const parrafos = [...(lineas.length ? [lineas.join(" ").trim()] : []), ...resto.map((p) => p.trim())].filter(Boolean);
  const puntos = form.elements.namedItem("resumen").value.split("\n").map((p) => p.trim()).filter(Boolean);
  const otros = previos.filter((b) => b.formato !== "texto" && b.formato !== "resumen");
  return [{ formato: "texto", titulo, parrafos }, ...otros, ...(puntos.length ? [{ formato: "resumen", puntos }] : [])];
}

function version(form, previos) {
  return {
    titulo: form.elements.namedItem("titulo").value.trim(),
    descripcion: form.elements.namedItem("descripcion").value.trim(),
    minutos: Number.parseInt(form.elements.namedItem("minutos").value, 10),
    bloques: bloques(form, previos),
  };
}

for (const form of document.querySelectorAll("form[data-editorial-crear]")) {
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const datos = { slug: form.elements.namedItem("slug").value.trim(), principio: form.elements.namedItem("principio").value, ...version(form, []) };
    const { respuesta, datos: r } = await pedir("/api/v1/editorial/items", "POST", datos);
    if (respuesta.ok) window.location.assign(`/editorial/versiones/${encodeURIComponent(r.version)}`);
    else avisar(form, error(r));
  });
}

for (const form of document.querySelectorAll("form[data-editorial-editar]")) {
  const previos = JSON.parse(form.dataset.bloques || "[]");
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const { respuesta, datos } = await pedir(form.dataset.editorialEditar, "PUT", version(form, previos));
    if (respuesta.ok) window.location.reload();
    else avisar(form, error(datos));
  });
}

for (const form of document.querySelectorAll("form[data-editorial-subir]")) {
  const previos = JSON.parse(form.dataset.bloques || "[]");
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const archivo = form.elements.namedItem("archivo").files[0];
    const titulo = form.elements.namedItem("titulo").value.trim();
    if (!archivo || !titulo) return avisar(form, "Elige un archivo y escribe su título.");
    const cuerpo = new FormData();
    cuerpo.append("archivo", archivo);
    const { respuesta, datos } = await pedir(form.dataset.editorialSubir, "POST", cuerpo);
    if (!respuesta.ok) return avisar(form, error(datos));
    const nuevo = datos.tipo === "application/pdf"
      ? { formato: "descargable", recurso: datos.recurso, nombre: titulo, tipo: datos.tipo, bytes: datos.bytes }
      : { formato: "infografia", recurso: datos.recurso, titulo };
    const editor = document.querySelector("form[data-editorial-editar]");
    const actual = { ...version(editor, previos), bloques: [...previos, nuevo] };
    const guardado = await pedir(form.dataset.version, "PUT", actual);
    if (guardado.respuesta.ok) window.location.reload();
    else avisar(form, error(guardado.datos));
  });
}

for (const form of document.querySelectorAll("form[data-editorial-nueva]")) {
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const { respuesta, datos } = await pedir(form.dataset.editorialNueva, "POST", {});
    if (respuesta.ok) window.location.assign(`/editorial/versiones/${encodeURIComponent(datos.version)}`);
    else avisar(form, error(datos));
  });
}

// Transiciones del flujo: si el servidor rechaza, se muestran los problemas concretos y reciben el foco.
for (const form of document.querySelectorAll("form[data-editorial-transicion]")) {
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const nota = form.elements.namedItem("nota");
    const caja = form.querySelector("[data-errores-editorial]");
    if (nota && !nota.value.trim()) {
      caja.textContent = "Escribe qué hay que cambiar.";
      caja.hidden = false;
      caja.focus();
      return;
    }
    const cuerpo = { accion: form.dataset.accion, ...(nota ? { nota: nota.value.trim() } : {}) };
    const { respuesta, datos } = await pedir(form.dataset.editorialTransicion, "POST", cuerpo);
    if (respuesta.ok) return window.location.reload();
    caja.textContent = error(datos);
    caja.hidden = false;
    caja.focus();
  });
}
