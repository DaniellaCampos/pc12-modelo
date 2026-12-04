(() => {
  "use strict";
  const cfg = Object.assign({ mode: "mock", apiUrl: "", samplesBase: "../samples/", samples: [] }, window.PC12_CONFIG || {});
  const $ = (id) => document.getElementById(id);
  const pad = (n) => String(n).padStart(4, "0");

  // ---------- Conexión (se guarda solo en la pestaña, nunca en el repositorio) ----------
  const KEY = "pc12_conn";
  const loadConn = () => { try { return JSON.parse(sessionStorage.getItem(KEY) || "{}"); } catch (e) { return {}; } };
  let conn = Object.assign({ mode: cfg.mode, apiUrl: cfg.apiUrl, authType: "none", user: "", secret: "" }, loadConn());
  const base = () => conn.apiUrl.replace(/\/+$/, "");

  // ngrok (plan gratis) muestra una pantalla de aviso a los navegadores; esta cabecera la omite.
  function extraHeaders() {
    return /ngrok/i.test(conn.apiUrl) ? { "ngrok-skip-browser-warning": "true" } : {};
  }
  function authHeaders() {
    if (conn.authType === "basic") return { Authorization: "Basic " + btoa(conn.user + ":" + conn.secret) };
    if (conn.authType === "bearer") return { Authorization: "Bearer " + conn.secret };
    if (conn.authType === "apikey") return { "X-API-Key": conn.secret };
    return {};
  }

  // ---------- Base de datos local (IndexedDB) ----------
  // Guarda cada inspección: resultado + foto reducida. Sobrevive a recargar la página.
  // Si el navegador no permite IndexedDB (p. ej. modo privado) cae a memoria y lo avisa.
  const DB = (() => {
    let dbp = null, mem = [], memId = 1, useMem = false;
    function open() {
      if (dbp) return dbp;
      dbp = new Promise((res, rej) => {
        if (!window.indexedDB) { rej(new Error("sin IndexedDB")); return; }
        const rq = indexedDB.open("pc12-inspecciones", 1);
        rq.onupgradeneeded = () => rq.result.createObjectStore("insp", { keyPath: "id", autoIncrement: true });
        rq.onsuccess = () => res(rq.result);
        rq.onerror = () => rej(rq.error);
      });
      return dbp;
    }
    async function run(mode, fn) {
      const db = await open();
      return new Promise((res, rej) => {
        const t = db.transaction("insp", mode);
        const rq = fn(t.objectStore("insp"));
        t.oncomplete = () => res(rq ? rq.result : undefined);
        t.onerror = () => rej(t.error);
        t.onabort = () => rej(t.error);
      });
    }
    return {
      get memory() { return useMem; },
      async all() {
        try { return (await run("readonly", (s) => s.getAll())) || []; }
        catch (e) { useMem = true; return mem.slice(); }
      },
      async add(entry) {
        if (!useMem) {
          try { return await run("readwrite", (s) => s.add(entry)); } catch (e) { useMem = true; }
        }
        entry.id = memId++; mem.push(entry); return entry.id;
      },
      async del(id) {
        if (!useMem) { try { await run("readwrite", (s) => s.delete(id)); return; } catch (e) { useMem = true; } }
        mem = mem.filter((x) => x.id !== id);
      },
      async clear() {
        if (!useMem) { try { await run("readwrite", (s) => s.clear()); return; } catch (e) { useMem = true; } }
        mem = [];
      }
    };
  })();

  // ---------- Estado ----------
  const state = { items: [], sel: null, range: "hoy", q: "", busy: false };
  let curUrl = null;

  // ---------- Fechas ----------
  const startOfDay = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); return x.getTime(); };
  function whenLabel(ts) {
    const t = new Date(ts), now = Date.now();
    const hora = t.toLocaleTimeString("es", { hour: "2-digit", minute: "2-digit" });
    const dias = Math.round((startOfDay(now) - startOfDay(ts)) / 86400000);
    if (dias === 0) return "Hoy " + hora;
    if (dias === 1) return "Ayer " + hora;
    return t.toLocaleDateString("es", { day: "numeric", month: "short" }) + " " + hora;
  }

  // ---------- Banner y estado de conexión ----------
  function banner(text, error) {
    const b = $("banner");
    b.hidden = !text;
    b.textContent = text || "";
    b.className = "banner" + (error ? " err" : "");
  }
  function setConn(kind, text) {
    $("dot").className = "dot" + (kind ? " " + kind : "");
    $("connText").textContent = text;
  }
  const asText = (v) => {
    if (typeof v === "string") return v;
    if (v && typeof v === "object") return asText(v.name || v.nombre || v.id || v.version || "");
    return v == null ? "" : String(v);
  };
  async function refreshService() {
    $("connInfo").textContent = "";
    if (conn.mode === "mock") {
      setConn("", "Modo de prueba");
      banner("Modo de prueba: las respuestas son simuladas, no vienen del modelo. Usa “Conexión” para pasar al servicio real.", false);
      return;
    }
    banner("");
    let h;
    try {
      h = await fetch(base() + "/health", { headers: extraHeaders() });
    } catch (e) {
      setConn("down", "Sin conexión");
      const otroOrigen = base() && new URL(base(), location.href).origin !== location.origin;
      banner("El navegador no pudo leer la respuesta de " + (base() || "el servicio") + "." +
        (otroOrigen ? " La causa más probable es CORS: la API no permite llamadas desde esta página. Pide a Persona 4 que habilite CORS para " + location.origin + " o que sirva la carpeta ui/ desde su API. " : " ") +
        "Si no, revisa la URL (solo la dirección, sin /docs ni rutas) y que el túnel siga activo. Detalle: F12, pestaña Consola.", true);
      return;
    }
    if (h.status === 401 || h.status === 403) {
      setConn("up", "Servicio conectado");
    } else if (!h.ok) {
      setConn("down", "Servicio con error");
      banner("El servicio respondió /health con error " + h.status + ". Revisa que la URL sea la base del servicio y que la API esté corriendo.", true);
      return;
    } else {
      setConn("up", "Servicio conectado · PC12");
    }
    try {
      const i = await fetch(base() + "/info", { headers: Object.assign({}, extraHeaders(), authHeaders()) });
      if (i.status === 401 || i.status === 403) {
        let det = "";
        try { const j = await i.json(); det = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail || j); } catch (e) { /* sin cuerpo */ }
        banner(conn.authType === "none"
          ? "El servicio pide credenciales. Ábrelas en “Conexión”."
          : "El servicio rechazó las credenciales (tipo " + conn.authType + (det ? ", dice: " + det : "") + "). Prueba otro tipo de autenticación o revisa usuario y contraseña.", true);
        return;
      }
      if (i.ok) {
        setConn("up", "Servicio conectado · PC12");
        const info = await i.json();
        const nombre = asText(info.model || info.modelo || info.model_name);
        const version = asText(info.model_version || info.version);
        const modo = asText(info.mode || info.modo);
        $("connInfo").textContent = "Servicio: " + (nombre || "en línea") + (version ? " " + version : "") + (modo ? " · modo " + modo : "");
      }
    } catch (e) { /* /info es opcional para la interfaz */ }
  }

  // ---------- Llamada al servicio ----------
  function imageSize(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const im = new Image();
      im.onload = () => { resolve([im.naturalWidth, im.naturalHeight]); URL.revokeObjectURL(url); };
      im.onerror = () => { reject(new Error("No se pudo leer la imagen.")); URL.revokeObjectURL(url); };
      im.src = url;
    });
  }
  // Foto reducida (máx. 1280 px) para guardarla sin llenar el almacenamiento. Mantiene la proporción,
  // así las cajas (en coordenadas de la foto original) siguen cuadrando.
  function makeThumb(file) {
    return new Promise((resolve) => {
      const url = URL.createObjectURL(file);
      const im = new Image();
      im.onload = () => {
        try {
          const k = Math.min(1, 1280 / Math.max(im.naturalWidth, im.naturalHeight));
          const c = document.createElement("canvas");
          c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k);
          c.getContext("2d").drawImage(im, 0, 0, c.width, c.height);
          c.toBlob((b) => { URL.revokeObjectURL(url); resolve(b || file); }, "image/jpeg", 0.82);
        } catch (e) { URL.revokeObjectURL(url); resolve(file); }
      };
      im.onerror = () => { URL.revokeObjectURL(url); resolve(file); };
      im.src = url;
    });
  }
  async function predecir(file) {
    const size = await imageSize(file);
    const t0 = performance.now();
    if (conn.mode === "mock") return window.PC12_MOCK.predict(file, size);
    const fd = new FormData();
    fd.append("file", file);
    let r;
    try {
      r = await fetch(base() + "/predict", { method: "POST", headers: Object.assign({}, extraHeaders(), authHeaders()), body: fd });
    } catch (e) { throw new Error("No se pudo conectar con el servicio."); }
    if (r.status === 401 || r.status === 403) throw new Error("Credenciales rechazadas. Revísalas en “Conexión”.");
    if (!r.ok) throw new Error("El servicio respondió con error " + r.status + ".");
    const data = await r.json();
    if (data.inference_ms == null) data.inference_ms = +(performance.now() - t0).toFixed(1);
    return data;
  }

  // ---------- Dibujo de cajas ----------
  function drawBoxes(result) {
    const svg = $("overlay");
    const [w, h] = result.image_size;
    svg.setAttribute("viewBox", "0 0 " + w + " " + h);
    svg.setAttribute("preserveAspectRatio", "none");
    svg.textContent = "";
    const ns = "http://www.w3.org/2000/svg";
    const sw = Math.max(3, w / 250), fs = Math.max(14, w / 38);
    (result.detections || []).forEach((d, k) => {
      const [x, y, bw, bh] = d.bbox;
      const g = document.createElementNS(ns, "g");
      g.setAttribute("data-k", k);
      const rect = document.createElementNS(ns, "rect");
      rect.setAttribute("class", "box");
      rect.setAttribute("x", x); rect.setAttribute("y", y);
      rect.setAttribute("width", bw); rect.setAttribute("height", bh);
      rect.setAttribute("stroke-width", sw);
      g.appendChild(rect);
      const tw = fs * 11, th = fs * 1.6, ty = Math.max(0, y - th);
      const tag = document.createElementNS(ns, "rect");
      tag.setAttribute("class", "tag");
      tag.setAttribute("x", x); tag.setAttribute("y", ty);
      tag.setAttribute("width", tw); tag.setAttribute("height", th); tag.setAttribute("rx", fs / 4);
      g.appendChild(tag);
      const txt = document.createElementNS(ns, "text");
      txt.setAttribute("class", "tagtxt");
      txt.setAttribute("x", x + fs * 0.5); txt.setAttribute("y", ty + th * 0.7);
      txt.setAttribute("font-size", fs);
      txt.textContent = "Zona sospechosa · " + Number(d.score).toFixed(2);
      g.appendChild(txt);
      svg.appendChild(g);
    });
  }
  function highlightZone(k) {
    document.querySelectorAll("#overlay g").forEach((g) => {
      const mine = k != null && +g.getAttribute("data-k") === k;
      const box = g.querySelector(".box");
      box.classList.toggle("hl", mine);
      g.style.opacity = k != null && !mine ? ".3" : "";
    });
    document.querySelectorAll("#zones .zone").forEach((z) => z.classList.toggle("on", +z.dataset.k === k));
  }
  let zoneSel = null;
  function renderZones(r) {
    const box = $("zones");
    box.textContent = "";
    const det = r.detections || [];
    zoneSel = null;
    if (!det.length) {
      const d = document.createElement("div");
      d.className = "zone-empty"; d.textContent = "Sin zonas sospechosas";
      box.appendChild(d); return;
    }
    det.forEach((x, k) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "zone"; b.dataset.k = k;
      const a = document.createElement("span"); a.textContent = "Zona " + (k + 1);
      const c = document.createElement("span"); c.textContent = Math.round(Number(x.score) * 100) + " %";
      b.append(a, c);
      b.addEventListener("click", () => { zoneSel = zoneSel === k ? null : k; highlightZone(zoneSel); });
      box.appendChild(b);
    });
  }

  // ---------- Vista de una inspección ----------
  function resetView() {
    if (curUrl) { URL.revokeObjectURL(curUrl); curUrl = null; }
    $("canvas").hidden = true; $("empty").hidden = false;
    $("pieceTitle").textContent = "Sin inspecciones todavía";
    $("whenBadge").hidden = true;
    const v = $("verdict"); v.textContent = "—"; v.className = "verdict";
    const p = $("pill"); p.textContent = "Sin datos"; p.className = "pill";
    $("confText").textContent = "—"; $("confBar").style.width = "0";
    $("kMs").textContent = "—";
    $("zones").innerHTML = '<div class="zone-empty">Aún no hay resultado.</div>';
    $("json").textContent = "";
  }
  function showEntry(id) {
    const e = state.items.find((x) => x.id === id);
    if (!e) { resetView(); return; }
    state.sel = id;
    const r = e.result, bad = r.verdict === "DEFECTO";
    $("empty").hidden = true; $("canvas").hidden = false;
    if (curUrl) URL.revokeObjectURL(curUrl);
    curUrl = URL.createObjectURL(e.photo);
    $("photo").src = curUrl;
    drawBoxes(r); renderZones(r);
    $("pieceTitle").textContent = "Inspección · pieza #" + pad(e.id) + (e.mock ? " (simulada)" : "");
    $("whenBadge").hidden = false; $("whenBadge").textContent = whenLabel(e.ts);
    const v = $("verdict");
    v.textContent = r.verdict; v.className = "verdict " + (bad ? "bad" : "ok");
    const n = (r.detections || []).length;
    const p = $("pill");
    p.textContent = bad ? (n === 1 ? "1 caja" : n + " cajas") : "Sin cajas";
    p.className = "pill " + (bad ? "bad" : "ok");
    $("confText").textContent = Number(r.confidence).toFixed(2);
    const bar = $("confBar");
    bar.style.width = Math.round(r.confidence * 100) + "%";
    bar.className = bad ? "bad" : "";
    $("json").textContent = JSON.stringify(r, null, 2);
    $("kMs").textContent = Number(r.inference_ms).toFixed(1);
    renderHistory();
  }

  // ---------- Filtros, estadísticas y gráficas ----------
  function inRange(e) {
    if (state.range === "hoy") return e.ts >= startOfDay(Date.now());
    if (state.range === "7d") return e.ts >= startOfDay(Date.now()) - 6 * 86400000;
    return true;
  }
  function filtered() {
    const q = state.q.trim().toLowerCase().replace(/^#/, "");
    return state.items.filter((e) => {
      if (!inRange(e)) return false;
      if (!q) return true;
      return [pad(e.id), String(e.id), e.name || "", whenLabel(e.ts), e.result.verdict].join(" ").toLowerCase().includes(q);
    });
  }
  const RANGE_TXT = { hoy: "Hoy", "7d": "Últimos 7 días", todo: "Todo el historial" };
  function renderStats() {
    const list = state.items.filter(inRange);
    const total = list.length, def = list.filter((e) => e.result.verdict === "DEFECTO").length, ok = total - def;
    $("kTotal").textContent = total; $("kOk").textContent = ok; $("kDef").textContent = def;
    $("lOk").textContent = ok; $("lDef").textContent = def;
    $("kRange").textContent = RANGE_TXT[state.range];
    const pct = total ? Math.round((ok / total) * 100) : null;
    $("kOkPct").textContent = pct == null ? "—" : pct + "% del total";
    $("gPct").textContent = pct == null ? "—" : pct + "%";
    const okLen = total ? (ok / total) * 251.3 : 0, defLen = total ? (def / total) * 251.3 : 0;
    $("gOk").style.strokeDasharray = okLen.toFixed(1) + " 251.3";
    $("gDef").style.strokeDasharray = defLen.toFixed(1) + " 251.3";
    $("gDef").style.strokeDashoffset = (-okLen).toFixed(1);
  }
  function renderBars() {
    const box = $("bars");
    box.textContent = "";
    const hoy = startOfDay(Date.now());
    const days = [];
    for (let i = 6; i >= 0; i--) {
      const t0 = hoy - i * 86400000;
      const d = state.items.filter((e) => e.ts >= t0 && e.ts < t0 + 86400000);
      days.push({ t0, n: d.length, def: d.filter((e) => e.result.verdict === "DEFECTO").length });
    }
    const maxN = Math.max(1, ...days.map((d) => d.n));
    const maxDef = Math.max(...days.map((d) => d.def));
    days.forEach((d) => {
      const hot = maxDef > 0 && d.def === maxDef;
      const lab = new Date(d.t0).toLocaleDateString("es", { weekday: "short" }).replace(".", "");
      const col = document.createElement("div");
      col.className = "bcol"; col.tabIndex = 0;
      const txt = d.n + (d.n === 1 ? " pieza" : " piezas") + " · " + d.def + (d.def === 1 ? " defecto" : " defectos");
      col.setAttribute("aria-label", new Date(d.t0).toLocaleDateString("es", { weekday: "long", day: "numeric", month: "short" }) + ": " + txt);
      const tip = document.createElement("span"); tip.className = "tip"; tip.textContent = txt;
      const tr = document.createElement("div"); tr.className = "btrack";
      const f = document.createElement("div"); f.className = "bfill" + (hot ? " hot" : "");
      f.style.height = d.n ? Math.max(14, Math.round((d.n / maxN) * 100)) + "%" : "0";
      if (d.n) f.appendChild(document.createElement("i"));
      tr.appendChild(f);
      const l = document.createElement("span"); l.className = "bday" + (hot ? " hot" : ""); l.textContent = lab.charAt(0).toUpperCase() + lab.slice(1);
      col.append(tip, tr, l); box.appendChild(col);
    });
  }
  function renderHistory() {
    const ul = $("history");
    ul.textContent = "";
    const list = filtered();
    if (!list.length) {
      const li = document.createElement("li"); li.className = "muted";
      li.textContent = state.items.length ? "No hay inspecciones con ese filtro." : "Todavía no hay inspecciones.";
      ul.appendChild(li); return;
    }
    list.forEach((e) => {
      const bad = e.result.verdict === "DEFECTO";
      const li = document.createElement("li"); li.className = "hrow";
      const b = document.createElement("button");
      b.type = "button"; b.className = "pick" + (e.id === state.sel ? " sel" : "");
      b.setAttribute("aria-pressed", e.id === state.sel);
      const left = document.createElement("span");
      const a = document.createElement("span"); a.className = "h-name"; a.textContent = "Pieza #" + pad(e.id);
      if (e.mock) { const s = document.createElement("span"); s.className = "h-sim"; s.textContent = "Simulada"; a.appendChild(s); }
      const c = document.createElement("span"); c.className = "h-when"; c.textContent = whenLabel(e.ts);
      left.append(a, c);
      const t = document.createElement("span"); t.className = "tagv " + (bad ? "bad" : "ok"); t.textContent = bad ? "DEFECTO" : "OK";
      b.append(left, t);
      b.addEventListener("click", () => showEntry(e.id));
      const d = document.createElement("button");
      d.type = "button"; d.className = "del"; d.setAttribute("aria-label", "Borrar pieza #" + pad(e.id)); d.title = "Borrar";
      d.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>';
      d.addEventListener("click", () => borrar(e.id));
      li.append(b, d); ul.appendChild(li);
    });
  }
  function renderAll() {
    document.querySelectorAll(".chip").forEach((c) => { const on = c.dataset.r === state.range; c.classList.toggle("on", on); c.setAttribute("aria-pressed", on); });
    renderStats(); renderBars(); renderHistory();
    $("dbNote").textContent = DB.memory
      ? "Este navegador no permite guardar: el historial se perderá al recargar."
      : "Se guarda en este navegador (no se pierde al recargar).";
  }

  // ---------- Borrar ----------
  async function borrar(id) {
    if (!confirm("¿Borrar la pieza #" + pad(id) + " del historial? No se puede deshacer.")) return;
    await DB.del(id);
    state.items = state.items.filter((x) => x.id !== id);
    if (state.sel === id) {
      state.sel = null;
      const next = filtered()[0] || state.items[0];
      if (next) showEntry(next.id); else resetView();
    }
    renderAll();
  }
  async function borrarTodo() {
    if (!state.items.length) return;
    if (!confirm("¿Borrar TODO el historial (" + state.items.length + " inspecciones)? No se puede deshacer.")) return;
    await DB.clear();
    state.items = []; state.sel = null;
    resetView(); renderAll();
  }

  // ---------- Flujo principal ----------
  async function inspeccionar(file) {
    if (state.busy || !file) return;
    state.busy = true;
    $("btnUpload").classList.add("busy"); $("uploadText").textContent = "Analizando…";
    $("empty").hidden = true; $("canvas").hidden = false;
    if (curUrl) URL.revokeObjectURL(curUrl);
    curUrl = URL.createObjectURL(file);
    $("photo").src = curUrl; $("overlay").textContent = ""; $("scan").hidden = false;
    $("verdict").textContent = "Analizando…"; $("verdict").className = "verdict";
    try {
      const result = await predecir(file);
      const photo = await makeThumb(file);
      const entry = { ts: Date.now(), name: file.name, result, photo, mock: conn.mode === "mock" };
      entry.id = await DB.add(entry);
      state.items.unshift(entry);
      if (!inRange(entry)) state.range = "hoy";
      renderAll(); showEntry(entry.id);
      if (conn.mode === "real") banner("");
    } catch (err) {
      banner(err.message, true);
      if (state.sel != null) showEntry(state.sel); else resetView();
    } finally {
      $("scan").hidden = true; state.busy = false;
      $("btnUpload").classList.remove("busy"); $("uploadText").textContent = "Subir foto";
    }
  }

  // ---------- Eventos ----------
  $("file").addEventListener("change", (e) => { inspeccionar(e.target.files[0]); e.target.value = ""; });
  $("btnUpload").addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("file").click(); } });
  const stage = $("stage");
  ["dragenter", "dragover"].forEach((ev) => stage.addEventListener(ev, (e) => { e.preventDefault(); stage.classList.add("drag"); }));
  ["dragleave", "drop"].forEach((ev) => stage.addEventListener(ev, (e) => { e.preventDefault(); stage.classList.remove("drag"); }));
  stage.addEventListener("drop", (e) => { const f = e.dataTransfer.files[0]; if (f && f.type.startsWith("image/")) inspeccionar(f); });

  document.querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => { state.range = c.dataset.r; renderAll(); }));
  $("q").addEventListener("input", (e) => { state.q = e.target.value; renderHistory(); });
  $("btnClear").addEventListener("click", borrarTodo);
  $("tgJson").addEventListener("click", () => {
    const open = $("json").hidden;
    $("json").hidden = !open;
    $("tgJson").setAttribute("aria-expanded", open);
    $("tgJson").textContent = open ? "Ocultar respuesta técnica" : "Ver respuesta técnica";
  });
  document.querySelectorAll("[data-nav]").forEach((a) => a.addEventListener("click", () => {
    document.querySelectorAll("[data-nav]").forEach((x) => x.classList.remove("on")); a.classList.add("on");
  }));

  // Fotos de prueba del repositorio (samples/)
  const box = $("samples");
  cfg.samples.forEach((s) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = s.label;
    b.addEventListener("click", async () => {
      try {
        const r = await fetch(cfg.samplesBase + s.file);
        if (!r.ok) throw new Error();
        const blob = await r.blob();
        inspeccionar(new File([blob], s.file, { type: blob.type || "image/jpeg" }));
      } catch (e) {
        banner("No se pudo cargar la muestra. Abre la página desde un servidor en la raíz del repositorio (ver ui/README.md).", true);
      }
    });
    box.appendChild(b);
  });

  // Diálogo de conexión
  const dlg = $("dlg");
  function syncAuthFields() {
    const t = $("fAuth").value;
    $("lUser").style.display = t === "basic" ? "" : "none";
    $("lSecret").style.display = t === "none" ? "none" : "";
  }
  function openConn() {
    $("fMode").value = conn.mode; $("fUrl").value = conn.apiUrl; $("fAuth").value = conn.authType;
    $("fUser").value = conn.user; $("fSecret").value = conn.secret; $("fSecret").type = "password"; $("fShow").textContent = "Mostrar";
    syncAuthFields(); dlg.showModal();
  }
  $("fAuth").addEventListener("change", syncAuthFields);
  $("btnConn").addEventListener("click", openConn);
  $("railConn").addEventListener("click", openConn);
  $("fShow").addEventListener("click", () => {
    const hide = $("fSecret").type === "password";
    $("fSecret").type = hide ? "text" : "password"; $("fShow").textContent = hide ? "Ocultar" : "Mostrar";
  });
  $("fCancel").addEventListener("click", () => dlg.close());
  $("connForm").addEventListener("submit", () => {
    conn = { mode: $("fMode").value, apiUrl: $("fUrl").value.trim(), authType: $("fAuth").value, user: $("fUser").value, secret: $("fSecret").value };
    try { sessionStorage.setItem(KEY, JSON.stringify(conn)); } catch (e) { /* sin almacenamiento */ }
    refreshService();
  });

  // ---------- Arranque: carga lo guardado ----------
  (async () => {
    state.items = (await DB.all()).sort((a, b) => b.ts - a.ts);
    renderAll();
    if (state.items.length) showEntry(state.items.find(inRange) ? state.items.find(inRange).id : state.items[0].id);
    refreshService();
  })();
})();
