/* BuildCorp · Frontend (EVA 4) — consume la API a través de API Gateway con JWT.
   Todo el contenido dinámico se inserta con textContent (sin innerHTML) para evitar XSS. */
"use strict";
const API = "https://b7l6ribcq6.execute-api.us-east-1.amazonaws.com";
const $ = (id) => document.getElementById(id);
const S = {
  get access() { try { return sessionStorage.getItem("bc_access"); } catch (_) { return null; } },
  get refresh() { try { return sessionStorage.getItem("bc_refresh"); } catch (_) { return null; } },
  set(a, r) { try { a ? sessionStorage.setItem("bc_access", a) : sessionStorage.removeItem("bc_access");
                    r ? sessionStorage.setItem("bc_refresh", r) : sessionStorage.removeItem("bc_refresh"); } catch (_) {} },
  me: null,
};

/* ---------- utilidades ---------- */
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  let val;
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k === "class") e.className = v;
    else if (k === "value") val = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) { if (c == null || c === false) continue; e.append(c.nodeType ? c : document.createTextNode(String(c))); }
  if (val !== undefined) e.value = val;
  return e;
}
const fecha = (s) => (s ? new Date(s).toLocaleDateString("es-CL") : "—");
const money = (n) => "$" + Number(n || 0).toLocaleString("es-CL");
const BADGE = { DISPONIBLE: "success", EN_USO: "primary", MANTENIMIENTO: "warning", BAJA: "secondary",
  VIGENTE: "primary", MOROSO: "danger", DEVUELTO: "secondary", PROGRAMADO: "warning", COMPLETADO: "success", CANCELADO: "secondary" };
const badge = (txt, clave) => h("span", { class: "badge text-bg-" + (BADGE[clave] || "secondary") }, txt);
const KPI = { "Disponible": "DISPONIBLE", "En Uso": "EN_USO", "Mantenimiento": "MANTENIMIENTO", "Dado de Baja": "BAJA" };

let flash = false;
function aviso(texto, tipo = "success") {
  const box = $("mensajes");
  box.replaceChildren(h("div", { class: `alert alert-${tipo} alert-dismissible fade show` }, texto,
    h("button", { type: "button", class: "btn-close", "data-bs-dismiss": "alert" })));
  window.scrollTo(0, 0);
}
const limpiarAviso = () => { if (flash) { flash = false; return; } $("mensajes").replaceChildren(); };

class ApiError extends Error { constructor(status, data) { super("api"); this.status = status; this.data = data; } }
function textoError(e) {
  if (!(e instanceof ApiError)) return e.message || "Error inesperado.";
  if (e.status === 429) return "Demasiadas solicitudes: se alcanzó el límite de peticiones (HTTP 429). Espera unos segundos e inténtalo de nuevo.";
  if (e.status === 403) return "No tienes permiso para realizar esta acción (HTTP 403).";
  if (e.status === 401) return "Credenciales incorrectas o sesión expirada.";
  if (e.status === 409) return (e.data && e.data.detalle) || "No se puede eliminar: el registro tiene datos asociados.";
  if (e.status >= 500) return "El servidor tuvo un problema (HTTP " + e.status + "). Inténtalo más tarde.";
  const d = e.data;
  if (d && typeof d === "object") {
    return Object.entries(d).map(([k, v]) => (k === "detail" || k === "detalle" || k === "non_field_errors" ? "" : k + ": ") +
      (Array.isArray(v) ? v.join(" ") : v)).join(" · ");
  }
  return "Error " + e.status;
}

async function refrescar() {
  if (!S.refresh) return false;
  try {
    const r = await fetch(API + "/api/auth/refresh/", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh: S.refresh }) });
    if (!r.ok) return false;
    const d = await r.json(); S.set(d.access, d.refresh || S.refresh); return true;
  } catch (_) { return false; }
}
async function api(path, { method = "GET", body } = {}) {
  const ir = () => fetch(API + path, { method, headers: Object.assign({ "Content-Type": "application/json" }, S.access ? { Authorization: "Bearer " + S.access } : {}), body: body ? JSON.stringify(body) : undefined });
  let r;
  try { r = await ir(); } catch (_) { throw new Error("No se pudo conectar con el servidor. Revisa tu conexión o inténtalo más tarde."); }
  if (r.status === 401 && S.refresh && !path.startsWith("/api/auth/")) {
    if (await refrescar()) r = await ir(); else { salir(); throw new Error("Tu sesión expiró. Vuelve a iniciar sesión."); }
  }
  if (r.status === 204) return null;
  let data = null; try { data = await r.json(); } catch (_) {}
  if (!r.ok) throw new ApiError(r.status, data);
  return data;
}
async function todos(path) {
  let out = [], p = 1;
  for (;;) {
    const d = await api(path + (path.includes("?") ? "&" : "?") + "page=" + p);
    out = out.concat(d.results || []);
    if (!d.next) return out; p++;
  }
}

/* ---------- sesión y barra de navegación ---------- */
function barra() {
  const on = !!S.me;
  const op = on && (S.me.es_admin || S.me.es_responsable);
  $("nav-links").classList.toggle("d-none", !op);
  $("nav-alertas").classList.toggle("d-none", !op);
  $("nav-config").classList.toggle("d-none", !(on && S.me.es_admin));
  $("nav-user").classList.toggle("d-none", !on);
  $("nav-salir").classList.toggle("d-none", !on);
  if (on) $("nav-user").textContent = "👤 " + S.me.username;
}
async function actualizarAlertas() {
  try {
    const r = await api("/api/resumen/"), n = r.alertas_sin_leer, b = $("nav-alertas-n");
    b.textContent = n; b.classList.toggle("d-none", !n); return r;
  } catch (_) { return null; }
}
function salir() { S.set(null, null); S.me = null; barra(); location.hash = "#/login"; render(); }
$("nav-salir").addEventListener("click", salir);

/* ---------- componentes ---------- */
const card = (...k) => h("div", { class: "card shadow-sm" }, ...k);
function tabla(cols, filas, vacio = "Sin registros.") {
  return h("div", { class: "table-responsive shadow-sm" }, h("table", { class: "table table-hover align-middle mb-0" },
    h("thead", { class: "table-light" }, h("tr", {}, cols.map((c) => h("th", {}, c[0])))),
    h("tbody", {}, filas.length ? filas.map((f) => h("tr", {}, cols.map((c) => h("td", {}, c[1](f))))) : [h("tr", {}, h("td", { colspan: cols.length, class: "text-muted" }, vacio))])));
}
function campo(etq, input, ayuda) { return h("div", { class: "mb-3" }, h("label", { class: "form-label" }, etq), input, ayuda ? h("div", { class: "form-text" }, ayuda) : null); }

/* lista paginada con búsqueda y filtro */
function vistaLista(cfg) {
  const est = { page: 1, search: "", filtro: "" };
  const cont = h("div", {});
  const q = h("input", { class: "form-control form-control-sm", placeholder: "Buscar…", maxlength: "60" });
  const f = cfg.filtro ? h("select", { class: "form-select form-select-sm" }, h("option", { value: "" }, cfg.filtro.etq),
    cfg.filtro.opts.map((o) => h("option", { value: o[0] }, o[1]))) : null;
  const barraF = h("div", { class: "row g-2 mb-3" },
    cfg.buscar === false ? null : h("div", { class: "col-sm-5 col-md-4" }, q),
    f ? h("div", { class: "col-sm-4 col-md-3" }, f) : null);
  const zona = h("div", {});
  async function cargar() {
    try {
      let url = cfg.path + "?page=" + est.page;
      if (est.search) url += "&search=" + encodeURIComponent(est.search);
      if (est.filtro) url += "&" + cfg.filtro.param + "=" + encodeURIComponent(est.filtro);
      if (cfg.extraQs) url += "&" + cfg.extraQs;
      const [d, ctx] = await Promise.all([api(url), cfg.contexto ? cfg.contexto() : null]);
      const total = Math.max(1, Math.ceil(d.count / 20));
      zona.replaceChildren(tabla(cfg.cols(ctx), d.results),
        h("div", { class: "d-flex justify-content-between align-items-center mt-2 small text-muted" },
          h("span", {}, d.count + " registro(s)"),
          h("div", { class: "btn-group btn-group-sm" },
            h("button", { class: "btn btn-outline-secondary", disabled: est.page <= 1, onclick: () => { est.page--; cargar(); } }, "«"),
            h("span", { class: "btn btn-outline-secondary disabled" }, "Pág. " + est.page + " de " + total),
            h("button", { class: "btn btn-outline-secondary", disabled: !d.next, onclick: () => { est.page++; cargar(); } }, "»"))));
    } catch (e) { aviso(textoError(e), "danger"); }
  }
  let t; q.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => { est.search = q.value.trim(); est.page = 1; cargar(); }, 350); });
  if (f) f.addEventListener("change", () => { est.filtro = f.value; est.page = 1; cargar(); });
  cont.append(...[h("div", { class: "d-flex justify-content-between align-items-center mb-3" }, h("h3", { class: "mb-0" }, cfg.titulo), cfg.boton || null),
    cfg.encima, barraF, zona].filter(Boolean));
  cargar();
  return { nodo: cont, recargar: cargar };
}

/* CRUD (Obras, Categorías, Activos, Contratistas): lectura para todos, escritura solo administrador */
function vistaCrud(cfg) {
  const admin = S.me.es_admin;
  let editando = null;
  const inputs = {};
  const form = h("form", { class: "card card-body shadow-sm mb-3 d-none", novalidate: true });
  const titulo = h("h5", {}, "");
  const fila = h("div", { class: "row" });
  cfg.campos.forEach((c) => {
    let inp;
    if (c.t === "check") inp = h("input", { type: "checkbox", class: "form-check-input" });
    else if (c.t === "sel") inp = h("select", { class: "form-select" });
    else if (c.t === "area") inp = h("textarea", { class: "form-control", rows: "2", maxlength: c.max || 500 });
    else if (c.t === "num") inp = h("input", { type: "number", min: "0", step: c.step || "1", class: "form-control" });
    else if (c.t === "date") inp = h("input", { type: "date", class: "form-control" });
    else inp = h("input", { class: "form-control", maxlength: c.max || 200 });
    inputs[c.n] = inp;
    const bloque = c.t === "check" ? h("div", { class: "form-check mb-3" }, inp, h("label", { class: "form-check-label" }, c.l)) : campo(c.l + (c.req ? " *" : ""), inp);
    fila.append(h("div", { class: c.t === "area" ? "col-12" : "col-md-6" }, bloque));
  });
  async function llenar(c) {
    const sel = inputs[c.n], actual = sel.value;
    let opts = c.opts || [];
    if (c.cargar) { try { opts = await c.cargar(); } catch (_) {} }
    sel.replaceChildren(h("option", { value: "" }, c.vacio || "— Selecciona —"), ...opts.map((o) => h("option", { value: o[0] }, o[1])));
    sel.value = actual;
  }
  async function abrir(r) {
    editando = r; titulo.textContent = r ? "Editar" : "Nuevo registro";
    await Promise.all(cfg.campos.filter((c) => c.t === "sel").map(llenar));
    cfg.campos.forEach((c) => {
      const v = r ? r[c.n] : (typeof c.def === "function" ? c.def() : c.def);
      if (c.t === "check") inputs[c.n].checked = r ? !!v : v !== false;
      else inputs[c.n].value = v == null ? "" : v;
    });
    form.classList.remove("d-none"); form.scrollIntoView({ block: "start" }); inputs[cfg.campos[0].n].focus();
  }
  const L = vistaLista({
    titulo: cfg.titulo, path: cfg.path, filtro: cfg.filtro, buscar: cfg.buscar, contexto: cfg.contexto,
    boton: admin ? h("button", { class: "btn btn-warning fw-bold", onclick: () => abrir(null) }, "+ Nuevo") : null,
    encima: form,
    cols: (ctx) => cfg.cols.concat(admin ? [["Acciones", (r) => h("div", { class: "btn-group btn-group-sm" },
      h("button", { class: "btn btn-outline-primary", onclick: () => abrir(r) }, "Editar"),
      h("button", { class: "btn btn-outline-danger", onclick: () => borrar(r) }, "Eliminar"),
      cfg.extra ? cfg.extra(r, () => L.recargar()) : null)]] : []),
  });
  form.append(titulo, fila, h("div", { class: "d-flex gap-2" },
    h("button", { class: "btn btn-warning fw-bold", type: "submit" }, "Guardar"),
    h("button", { class: "btn btn-outline-secondary", type: "button", onclick: () => form.classList.add("d-none") }, "Cancelar")));
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const body = {};
    for (const c of cfg.campos) {
      const el = inputs[c.n]; let v;
      if (c.t === "check") v = el.checked;
      else if (c.t === "sel") v = el.value === "" ? null : (c.txt ? el.value : +el.value);
      else if (c.t === "num") v = el.value === "" ? null : el.value;
      else if (c.t === "date") v = el.value || null;
      else v = el.value.trim();
      if (c.req && (v === "" || v === null)) return aviso("Falta completar: " + c.l, "warning");
      if (v === null && c.t === "num") continue;
      body[c.n] = v;
    }
    try {
      await api(editando ? cfg.path + editando.id + "/" : cfg.path, { method: editando ? "PUT" : "POST", body: Object.assign({}, editando || {}, body) });
      form.classList.add("d-none"); aviso(editando ? "Cambios guardados." : "Registro creado."); L.recargar();
    } catch (e) { aviso(textoError(e), "danger"); }
  });
  async function borrar(r) {
    if (!confirm("¿Eliminar «" + (r.nombre || r.razon_social || r.codigo || r.id) + "»?")) return;
    try { await api(cfg.path + r.id + "/", { method: "DELETE" }); aviso("Eliminado."); L.recargar(); }
    catch (e) { aviso(textoError(e), "danger"); }
  }
  return L.nodo;
}

/* firma digital con canvas */
function firmaBox() {
  const cv = h("canvas", { id: "firma-canvas", width: "600", height: "200" });
  const ctx = cv.getContext("2d"); let dib = false, trazo = false;
  const limpiar = () => { ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, cv.width, cv.height); ctx.strokeStyle = "#111"; ctx.lineWidth = 2.5; ctx.lineCap = "round"; trazo = false; };
  const pos = (e) => { const r = cv.getBoundingClientRect(), p = e.touches ? e.touches[0] : e; return { x: (p.clientX - r.left) * (cv.width / r.width), y: (p.clientY - r.top) * (cv.height / r.height) }; };
  const ini = (e) => { e.preventDefault(); dib = true; const p = pos(e); ctx.beginPath(); ctx.moveTo(p.x, p.y); };
  const mov = (e) => { if (!dib) return; e.preventDefault(); const p = pos(e); ctx.lineTo(p.x, p.y); ctx.stroke(); trazo = true; };
  cv.addEventListener("mousedown", ini); cv.addEventListener("mousemove", mov); window.addEventListener("mouseup", () => { dib = false; });
  cv.addEventListener("touchstart", ini, { passive: false }); cv.addEventListener("touchmove", mov, { passive: false }); cv.addEventListener("touchend", () => { dib = false; });
  limpiar();
  return { nodo: h("div", { class: "mb-3" }, h("label", { class: "form-label" }, "Firma del responsable"),
      h("div", { class: "firma-caja" }, cv), h("button", { type: "button", class: "btn btn-sm btn-outline-secondary mt-2", onclick: limpiar }, "Limpiar firma")),
    vacia: () => !trazo, png: () => cv.toDataURL("image/png") };
}

/* ---------- vistas ---------- */
function vLogin() {
  const u = h("input", { class: "form-control", autocomplete: "username", required: true, autofocus: true });
  const p = h("input", { class: "form-control", type: "password", autocomplete: "current-password", required: true });
  const err = h("div", {});
  const btn = h("button", { class: "btn btn-warning w-100 fw-bold", type: "submit" }, "Ingresar");
  const f = h("form", {}, err, campo("Usuario", u), campo("Contraseña", p), btn);
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault(); btn.disabled = true; err.replaceChildren();
    try {
      const d = await api("/api/auth/login/", { method: "POST", body: { username: u.value.trim(), password: p.value } });
      S.set(d.access, d.refresh); S.me = await api("/api/auth/me/"); barra(); actualizarAlertas(); location.hash = "#/dashboard"; render();
    } catch (e) {
      err.replaceChildren(h("div", { class: "alert alert-danger" }, e instanceof ApiError && e.status === 401 ? "Usuario o contraseña incorrectos." : textoError(e)));
    } finally { btn.disabled = false; }
  });
  return h("div", { class: "row justify-content-center" }, h("div", { class: "col-md-5 col-lg-4" }, card(h("div", { class: "card-body p-4" },
    h("h4", { class: "text-center mb-1" }, "🏗️ BuildCorp"), h("p", { class: "text-center text-muted" }, "Control de herramientas y maquinaria"), f))));
}

async function vDashboard() {
  const [r, mor, mant, al] = await Promise.all([api("/api/resumen/"), api("/api/prestamos/?estado=MOROSO"),
    api("/api/mantenimientos/?estado=PROGRAMADO"), api("/api/alertas/?leida=false")]);
  const cod = await todos("/api/activos/").then((a) => Object.fromEntries(a.map((x) => [x.id, x.codigo]))).catch(() => ({}));
  const ICONO = { DISPONIBLE: "✅", EN_USO: "🚧", MANTENIMIENTO: "🛠️", BAJA: "📦" };
  const estados = Object.entries(r.activos_por_estado);
  const total = estados.reduce((t, e) => t + e[1], 0);
  const pct = (n) => (total ? Math.round((n * 100) / total) : 0);
  const hoyTxt = new Date().toLocaleDateString("es-CL", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const kpi = (etq, n) => { const k = KPI[etq] || "BAJA";
    return h("div", { class: "col-6 col-lg-3" }, h("div", { class: "dash-kpi dk-" + k },
      h("div", { class: "ico" }, ICONO[k]), h("div", {}, h("div", { class: "n" }, n), h("div", { class: "l" }, etq + " · " + pct(n) + "%")))); };
  const seg = (etq, n) => { const d = h("div", { class: "dist-seg dk-" + (KPI[etq] || "BAJA"), title: etq + ": " + n }); d.style.width = pct(n) + "%"; return d; };
  const mini = (icono, etq, n, clase) => h("div", { class: "mini-stat " + (clase || "") }, h("span", { class: "ico" }, icono), h("div", { class: "grow" }, etq), h("div", { class: "n" }, n));
  const panel = (titulo, ...cuerpo) => h("div", { class: "dash-panel" }, h("div", { class: "dash-panel-h" }, titulo), ...cuerpo);
  const vacio = (t) => h("div", { class: "dash-vacio" }, t);
  return h("div", {},
    h("div", { class: "dash-head d-flex flex-wrap justify-content-between align-items-end gap-2 mb-4" },
      h("div", {}, h("h2", { class: "mb-0" }, "Hola, " + S.me.username + " 👋"), h("div", { class: "text-muted" }, hoyTxt.charAt(0).toUpperCase() + hoyTxt.slice(1))),
      h("div", { class: "d-flex flex-wrap gap-2" },
        h("a", { class: "btn btn-warning fw-bold", href: "#/entregar" }, "+ Entregar herramienta"),
        h("a", { class: "btn btn-outline-dark", href: "#/activos" }, "Ver activos"),
        h("a", { class: "btn btn-outline-dark", href: "#/prestamos" }, "Ver préstamos"))),
    h("div", { class: "row g-3 mb-4" }, estados.map((e) => kpi(e[0], e[1]))),
    h("div", { class: "row g-3 mb-4" },
      h("div", { class: "col-lg-8" }, panel("Distribución del inventario",
        h("div", { class: "p-3 dash-body" }, h("div", { class: "dist-bar mb-3" }, total ? estados.map((e) => seg(e[0], e[1])) : null),
          h("div", { class: "d-flex flex-wrap gap-3 small" }, estados.map((e) => h("span", { class: "dist-leg dk-" + (KPI[e[0]] || "BAJA") }, h("i", { class: "dot" }), e[0] + " (" + e[1] + ")")),
            h("span", { class: "ms-auto text-muted" }, "Total: " + total + " activos"))))),
      h("div", { class: "col-lg-4" }, panel("Resumen de préstamos", h("div", { class: "p-2" },
        mini("📋", "Préstamos vigentes", r.prestamos_vigentes), mini("⏰", "Préstamos morosos", r.prestamos_morosos, r.prestamos_morosos ? "alerta" : ""),
        mini("🚫", "Contratistas bloqueados", r.contratistas_bloqueados, r.contratistas_bloqueados ? "alerta" : ""))))),
    h("div", { class: "row g-3" },
      h("div", { class: "col-lg-6" }, panel("⏰ Morosidad en devoluciones", mor.results.length ? h("ul", { class: "dash-list" }, mor.results.map((p) =>
        h("li", {}, h("span", { class: "code-pill" }, p.activo_codigo), h("div", { class: "grow" }, h("div", { class: "fw-semibold" }, p.contratista_nombre), h("small", { class: "text-danger" }, p.dias_atraso + " día(s) de atraso")),
          h("a", { class: "btn btn-sm btn-dark", href: "#/devolver/" + p.id }, "Recibir")))) : vacio("Sin morosidad 🎉"))),
      h("div", { class: "col-lg-6" }, panel("🔧 Mantenimientos pendientes", mant.results.length ? h("ul", { class: "dash-list" }, mant.results.map((m) =>
        h("li", {}, h("span", { class: "code-pill" }, cod[m.activo] || "#" + m.activo), h("div", { class: "grow" }, h("div", { class: "fw-semibold text-capitalize" }, m.tipo.toLowerCase()), h("small", { class: "text-muted" }, (m.descripcion || "").slice(0, 70))),
          h("a", { class: "btn btn-sm btn-success", href: "#/completar/" + m.id }, "Completar")))) : vacio("Nada pendiente."))),
      h("div", { class: "col-12" }, panel("🔔 Alertas recientes sin leer", al.results.length ? h("ul", { class: "dash-list" }, al.results.map((a) =>
        h("li", {}, h("span", { class: "badge text-bg-warning" }, a.tipo), h("div", { class: "grow" }, a.mensaje)))) : vacio("Sin alertas nuevas.")))));
}

const hoy = () => new Date().toISOString().slice(0, 10);
const vActivos = () => vistaCrud({ titulo: "Activos", path: "/api/activos/",
  filtro: { param: "estado", etq: "Todos los estados", opts: [["DISPONIBLE", "Disponible"], ["EN_USO", "En uso"], ["MANTENIMIENTO", "Mantenimiento"], ["BAJA", "Dado de baja"]] },
  campos: [
    { n: "codigo", l: "Código interno", req: true, max: 30 }, { n: "nombre", l: "Nombre", req: true, max: 120 },
    { n: "categoria", l: "Categoría", t: "sel", req: true, cargar: () => todos("/api/categorias/").then((a) => a.map((x) => [x.id, x.nombre])) },
    { n: "estado", l: "Estado", t: "sel", txt: true, req: true, def: "DISPONIBLE", opts: [["DISPONIBLE", "Disponible"], ["EN_USO", "En uso"], ["MANTENIMIENTO", "Mantenimiento"], ["BAJA", "Dado de baja"]] },
    { n: "marca", l: "Marca", max: 60 }, { n: "modelo", l: "Modelo", max: 60 }, { n: "numero_serie", l: "N° de serie", max: 60 },
    { n: "obra_actual", l: "Bodega / obra actual", t: "sel", vacio: "— Sin obra —", cargar: () => todos("/api/obras/").then((a) => a.map((x) => [x.id, x.nombre])) },
    { n: "tarifa_diaria", l: "Tarifa diaria ($)", t: "num" }, { n: "valor_reposicion", l: "Valor de reposición ($)", t: "num" },
    { n: "horas_uso_total", l: "Horas de uso acumuladas", t: "num", step: "0.1" }, { n: "fecha_adquisicion", l: "Fecha de adquisición", t: "date", def: hoy },
    { n: "motivo_baja", l: "Motivo de baja (si está dado de baja)", max: 200 }, { n: "observaciones", l: "Observaciones", t: "area" }],
  cols: [["Código", (a) => h("b", {}, a.codigo)], ["Nombre", (a) => a.nombre], ["Categoría", (a) => a.categoria_nombre], ["Marca / modelo", (a) => [a.marca, a.modelo].filter(Boolean).join(" ") || "—"],
    ["Estado", (a) => badge(a.estado_display, a.estado)], ["Horas", (a) => a.horas_uso_total], ["Tarifa diaria", (a) => money(a.tarifa_diaria)]] });

const vPrestamos = () => vistaLista({ titulo: "Préstamos", path: "/api/prestamos/",
  boton: h("a", { href: "#/entregar", class: "btn btn-warning fw-bold" }, "+ Entregar herramienta"),
  filtro: { param: "estado", etq: "Todos los estados", opts: [["VIGENTE", "Vigente"], ["MOROSO", "Moroso"], ["DEVUELTO", "Devuelto"]] },
  cols: () => [["Activo", (p) => h("b", {}, p.activo_codigo)], ["Contratista", (p) => p.contratista_nombre], ["Entrega", (p) => fecha(p.fecha_entrega)],
    ["Comprometida", (p) => fecha(p.fecha_devolucion_estimada)], ["Estado", (p) => badge(p.estado, p.estado)], ["Atraso", (p) => (p.dias_atraso ? p.dias_atraso + " día(s)" : "—")],
    ["", (p) => (p.estado !== "DEVUELTO" ? h("a", { class: "btn btn-sm btn-outline-primary", href: "#/devolver/" + p.id }, "Recibir") : "")]] }).nodo;

const vMantenimientos = () => vistaLista({ titulo: "Mantenimientos", path: "/api/mantenimientos/",
  filtro: { param: "estado", etq: "Todos los estados", opts: [["PROGRAMADO", "Programado"], ["COMPLETADO", "Completado"], ["CANCELADO", "Cancelado"]] },
  contexto: () => todos("/api/activos/").then((a) => Object.fromEntries(a.map((x) => [x.id, x.codigo]))),
  cols: (c) => [["Activo", (m) => h("b", {}, c[m.activo] || "#" + m.activo)], ["Tipo", (m) => m.tipo], ["Estado", (m) => badge(m.estado, m.estado)],
    ["Programada", (m) => fecha(m.fecha_programada)], ["Realizada", (m) => fecha(m.fecha_realizada)], ["Costo", (m) => money(m.costo)],
    ["", (m) => (m.estado === "PROGRAMADO" ? h("a", { class: "btn btn-sm btn-outline-success", href: "#/completar/" + m.id }, "Completar") : "")]] }).nodo;

const vContratistas = () => vistaCrud({ titulo: "Contratistas", path: "/api/contratistas/",
  campos: [{ n: "rut", l: "RUT", req: true, max: 12 }, { n: "razon_social", l: "Razón social", req: true, max: 150 },
    { n: "nombre_contacto", l: "Persona de contacto", max: 120 }, { n: "email", l: "Correo", max: 100 }, { n: "telefono", l: "Teléfono", max: 20 }],
  cols: [["RUT", (c) => c.rut], ["Razón social", (c) => h("b", {}, c.razon_social)], ["Contacto", (c) => c.nombre_contacto || "—"], ["Correo", (c) => c.email || "—"],
    ["Estado", (c) => (c.bloqueado ? h("span", { class: "badge text-bg-danger", title: c.motivo_bloqueo || "" }, "Bloqueado") : h("span", { class: "badge text-bg-success" }, "Activo"))]],
  extra: (c, recargar) => (c.bloqueado ? h("button", { class: "btn btn-outline-warning", onclick: async () => {
    try { await api("/api/contratistas/" + c.id + "/desbloquear/", { method: "POST" }); aviso("Contratista desbloqueado."); recargar(); } catch (e) { aviso(textoError(e), "danger"); } } }, "Desbloquear") : null) });
const vObras = () => vistaCrud({ titulo: "Obras", path: "/api/obras/", campos: [{ n: "nombre", l: "Nombre de la obra", req: true, max: 120 }, { n: "direccion", l: "Dirección", max: 200 }, { n: "activa", l: "Obra activa", t: "check" }],
  cols: [["Nombre", (o) => h("b", {}, o.nombre)], ["Dirección", (o) => o.direccion || "—"], ["Estado", (o) => (o.activa ? badge("Activa", "DISPONIBLE") : badge("Inactiva", "BAJA"))]] });
const vCategorias = () => vistaCrud({ titulo: "Categorías", path: "/api/categorias/", campos: [{ n: "nombre", l: "Nombre", req: true, max: 80 }, { n: "descripcion", l: "Descripción", max: 200 }],
  cols: [["Nombre", (c) => h("b", {}, c.nombre)], ["Descripción", (c) => c.descripcion || "—"]] });
const vPlanes = () => vistaLista({ titulo: "Planes de mantenimiento", path: "/api/planes-mantenimiento/", buscar: false,
  contexto: () => todos("/api/activos/").then((a) => Object.fromEntries(a.map((x) => [x.id, x.codigo]))),
  cols: (c) => [["Activo", (p) => h("b", {}, c[p.activo] || "#" + p.activo)], ["Plan", (p) => p.nombre], ["Cada (horas)", (p) => p.cada_horas || "—"], ["Cada (días)", (p) => p.cada_dias || "—"],
    ["Última mantención", (p) => fecha(p.fecha_ultimo_mant)], ["Vigente", (p) => (p.activo_plan ? "Sí" : "No")]] }).nodo;

function vAlertas() {
  const L = vistaLista({ titulo: "Alertas", path: "/api/alertas/", buscar: false,
    filtro: { param: "leida", etq: "Todas", opts: [["false", "Sin leer"], ["true", "Leídas"]] },
    cols: () => [["Fecha", (a) => fecha(a.creada)], ["Tipo", (a) => h("span", { class: "badge text-bg-warning" }, a.tipo)], ["Mensaje", (a) => a.mensaje],
      ["", (a) => (a.leida ? "✔" : h("button", { class: "btn btn-sm btn-outline-secondary", onclick: async () => {
        try { await api("/api/alertas/" + a.id + "/marcar_leida/", { method: "POST" }); actualizarAlertas(); L.recargar(); } catch (e) { aviso(textoError(e), "danger"); } } }, "Marcar leída"))]] });
  return L.nodo;
}

async function vEntregar() {
  const [act, con, obr] = await Promise.all([todos("/api/activos/?estado=DISPONIBLE"), todos("/api/contratistas/?bloqueado=false"), todos("/api/obras/")]);
  const sel = (arr, txt) => h("select", { class: "form-select", required: true }, h("option", { value: "" }, "— Selecciona —"), arr.map((x) => h("option", { value: x.id }, txt(x))));
  const a = sel(act, (x) => x.codigo + " · " + x.nombre), c = sel(con, (x) => x.razon_social), o = sel(obr.filter((x) => x.activa), (x) => x.nombre);
  const d = h("input", { type: "date", class: "form-control", required: true }), n = h("input", { class: "form-control", required: true, maxlength: "120", value: S.me.username });
  const ob = h("textarea", { class: "form-control", rows: "2", maxlength: "300" }), fb = firmaBox();
  const f = h("form", { class: "card card-body shadow-sm" }, h("div", { class: "row" }, h("div", { class: "col-md-6" }, campo("Herramienta disponible", a), campo("Contratista", c)),
    h("div", { class: "col-md-6" }, campo("Obra de destino", o), campo("Devolución comprometida", d))), campo("Responsable que firma", n), fb.nodo, campo("Observaciones", ob),
    h("div", { class: "d-flex gap-2" }, h("button", { class: "btn btn-warning fw-bold", type: "submit" }, "Registrar entrega"), h("a", { class: "btn btn-outline-secondary", href: "#/prestamos" }, "Cancelar")));
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault(); if (fb.vacia()) return aviso("Falta la firma del responsable.", "warning");
    try { await api("/api/prestamos/entregar/", { method: "POST", body: { activo: +a.value, contratista: +c.value, obra: +o.value, fecha_devolucion_estimada: d.value, nombre_firmante: n.value.trim(), firma: fb.png(), observaciones: ob.value.trim() } });
      aviso("Entrega registrada."); flash = true; location.hash = "#/prestamos"; } catch (e) { aviso(textoError(e), "danger"); }
  });
  return h("div", {}, h("h3", { class: "mb-3" }, "Entregar herramienta"), f);
}
async function vDevolver(id) {
  const p = await api("/api/prestamos/" + id + "/");
  const hrs = h("input", { type: "number", min: "0", step: "0.1", class: "form-control", required: true, value: "0" }), n = h("input", { class: "form-control", required: true, maxlength: "120", value: S.me.username });
  const ob = h("textarea", { class: "form-control", rows: "2", maxlength: "300" }), fb = firmaBox();
  const f = h("form", { class: "card card-body shadow-sm" }, h("p", {}, "Activo ", h("b", {}, p.activo_codigo), " · ", p.contratista_nombre), campo("Horas de uso del préstamo", hrs),
    campo("Responsable que firma", n), fb.nodo, campo("Observaciones", ob),
    h("div", { class: "d-flex gap-2" }, h("button", { class: "btn btn-warning fw-bold", type: "submit" }, "Registrar devolución"), h("a", { class: "btn btn-outline-secondary", href: "#/prestamos" }, "Cancelar")));
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault(); if (fb.vacia()) return aviso("Falta la firma del responsable.", "warning");
    try { await api("/api/prestamos/" + id + "/devolver/", { method: "POST", body: { horas_uso: hrs.value, nombre_firmante: n.value.trim(), firma: fb.png(), observaciones: ob.value.trim() } });
      aviso("Devolución registrada."); flash = true; location.hash = "#/prestamos"; } catch (e) { aviso(textoError(e), "danger"); }
  });
  return h("div", {}, h("h3", { class: "mb-3" }, "Recibir herramienta"), f);
}
async function vCompletar(id) {
  const m = await api("/api/mantenimientos/" + id + "/");
  const d = h("textarea", { class: "form-control", rows: "3", maxlength: "500", value: m.descripcion || "" }), c = h("input", { type: "number", min: "0", class: "form-control", value: "0" }), t = h("input", { class: "form-control", maxlength: "100" });
  const f = h("form", { class: "card card-body shadow-sm" }, campo("Trabajo realizado", d), campo("Costo ($)", c), campo("Técnico / taller", t),
    h("div", { class: "d-flex gap-2" }, h("button", { class: "btn btn-warning fw-bold", type: "submit" }, "Completar mantención"), h("a", { class: "btn btn-outline-secondary", href: "#/mantenimientos" }, "Cancelar")));
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try { await api("/api/mantenimientos/" + id + "/completar/", { method: "POST", body: { descripcion: d.value.trim(), costo: c.value || 0, tecnico: t.value.trim() } });
      aviso("Mantención completada."); flash = true; location.hash = "#/mantenimientos"; } catch (e) { aviso(textoError(e), "danger"); }
  });
  return h("div", {}, h("h3", { class: "mb-3" }, "Completar mantención"), f);
}

/* ---------- enrutador ---------- */
let turno = 0;
async function render() {
  const mi = ++turno, app = $("app"); limpiarAviso();
  const ruta = (location.hash || "#/dashboard").slice(2).split("/");
  if (!S.access) { app.replaceChildren(vLogin()); return; }
  if (!S.me) { try { S.me = await api("/api/auth/me/"); barra(); } catch (_) { salir(); return; } }
  if (!(S.me.es_admin || S.me.es_responsable)) { app.replaceChildren(h("div", { class: "alert alert-warning" }, "Tu usuario no tiene un rol asignado (Administrador o Responsable de Obra).")); return; }
  const admin = S.me.es_admin;
  const V = { dashboard: vDashboard, activos: vActivos, prestamos: vPrestamos, mantenimientos: vMantenimientos, contratistas: vContratistas, obras: vObras, alertas: vAlertas,
    entregar: vEntregar, devolver: () => vDevolver(ruta[1]), completar: () => vCompletar(ruta[1]), categorias: admin ? vCategorias : null, planes: admin ? vPlanes : null };
  const fn = V[ruta[0] || "dashboard"] || vDashboard;
  app.replaceChildren(h("div", { class: "text-center text-muted py-5" }, "Cargando…"));
  try { const nodo = await fn(); if (mi === turno) app.replaceChildren(nodo); }
  catch (e) { if (mi === turno) app.replaceChildren(h("div", { class: "alert alert-danger" }, textoError(e))); }
  if (mi === turno) actualizarAlertas();
}
window.addEventListener("hashchange", render);
barra(); render();
