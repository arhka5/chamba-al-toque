/* Interacciones de la interfaz: desplegable, menú lateral, cabecera, cargador. Ver _interfaz.html */
(function () {
  /* ---------- Desplegable accesible (patrón combobox + listbox) ---------- */
  var n = 0, movil = matchMedia("(max-width:599px)");
  document.querySelectorAll("select[data-desplegable]").forEach(function (sel) {
    var id = "dsp" + (++n), activo = -1, visibles = [];
    var caja = document.createElement("div"); caja.className = "dsp";
    var btn = document.createElement("button"); btn.type = "button"; btn.className = "dsp-btn"; btn.id = id + "b";
    btn.setAttribute("aria-haspopup", "listbox"); btn.setAttribute("aria-expanded", "false");
    btn.innerHTML = '<svg class="dsp-pin" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21Z" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="9.5" r="2.5" fill="currentColor"/></svg><span class="dsp-txt"></span><svg class="dsp-flecha" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="m6 9 6 6 6-6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    var panel = document.createElement("div"); panel.className = "dsp-panel"; panel.hidden = true;
    var filtro = document.createElement("input"); filtro.type = "text"; filtro.className = "dsp-filtro";
    filtro.placeholder = "Escribe un departamento…"; filtro.setAttribute("role", "combobox");
    filtro.setAttribute("aria-controls", id + "l"); filtro.setAttribute("aria-expanded", "true");
    filtro.setAttribute("aria-autocomplete", "list"); filtro.setAttribute("aria-label", "Filtrar departamentos"); filtro.autocomplete = "off";
    var lista = document.createElement("ul"); lista.className = "dsp-lista"; lista.id = id + "l"; lista.setAttribute("role", "listbox");
    lista.setAttribute("aria-label", "Departamento");
    var vacio = document.createElement("p"); vacio.className = "dsp-vacio"; vacio.textContent = "No hay un departamento con ese nombre."; vacio.hidden = true;
    var items = Array.prototype.map.call(sel.options, function (o, i) {
      var li = document.createElement("li"); li.id = id + "o" + i; li.setAttribute("role", "option"); li.dataset.i = i;
      li.innerHTML = '<span></span>' + (o.dataset.n ? '<small>' + Number(o.dataset.n).toLocaleString("en-US") + '</small>' : '');
      li.firstChild.textContent = o.text;
      lista.appendChild(li); return li;
    });
    panel.append(filtro, lista, vacio); caja.append(btn, panel);
    sel.classList.add("dsp-nativo"); sel.tabIndex = -1; sel.setAttribute("aria-hidden", "true");
    sel.after(caja);
    var lbl = document.querySelector('label[for="' + sel.id + '"]'); if (lbl) lbl.htmlFor = btn.id;
    btn.setAttribute("aria-label", "Departamento: " + sel.options[sel.selectedIndex].text);

    function pintar() {
      var o = sel.options[sel.selectedIndex];
      btn.querySelector(".dsp-txt").textContent = o.text;
      btn.setAttribute("aria-label", "Departamento: " + o.text);
      caja.classList.toggle("dsp-elegido", !!sel.value);
      items.forEach(function (li, i) { li.setAttribute("aria-selected", i === sel.selectedIndex ? "true" : "false"); });
    }
    function marcar(k) {
      if (activo >= 0 && visibles[activo]) visibles[activo].classList.remove("dsp-activo");
      activo = Math.max(0, Math.min(k, visibles.length - 1));
      var li = visibles[activo]; if (!li) { filtro.removeAttribute("aria-activedescendant"); return; }
      li.classList.add("dsp-activo"); filtro.setAttribute("aria-activedescendant", li.id);
      li.scrollIntoView({ block: "nearest" });
    }
    function filtrar() {
      var t = filtro.value.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
      visibles = items.filter(function (li) {
        var ok = !t || li.textContent.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().indexOf(t) > -1;
        li.hidden = !ok; li.classList.remove("dsp-activo"); return ok;
      });
      vacio.hidden = visibles.length > 0; activo = -1;
      marcar(t ? 0 : Math.max(0, visibles.indexOf(items[sel.selectedIndex])));
    }
    function colocar() {
      if (movil.matches) { panel.style.cssText = ""; return; }
      var r = btn.getBoundingClientRect();
      panel.style.cssText = "position:absolute;top:" + (r.bottom + scrollY + 8) + "px;left:" + (r.left + scrollX) + "px;right:auto;width:" + Math.max(r.width, 280) + "px";
    }
    addEventListener("resize", function () { if (!panel.hidden) colocar(); });
    function abrir() {
      if (!panel.hidden) return;
      // el panel vive en <body> mientras está abierto: así no lo recorta el héroe ni lo tapan otras secciones
      document.body.appendChild(panel); colocar();
      if (movil.matches) document.documentElement.classList.add("dsp-modal");
      panel.hidden = false; caja.classList.add("dsp-abierto"); btn.setAttribute("aria-expanded", "true");
      filtro.value = ""; filtrar();
      // en táctil no se abre el teclado de golpe: el foco va a la lista, no al campo
      if (matchMedia("(hover:hover)").matches) filtro.focus(); else lista.tabIndex = -1, lista.focus({ preventScroll: true });
    }
    function cerrar(volver) {
      if (panel.hidden) return;
      panel.hidden = true; caja.classList.remove("dsp-abierto");
      document.documentElement.classList.remove("dsp-modal"); if (panel.parentNode !== caja) caja.appendChild(panel); btn.setAttribute("aria-expanded", "false");
      if (volver) btn.focus();
    }
    function elegir(li) {
      sel.selectedIndex = +li.dataset.i; pintar(); cerrar(true);
      sel.dispatchEvent(new Event("change", { bubbles: true }));
    }
    btn.addEventListener("click", function () { panel.hidden ? abrir() : cerrar(true); });
    btn.addEventListener("keydown", function (e) { if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); abrir(); } });
    filtro.addEventListener("input", filtrar);
    function teclas(e) {
      if (e.key === "ArrowDown") { e.preventDefault(); marcar(activo + 1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); marcar(activo - 1); }
      else if (e.key === "Home" && e.target === lista) { e.preventDefault(); marcar(0); }
      else if (e.key === "End" && e.target === lista) { e.preventDefault(); marcar(visibles.length - 1); }
      else if (e.key === "Enter") { e.preventDefault(); if (visibles[activo]) elegir(visibles[activo]); }
      else if (e.key === "Escape") { e.preventDefault(); cerrar(true); }
      else if (e.key === "Tab") cerrar(false);
    }
    filtro.addEventListener("keydown", teclas); lista.addEventListener("keydown", teclas);
    lista.addEventListener("click", function (e) { var li = e.target.closest("li"); if (li) elegir(li); });
    lista.addEventListener("mousemove", function (e) { var li = e.target.closest("li"); if (li && visibles.indexOf(li) !== activo) marcar(visibles.indexOf(li)); });
    document.addEventListener("pointerdown", function (e) { if (!caja.contains(e.target) && !panel.contains(e.target)) cerrar(false); });
    sel.addEventListener("change", pintar);   // si otro script cambia el valor (p. ej. /buscar/ al leer la URL)
    sel.form && sel.form.addEventListener("reset", function () { setTimeout(pintar); });
    pintar(); setTimeout(pintar, 0);
  });

  /* ---------- Menú lateral (cajón) ---------- */
  var cajon = document.getElementById("cajon"), hamb = document.querySelector(".cab-hamburguesa"), antes = null;
  if (cajon && hamb) {
    var abrirM = function (buscar) {
      antes = document.activeElement; cajon.hidden = false;
      requestAnimationFrame(function () { cajon.classList.add("cajon-abierto"); });
      document.documentElement.classList.add("cajon-activo"); hamb.setAttribute("aria-expanded", "true");
      var f = buscar ? cajon.querySelector(".cajon-buscar input") : cajon.querySelector(".cab-icono");
      setTimeout(function () { f.focus(); }, buscar ? 260 : 0);
    };
    var cerrarM = function () {
      if (cajon.hidden) return;
      cajon.classList.remove("cajon-abierto"); document.documentElement.classList.remove("cajon-activo");
      hamb.setAttribute("aria-expanded", "false");
      setTimeout(function () { cajon.hidden = true; }, matchMedia("(prefers-reduced-motion:reduce)").matches ? 0 : 280);
      if (antes && antes.focus) antes.focus();
    };
    document.querySelectorAll("[data-abrir-menu]").forEach(function (b) { b.addEventListener("click", function () { abrirM(b.dataset.abrirMenu === "buscar"); }); });
    cajon.querySelectorAll("[data-cerrar-menu]").forEach(function (b) { b.addEventListener("click", cerrarM); });
    cajon.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { e.preventDefault(); cerrarM(); return; }
      if (e.key !== "Tab") return;   // el foco no sale del menú mientras está abierto
      var f = Array.prototype.filter.call(cajon.querySelectorAll("a[href],button,input,summary"), function (x) { return x.offsetParent !== null; });
      if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    });
    matchMedia("(min-width:1080px)").addEventListener("change", function (m) { if (m.matches) cerrarM(); });
    addEventListener("pageshow", function () { cajon.classList.remove("cajon-abierto"); cajon.hidden = true; document.documentElement.classList.remove("cajon-activo"); });
  }

  /* ---------- Cabecera que se oculta al bajar y vuelve al subir (celular y tablet) ---------- */
  var cab = document.querySelector(".cab"), ultimo = scrollY, chico = matchMedia("(max-width:1079px)");
  if (cab) addEventListener("scroll", function () {
    var y = scrollY;
    if (!chico.matches || document.documentElement.classList.contains("cajon-activo")) { ultimo = y; return; }
    if (Math.abs(y - ultimo) < 8) return;
    cab.classList.toggle("cab-oculta", y > ultimo && y > 160);
    cab.classList.toggle("cab-flotando", y > 10);
    ultimo = y;
  }, { passive: true });

  /* ---------- Cargador al navegar ---------- */
  var html = document.documentElement, t1, t2;
  function cargando() {
    html.classList.add("navegando");
    clearTimeout(t1); clearTimeout(t2);
    t1 = setTimeout(function () { html.classList.add("navegando-lento"); }, 350);
    t2 = setTimeout(listo, 12000);   // red muy lenta o navegación cancelada: no dejar el velo puesto
  }
  function listo() { clearTimeout(t1); clearTimeout(t2); html.classList.remove("navegando", "navegando-lento"); }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (a.target && a.target !== "_self" || a.hasAttribute("download")) return;
    var u = new URL(a.href, location.href);
    if (u.origin !== location.origin || (u.pathname === location.pathname && u.search === location.search)) return;
    cargando();
  });
  document.addEventListener("submit", function (e) { setTimeout(function () { if (!e.defaultPrevented) cargando(); }, 0); });
  addEventListener("pageshow", listo);   // al volver con "atrás" (caché del navegador)
  addEventListener("pagehide", function () { setTimeout(listo, 50); });
})();

/* Índice de las guías: marca la sección que se está leyendo */
(function () {
  var enlaces = document.querySelectorAll(".g-indice a, .g-indice-movil a");
  if (!enlaces.length || !("IntersectionObserver" in window)) return;
  var secciones = Array.prototype.map.call(document.querySelectorAll(".g-indice a"), function (a) {
    return document.getElementById(a.getAttribute("href").slice(1));
  }).filter(Boolean);
  var obs = new IntersectionObserver(function (es) {
    es.forEach(function (e) {
      if (!e.isIntersecting) return;
      enlaces.forEach(function (a) { a.classList.toggle("g-activo", a.getAttribute("href") === "#" + e.target.id); });
    });
  }, { rootMargin: "-30% 0px -60% 0px" });
  secciones.forEach(function (s) { obs.observe(s); });
  document.querySelectorAll(".g-indice-movil a").forEach(function (a) {
    a.addEventListener("click", function () { a.closest("details").open = false; });
  });
})();

// Desplazamiento suave con la rueda del mouse (v18). Solo con mouse en computadora: en celular y en
// panel táctil el desplazamiento nativo ya es suave. Respeta "reducir movimiento" y no toca listas
// con su propio scroll (desplegable, menú lateral).
(function () {
  if (!matchMedia("(hover:hover) and (pointer:fine)").matches) return;
  var html = document.documentElement, reducir = matchMedia("(prefers-reduced-motion:reduce)");
  var meta = scrollY, actual = scrollY, anim = 0, SUAVIDAD = 0.12;
  function tieneScrollPropio(el, dy) {
    for (; el && el.nodeType === 1 && el !== document.body && el !== html; el = el.parentElement) {
      if (el.scrollHeight > el.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(el).overflowY) &&
          (dy < 0 ? el.scrollTop > 0 : el.scrollTop + el.clientHeight < el.scrollHeight - 1)) return true;
    }
    return false;
  }
  function paso() {
    actual += (meta - actual) * SUAVIDAD;
    if (Math.abs(meta - actual) < 0.5) { actual = meta; anim = 0; }
    scrollTo({ top: actual, behavior: "instant" });
    if (anim) anim = requestAnimationFrame(paso);
  }
  addEventListener("wheel", function (e) {
    if (reducir.matches || e.ctrlKey || e.shiftKey || e.defaultPrevented || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    if (html.classList.contains("cajon-activo") || (e.target.closest && e.target.closest(".dsp-panel,.cajon")) ||
        tieneScrollPropio(e.target, e.deltaY)) return;
    var dy = e.deltaMode === 1 ? e.deltaY * 40 : e.deltaMode === 2 ? e.deltaY * innerHeight : e.deltaY;
    if (e.deltaMode === 0 && Math.abs(dy) < 40 && !anim) return; // saltos pequeños = panel táctil
    e.preventDefault();
    if (!anim) actual = meta = scrollY;
    meta = Math.max(0, Math.min(html.scrollHeight - innerHeight, meta + dy));
    if (!anim) anim = requestAnimationFrame(paso);
  }, { passive: false });
  // Teclado, barra de desplazamiento o enlaces: la próxima vuelta de rueda parte de donde quedó
  addEventListener("scroll", function () { if (!anim) actual = meta = scrollY; }, { passive: true });
})();
