(() => {
  const api = window.WifiAuditApi;
  const state = { module: "inventario", inventory: [], audits: [], permissions: new Map(), selected: null, error: "", loading: true, alerts: [], alertLoading: false, alertError: "", alertFilter: "", alertRequest: 0 };
  const names = { dashboard: "Dashboard", inventario: "Inventario", autorizacion: "Autorización", evaluacion: "Evaluación de seguridad", resultados: "Resultados", alertas: "Alertas", auditorias: "Historial de auditorías" };
  const esc = value => String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
  const current = () => state.inventory.find(item => item.assetId === state.selected);
  const date = value => value ? new Date(value).toLocaleString("es-PE") : "No disponible";
  const signal = item => [item.signalPercent == null ? "" : `${item.signalPercent} %`, item.signalDbm == null ? "" : `${item.signalDbm} dBm`].filter(Boolean).join(" · ") || "No medida";
  const selectedOptions = () => state.inventory.map(item => `<option value="${esc(item.assetId)}" ${item.assetId === state.selected ? "selected" : ""}>${esc(item.ssid)} · ${esc(item.assetId)}</option>`).join("");
  const result = audit => `<article class="card"><h3>Auditoría ${esc(audit.id)}</h3><p>Radio: ${esc(audit.assetId)} · ${esc(date(audit.startedAt))} · Estado: ${esc(audit.status)}</p><p><b>Nivel:</b> ${esc(audit.result?.level || "No disponible")} · <b>Regla:</b> ${esc(audit.result?.ruleId || "—")} · Versión: ${esc(audit.result?.rulesVersion || "—")}</p><p>${esc(audit.result?.explanation || "Sin explicación")}</p><h4>Recomendaciones</h4><ul>${(audit.result?.recommendations || []).map(item => `<li>${esc(item)}</li>`).join("")}</ul><h4>Limitaciones</h4><ul>${(audit.result?.limitations || []).map(item => `<li>${esc(item)}</li>`).join("")}</ul><button class="button secondary" data-live="download-report" data-id="${esc(audit.id)}">Descargar informe</button></article>`;
  async function downloadReport(audit) {
    const digest = async value => {
      const bytes = new TextEncoder().encode(String(value));
      const hash = await crypto.subtle.digest("SHA-256", bytes);
      return Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
    };
    const auditRef = await digest(audit.id);
    const radioRef = await digest(audit.assetId);
    const clean = value => {
      let text = String(value ?? "No disponible");
      for (const sensitive of [audit.assetId, audit.authorizationId, audit.networkSnapshot?.ssid]) {
        if (sensitive && String(sensitive).length >= 3) text = text.split(String(sensitive)).join("[dato omitido]");
      }
      return text.replace(/\b(?:\d{1,3}\.){3}\d{1,3}\b/g, "[dato omitido]")
        .replace(/\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b/gi, "[dato omitido]")
        .replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, "[dato omitido]")
        .replace(/\b(?:contraseña|password|token|clave|credential|credencial)\s*[:=]\s*\S+/gi, "[dato omitido]");
    };
    const lines = ["WiFiAudit — Informe de evaluación", `Referencia de auditoría (SHA-256 del ID): ${auditRef}`, `Alias del radio (SHA-256 del ID): ${radioRef}`, `Alcance: ${clean(audit.operation)}`, `Inicio: ${clean(date(audit.startedAt))}`, `Fin: ${clean(date(audit.finishedAt))}`, `Duración: ${Number.isFinite(audit.durationMs) ? `${audit.durationMs} ms` : "No disponible"}`, `Estado: ${clean(audit.status)}`, `Regla: ${clean(audit.result?.ruleId)}`, `Versión de reglas: ${clean(audit.result?.rulesVersion)}`, "Evidencia: metadatos de configuración; sin captura inalámbrica.", "", "Hallazgos:", `Nivel: ${clean(audit.result?.level)}`, `Resultado: ${clean(audit.result?.explanation)}`, "", "Recomendaciones:", ...(audit.result?.recommendations || []).map(x => `- ${clean(x)}`), "", "Limitaciones:", ...(audit.result?.limitations || []).map(x => `- ${clean(x)}`)];
    const url = URL.createObjectURL(new Blob([lines.join("\n")], {type:"text/plain;charset=utf-8"}));
    const link = document.createElement("a"); link.href = url; link.download = `wifiaudit-informe-${auditRef}.txt`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function dashboard() {
    return `<h2>Backend local</h2><p class="lead">Datos recibidos de la API local. Este panel no realiza captura inalámbrica.</p><div class="grid three"><article class="card"><h3>Radios</h3><div class="metric">${state.inventory.length}</div></article><article class="card"><h3>Auditorías</h3><div class="metric">${state.audits.length}</div></article><article class="card"><h3>Permisos de esta sesión</h3><div class="metric">${state.permissions.size}</div></article></div><p><button class="button" data-live="refresh">Actualizar desde la API</button></p>`;
  }
  function inventario() {
    return `<div class="create-row"><div><h2>Inventario</h2><p class="lead">Última observación por <code>assetId</code>, según el backend.</p></div><button class="button" data-live="refresh">Actualizar</button></div>${state.inventory.length ? `<div class="table-wrap"><table><thead><tr><th>Radio</th><th>SSID</th><th>Estándar</th><th>Seguridad / cifrado / autenticación</th><th>Canal</th><th>Señal</th><th>Observado</th><th>Guardado</th><th>Origen</th><th>Acción</th></tr></thead><tbody>${state.inventory.map(item => `<tr><td>${esc(item.assetId)}</td><td>${esc(item.ssid)}</td><td>${esc(item.wifiStandard || "Desconocido")}</td><td>${esc(item.securityProtocol || "Desconocido")} / ${esc(item.cipher || "Desconocido")} / ${esc(item.authentication || "Desconocido")}</td><td>${esc(item.channel ?? "—")}</td><td>${esc(signal(item))}</td><td>${esc(date(item.observedAt))}</td><td>${esc(date(item.createdAt))}</td><td>${esc(item.source)}</td><td><button data-live="select" data-id="${esc(item.assetId)}">Seleccionar</button></td></tr>`).join("")}</tbody></table></div>` : `<div class="blank"><h2>No hay redes disponibles</h2><p>La API devolvió un inventario vacío. La interfaz no añade redes simuladas.</p></div>`}`;
  }
  function autorizacion() {
    if (!current()) return `<h2>Autorización</h2><p>Primero debe existir un radio en el inventario.</p>`;
    const permission = state.permissions.get(state.selected);
    return `<h2>Autorización de evaluación</h2><p class="lead">Confirma el permiso para el radio seleccionado. El backend comprobará el alcance y la vigencia al evaluar.</p><div class="notice">Uso exclusivo con radios propios y autorización del laboratorio. La declaración del operador no verifica su identidad.</div><form id="live-authorization" class="card"><div class="field"><label for="live-asset">Radio</label><select id="live-asset">${selectedOptions()}</select></div><div class="field"><label for="live-actor">Nombre del operador que confirma</label><input id="live-actor" name="actorName" required maxlength="120"></div><div class="field"><label for="live-minutes">Vigencia en minutos</label><input id="live-minutes" name="minutes" type="number" min="1" max="1440" value="60" required></div><label class="check"><input id="live-consent" name="confirmed" type="checkbox" required><span>Confirmo propiedad y permiso para evaluar este radio.</span></label><button class="button">Registrar permiso</button></form>${permission ? `<div class="status"><b>Permiso registrado en esta sesión.</b> Vence: ${esc(date(permission.expiresAt))}. El backend confirmará su validez al evaluar; puede haber sido revocado.</div>` : ""}`;
  }
  function evaluacion() {
    const item = current();
    if (!item) return `<h2>Evaluación</h2><p>Primero debe existir un radio en el inventario.</p>`;
    const permission = state.permissions.get(item.assetId);
    const latest = state.audits.find(audit => audit.assetId === item.assetId);
    return `<h2>Evaluación de seguridad</h2><p class="lead">El resultado procede exclusivamente del backend. No se infiere seguridad desde el estándar WiFi ni se ejecutan capturas.</p><div class="field"><label for="live-asset">Radio</label><select id="live-asset">${selectedOptions()}</select></div><p>Protocolo: ${esc(item.securityProtocol || "Desconocido")} · Estándar: ${esc(item.wifiStandard || "Desconocido")} · Señal: ${esc(signal(item))}</p>${permission ? `<button class="button" data-live="evaluate">Evaluar con permiso registrado</button>` : `<p>Registra primero el permiso <code>configurationAssessment</code> para este radio.</p><button class="button" data-live="navigate" data-target="autorizacion">Ir a autorización</button>`}${latest ? result(latest) : `<div class="blank"><h3>Sin evaluación</h3><p>No se presenta una clasificación calculada en el navegador.</p></div>`}`;
  }
  function historial() {
    return `<h2>Historial de auditorías</h2><p class="lead">Resultados persistidos por el backend.</p><button class="button" data-live="refresh">Actualizar</button>${state.audits.length ? state.audits.map(result).join("") : `<div class="blank"><h3>Sin auditorías</h3><p>La API devolvió una lista vacía.</p></div>`}`;
  }
  function alertas() {
    const content = state.alertLoading ? `<div class="blank" role="status">Consultando alertas de la API local…</div>` : state.alertError ? `<div class="error-box" role="alert"><h3>No se pudieron consultar las alertas</h3><p>${esc(state.alertError)}</p><button class="button" data-live="refresh-alerts">Reintentar</button></div>` : !state.alerts.length ? `<div class="blank"><h3>Sin alertas</h3><p>La API devolvió una lista vacía para este filtro.</p></div>` : state.alerts.map(a => `<article class="card"><div class="meta"><span class="pill">${a.level === "review" ? "Revisión" : "Sospechosa"} · ${esc(a.level)}</span> <strong>Puntaje: ${esc(a.score)} / 100</strong></div><h3>Radio ${esc(a.radioRef)}</h3><p>assetId: ${esc(a.assetId)} · Fecha observada: ${esc(date(a.observedAt))}</p><h4>Indicadores</h4><ul>${a.indicators.map(x => `<li>${esc(x)}</li>`).join("")}</ul><h4>Explicación</h4><p>${esc(a.explanation)}</p><h4>Limitaciones</h4><ul>${a.limitations.map(x => `<li>${esc(x)}</li>`).join("")}</ul></article>`).join("");
    return `<h2>Alertas de seguridad</h2><p class="lead">Indicios para revisión humana: no confirman una suplantación. La captura física está pendiente de validación.</p><form id="live-alert-filter" class="card"><label for="alert-asset">Filtrar por assetId</label><input id="alert-asset" name="assetId" maxlength="80" value="${esc(state.alertFilter)}" placeholder="Identificador del radio"><button class="button">Consultar alertas</button></form>${content}`;
  }
  async function refreshAlerts() {
    const request = ++state.alertRequest;
    state.alertLoading = true; state.alertError = ""; state.alerts = []; render();
    try { const alerts = await api.listAlerts(state.alertFilter); if (request === state.alertRequest) state.alerts = alerts; }
    catch (error) { if (request === state.alertRequest) state.alertError = error.message; }
    finally { if (request === state.alertRequest) { state.alertLoading = false; render(); } }
  }
  function render() {
    const view = document.getElementById("view");
    const title = names[state.module] || state.module;
    document.getElementById("page-title").textContent = title;
    document.getElementById("crumb").textContent = `WIFIAUDIT / ${title.toUpperCase()}`;
    document.getElementById("integration-badge").textContent = state.error ? "API SIN CONEXIÓN" : "API LOCAL";
    document.querySelectorAll("[data-module]").forEach(button => button.classList.toggle("active", button.dataset.module === state.module));
    const pages = { dashboard, inventario, autorizacion, evaluacion, resultados: historial, alertas, auditorias: historial };
    view.innerHTML = state.module === "alertas" ? alertas() : state.loading ? `<h2>Consultando backend local…</h2>` : state.error ? `<div class="error-box"><h2>No se pudo consultar la API</h2><p>${esc(state.error)}</p><button class="button" data-live="refresh">Reintentar</button></div>` : pages[state.module] ? pages[state.module]() : `<div class="blank"><h2>Módulo pendiente de integración</h2><p>El backend local aún no ofrece esta operación. Usa el prototipo abierto como archivo para ver su demostración separada.</p></div>`;
  }
  async function refresh() {
    state.loading = true; state.error = ""; render();
    try {
      const [inventory, audits] = await Promise.all([api.listInventory(), api.listAudits()]);
      state.inventory = inventory.items;
      state.audits = audits;
      if (!state.inventory.some(item => item.assetId === state.selected)) state.selected = state.inventory[0]?.assetId || null;
    } catch (error) {
      state.inventory = []; state.audits = []; state.permissions.clear(); state.selected = null;
      state.error = error.message;
    } finally { state.loading = false; render(); }
  }
  async function handleClick(event) {
    const button = event.target.closest("[data-module],[data-live]");
    if (!button) return;
    event.preventDefault();
    if (button.dataset.module || button.dataset.live === "navigate") { state.module = button.dataset.module || button.dataset.target; if (state.module === "alertas") return refreshAlerts(); }
    else if (button.dataset.live === "select") { state.selected = button.dataset.id; state.module = "autorizacion"; }
    else if (button.dataset.live === "refresh") return refresh();
    else if (button.dataset.live === "refresh-alerts") return refreshAlerts();
    else if (button.dataset.live === "download-report") { const audit = state.audits.find(item => item.id === button.dataset.id); if (audit) await downloadReport(audit); return; }
    else if (button.dataset.live === "evaluate") {
      const assetId = state.selected;
      const permission = state.permissions.get(assetId);
      if (!permission) { state.module = "autorizacion"; return render(); }
      try {
        const audit = await api.evaluate({ assetId, authorizationId: permission.id });
        state.audits.unshift(audit);
        document.getElementById("notice").textContent = "Evaluación registrada por el backend.";
      } catch (error) {
        if (error.status === 403) state.permissions.delete(assetId);
        document.getElementById("notice").textContent = error.message;
      }
    }
    render();
  }
  async function handleSubmit(event) {
    if (event.target.id === "live-alert-filter") { event.preventDefault(); state.alertFilter = document.getElementById("alert-asset").value.trim(); return refreshAlerts(); }
    if (event.target.id !== "live-authorization") return;
    event.preventDefault();
    const actorName = document.getElementById("live-actor").value.trim();
    const validForMinutes = Number(document.getElementById("live-minutes").value);
    if (!actorName || !Number.isInteger(validForMinutes) || validForMinutes < 1 || validForMinutes > 1440) return;
    const assetId = state.selected;
    try {
      const permission = await api.authorize({ assetId, actorName, validForMinutes, confirmed: document.getElementById("live-consent").checked });
      if (permission.assetId !== assetId || !permission.id) throw new Error("La respuesta de autorización no corresponde al radio seleccionado.");
      state.permissions.set(assetId, permission);
      state.module = "evaluacion";
      document.getElementById("notice").textContent = "Permiso registrado; el backend verificará su vigencia al evaluar.";
    } catch (error) { document.getElementById("notice").textContent = error.message; }
    render();
  }
  function start() {
    document.getElementById("flow-select").closest(".flow-control").hidden = true;
    document.getElementById("reset-data").hidden = true;
    document.addEventListener("click", handleClick);
    document.addEventListener("submit", handleSubmit);
    document.addEventListener("change", event => { if (event.target.id === "live-asset") { state.selected = event.target.value; render(); } });
    const toggle = document.getElementById("toggle-sidebar");
    toggle.addEventListener("click", () => { const hidden = document.querySelector(".shell").classList.toggle("panel-hidden"); const label = hidden ? "Mostrar panel" : "Ocultar panel"; toggle.setAttribute("aria-expanded", String(!hidden)); toggle.setAttribute("aria-label", label); toggle.title = label; });
    refresh();
  }
  window.WifiAuditLive = { start };
})();
