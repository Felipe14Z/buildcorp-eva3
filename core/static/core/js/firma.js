/*
 * FIRMA DIGITAL con <canvas>.
 * - Permite dibujar con mouse o con el dedo (pantallas táctiles).
 * - Al enviar el formulario guarda la firma como imagen PNG (base64)
 *   en el campo oculto "firma" que recibe Django.
 */
(function () {
  const canvas = document.getElementById("firma-canvas");
  const campo = document.getElementById("id_firma");
  const form = document.getElementById("form-firma");
  if (!canvas || !campo || !form) return;

  const ctx = canvas.getContext("2d");
  let dibujando = false;
  let hayTrazo = false;

  // Fondo blanco para que el PNG no quede transparente
  function limpiar() {
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = "#111";
    ctx.lineWidth = 2.5;
    ctx.lineCap = "round";
    hayTrazo = false;
    campo.value = "";
  }

  // Convierte la posición del mouse/dedo a coordenadas del canvas
  function posicion(e) {
    const r = canvas.getBoundingClientRect();
    const p = e.touches ? e.touches[0] : e;
    return {
      x: (p.clientX - r.left) * (canvas.width / r.width),
      y: (p.clientY - r.top) * (canvas.height / r.height),
    };
  }

  function inicio(e) { e.preventDefault(); dibujando = true; const p = posicion(e); ctx.beginPath(); ctx.moveTo(p.x, p.y); }
  function mover(e) { if (!dibujando) return; e.preventDefault(); const p = posicion(e); ctx.lineTo(p.x, p.y); ctx.stroke(); hayTrazo = true; }
  function fin() { dibujando = false; }

  canvas.addEventListener("mousedown", inicio);
  canvas.addEventListener("mousemove", mover);
  window.addEventListener("mouseup", fin);
  canvas.addEventListener("touchstart", inicio, { passive: false });
  canvas.addEventListener("touchmove", mover, { passive: false });
  canvas.addEventListener("touchend", fin);

  document.getElementById("firma-limpiar").addEventListener("click", limpiar);

  // Antes de enviar: valida que haya firma y la guarda en el campo oculto
  form.addEventListener("submit", function (e) {
    if (!hayTrazo) {
      e.preventDefault();
      alert("Debe firmar en el recuadro antes de continuar.");
      return;
    }
    campo.value = canvas.toDataURL("image/png");
  });

  limpiar();
})();
