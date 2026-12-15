(() => {
  const api = window.WifiAuditApi;
  const state = { module: "inventario", inventory: [], audits: [], permissions: new Map(), selected: null, error: "", loading: true, alerts: [], alertLoading: false, alertError: "", alertFilter: "", alertRequest: 0, alertsLoaded: false, policy: null, openAudit: null };
  const names = { dashboard: "Dashboard", inventario: "Inventario", autorizacion: "Autorización", evaluacion: "Evaluación de seguridad", resultados: "Resultados", alertas: "Alertas", auditorias: "Historial de auditorías", diccionarios: "Diccionarios", prueba: "Prueba controlada", configuracion: "Configuración" };
  const esc = value => String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
  const current = () => state.inventory.find(item => item.assetId === state.selected);
  const date = value => value ? new Date(value).toLocaleString("es-PE") : "No disponible";
  const signal = item => [item.signalPercent == null ? "" : `${item.signalPercent} %`, item.signalDbm == null ? "" : `${item.signalDbm} dBm`].filter(Boolean).join(" · ") || "No medida";
  const selectedOptions = () => state.inventory.map(item => `<option value="${esc(item.assetId)}" ${item.assetId === state.selected ? "selected" : ""}>${esc(item.ssid)} · ${esc(item.assetId)}</option>`).join("");
  const levelLabel = level => ({ highRisk: "Riesgo alto", review: "Requiere revisión", unknown: "Sin datos suficientes", notApplicable: "No aplica" }[level] || "Sin evaluar");
  const auditStatus = status => ({ completed: "Completada", failed: "Fallida", cancelled: "Cancelada", timedOut: "Tiempo agotado", running: "En curso", pending: "Pendiente" }[status] || status || "Desconocido");
  const levelClass = level => ({ highRisk: "risk-high", review: "risk-review", unknown: "risk-unknown", notApplicable: "risk-na" }[level] || "risk-unknown");
  const latestAudit = assetId => state.audits.find(audit => audit.assetId === assetId && audit.operation === "configurationAssessment");
  const auditIsCurrent = (audit, item) => !item?.observedAt || !audit?.networkSnapshot?.observedAt || new Date(audit.networkSnapshot.observedAt) >= new Date(item.observedAt);
  const risk = (level, suffix = "") => `<span class="risk-tag ${levelClass(level)}">${esc(levelLabel(level))}${suffix ? ` · ${esc(suffix)}` : ""}</span>`;
  const detailList = (title, entries) => `<div class="finding-list"><h4>${title}</h4><ul>${entries.map(entry => `<li>${esc(entry)}</li>`).join("")}</ul></div>`;
  const result = audit => `<article class="assessment card"><div class="assessment-head"><div><p class="eyebrow">EVALUACIÓN REGISTRADA</p><h3>${esc(audit.assetId)}</h3><p class="mini">${esc(date(audit.startedAt))} · ${esc(auditStatus(audit.status))} · ${esc(Number.isFinite(audit.durationMs) ? `${audit.durationMs} ms` : "Duración no disponible")}</p></div>${risk(audit.result?.level)}</div><p class="assessment-explanation">${esc(audit.result?.explanation || "Sin explicación")}</p>${detailList("Qué hacer", audit.result?.recommendations || [])}<details class="assessment-details"><summary>Ver evidencia y límites</summary><p>Operación ${esc(audit.operation)} · regla ${esc(audit.result?.ruleId || "—")} · versión ${esc(audit.result?.rulesVersion || "—")}</p>${detailList("Limitaciones", audit.result?.limitations || [])}</details><div class="assessment-actions"><button class="button secondary" data-live="download-report" data-id="${esc(audit.id)}">Descargar log (JSON Lines)</button><button class="button secondary" data-live="print-report" data-id="${esc(audit.id)}">Vista de impresión / PDF</button></div></article>`;
  const redact = (audit, value) => {
    let text = String(value ?? "No disponible");
    for (const sensitive of [audit.assetId, audit.authorizationId, audit.networkSnapshot?.ssid]) {
      if (sensitive && String(sensitive).length >= 3) text = text.split(String(sensitive)).join("[dato omitido]");
    }
    return text.replace(/\b(?:\d{1,3}\.){3}\d{1,3}\b/g, "[dato omitido]")
      .replace(/\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b/gi, "[dato omitido]")
      .replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, "[dato omitido]")
      .replace(/\b(?:contraseña|password|token|clave|credential|credencial)\s*[:=]\s*\S+/gi, "[dato omitido]");
  };
  const digest = async value => {
    const bytes = new TextEncoder().encode(String(value));
    const hash = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
  };
  async function downloadReport(audit) {
    // Registro de auditoría en JSON Lines (un evento por línea), saneado.
    // Formato estructurado alineado con NIST SP 800-53 AU-3 (contenido del registro):
    // qué evento, cuándo (ISO 8601 UTC), origen, resultado y referencias. Es el log
    // técnico, distinto del informe ejecutivo (vista de impresión / PDF).
    const auditRef = await digest(audit.id);
    const radioRef = await digest(audit.assetId);
    const clean = value => redact(audit, value);
    const iso = value => { const parsed = new Date(value); return Number.isNaN(parsed.getTime()) ? new Date().toISOString() : parsed.toISOString(); };
    const records = [
      { schema: "wifiaudit.auditlog/1", type: "meta", standard: "NIST SP 800-53 AU-3",
        generatedAt: new Date().toISOString(), auditRef, radioRef, scope: audit.operation,
        rulesVersion: audit.result?.rulesVersion || null,
        source: audit.networkSnapshot?.source === "synthetic" ? "synthetic" : "local",
        evidence: "metadatos de configuracion; sin captura inalambrica" },
      { ts: iso(audit.startedAt), level: "info", event: "audit.started",
        auditRef, radioRef, scope: clean(audit.operation), outcome: "started" },
      { ts: iso(audit.finishedAt), level: "info", event: "assessment.evaluated",
        auditRef, radioRef, rule: audit.result?.ruleId || null, result: audit.result?.level || null,
        finding: clean(audit.result?.explanation), outcome: "completed" },
      { ts: iso(audit.finishedAt), level: "info", event: "audit.finished",
        auditRef, radioRef, status: clean(audit.status),
        durationMs: Number.isFinite(audit.durationMs) ? audit.durationMs : null, outcome: clean(audit.status) },
    ];
    const text = records.map(record => JSON.stringify(record)).join("\n") + "\n";
    const url = URL.createObjectURL(new Blob([text], {type:"application/x-ndjson;charset=utf-8"}));
    const link = document.createElement("a"); link.href = url; link.download = `wifiaudit-auditlog-${auditRef}.log`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  async function printExecutiveReport(audit) {
    const auditRef = await digest(audit.id);
    const radioRef = await digest(audit.assetId);
    const safe = value => esc(redact(audit, value));
    const list = entries => `<ul>${entries.map(value => `<li>${safe(value)}</li>`).join("")}</ul>`;
    document.getElementById("modal-root").innerHTML = `<dialog class="executive-backdrop" aria-label="Informe ejecutivo"><div class="executive-shell"><div class="executive-tools"><button class="button secondary" data-live="close-executive" autofocus>Cerrar</button><button class="button" data-live="print-executive">Imprimir o guardar como PDF</button></div><article class="executive-report"><p class="eyebrow">WIFIAUDIT · INFORME EJECUTIVO</p><h1>Evaluación de configuración WiFi</h1>${audit.networkSnapshot?.source === "synthetic" ? "<p>Datos sintéticos de demostración.</p>" : ""}<p class="mini">Referencia de auditoría: ${auditRef}</p><div class="executive-hero"><p class="eyebrow">RESULTADO</p><h2>${safe(levelLabel(audit.result?.level))}</h2><p>${safe(audit.result?.explanation)}</p></div><div class="executive-grid"><div><b>Radio (alias)</b><span>${radioRef}</span></div><div><b>Estado</b><span>${safe(auditStatus(audit.status))}</span></div><div><b>Inicio</b><span>${safe(date(audit.startedAt))}</span></div><div><b>Duración</b><span>${safe(Number.isFinite(audit.durationMs) ? `${audit.durationMs} ms` : "No disponible")}</span></div></div><h2>Acciones recomendadas</h2>${list(audit.result?.recommendations || [])}<h2>Alcance y límites</h2><p>Esta evaluación utiliza metadatos de configuración; no acredita captura inalámbrica ni fortaleza de contraseña.</p>${list(audit.result?.limitations || [])}<p class="mini">Regla ${safe(audit.result?.ruleId)} · versión ${safe(audit.result?.rulesVersion)}. Generado para revisión humana.</p></article></div></dialog>`;
    const dialog = document.getElementById("modal-root").querySelector("dialog");
    dialog.addEventListener("close", () => dialog.remove(), { once: true });
    dialog.showModal();
  }
  async function openLabExecutive() {
    const counts = { highRisk: 0, review: 0, unknown: 0, notApplicable: 0, unevaluated: 0 };
    const rows = state.inventory.map(item => {
      const audit = latestAudit(item.assetId);
      const current = audit && auditIsCurrent(audit, item);
      const level = current ? (audit.result?.level || "unknown") : "unevaluated";
      counts[level in counts ? level : "unknown"]++;
      return { item, audit: current ? audit : null, level: current ? audit.result?.level : null };
    });
    const aliases = {};
    await Promise.all(state.inventory.map(async item => { aliases[item.assetId] = await digest(item.assetId); }));
    const attention = rows.filter(row => row.level === "highRisk" || row.level === "review");
    const alias = assetId => `${esc((aliases[assetId] || "").slice(0, 12))}…`;
    const tableRows = rows.length ? rows.map(row => `<tr><td><code>${alias(row.item.assetId)}</code></td><td>${esc(row.item.securityProtocol || "—")}</td><td>${row.level ? esc(levelLabel(row.level)) : "Sin evaluación vigente"}</td></tr>`).join("") : `<tr><td colspan="3">Sin radios registrados.</td></tr>`;
    const attentionBlocks = attention.length ? attention.map(row => `<div class="exec-attention"><b>Radio ${alias(row.item.assetId)} · ${esc(levelLabel(row.level))}</b><p class="mini">${esc(redact(row.audit, row.audit.result?.explanation))}</p>${(row.audit.result?.recommendations || []).length ? `<ul>${row.audit.result.recommendations.map(x => `<li>${esc(redact(row.audit, x))}</li>`).join("")}</ul>` : ""}</div>`).join("") : "<p>Ningún radio requiere atención en su última evaluación vigente.</p>";
    const alertsLine = state.alertsLoaded ? `${state.alerts.length} en la última consulta` : "No consultadas en esta sesión";
    document.getElementById("modal-root").innerHTML = `<dialog class="executive-backdrop" aria-label="Informe ejecutivo del laboratorio"><div class="executive-shell"><div class="executive-tools"><button class="button secondary" data-live="close-executive" autofocus>Cerrar</button><button class="button" data-live="print-executive">Imprimir o guardar como PDF</button></div><article class="executive-report"><p class="eyebrow">WIFIAUDIT · INFORME EJECUTIVO DEL LABORATORIO</p><h1>Estado de la red del laboratorio</h1><p class="mini">Generado el ${esc(date(new Date().toISOString()))} · para revisión humana</p><div class="executive-hero"><p class="eyebrow">RESUMEN</p><h2>${counts.highRisk + counts.review} de ${state.inventory.length} radios requieren atención</h2><p>${counts.highRisk} en riesgo alto · ${counts.review} en revisión · ${counts.unevaluated + counts.unknown} sin evaluación vigente.</p></div><div class="executive-grid"><div><b>Radios registrados</b><span>${state.inventory.length}</span></div><div><b>Riesgo alto</b><span>${counts.highRisk}</span></div><div><b>En revisión</b><span>${counts.review}</span></div><div><b>Alertas</b><span>${esc(alertsLine)}</span></div></div><h2>Radios y nivel vigente</h2><table class="permit-table"><thead><tr><th>Alias del radio</th><th>Protocolo</th><th>Nivel</th></tr></thead><tbody>${tableRows}</tbody></table><h2>Radios que requieren atención</h2>${attentionBlocks}<h2>Alcance y límites</h2><p>El informe resume evaluaciones de metadatos de configuración; no acredita captura inalámbrica ni fortaleza de contraseña. Una evaluación vigente no certifica que una red sea segura.</p><p class="mini">Alias = SHA-256 del identificador del radio. Generado para revisión humana del laboratorio.</p></article></div></dialog>`;
    const dialog = document.getElementById("modal-root").querySelector("dialog");
    dialog.addEventListener("close", () => dialog.remove(), { once: true });
    dialog.showModal();
  }

  function dashboard() {
    const counts = { highRisk: 0, review: 0, unknown: 0, notApplicable: 0, unevaluated: 0 };
    state.inventory.forEach(item => { const audit = latestAudit(item.assetId); const key = audit && auditIsCurrent(audit, item) ? audit.result?.level : "unevaluated"; counts[key in counts ? key : "unknown"]++; });
    const recent = state.audits.slice(0, 4);
    return `<div class="product-hero"><div><p class="eyebrow">PANEL DEL LABORATORIO</p><h2>Estado del laboratorio</h2><p>Radios, evaluaciones y alertas de la red del laboratorio.</p></div><button class="button secondary" data-live="lab-executive">Informe ejecutivo</button></div><div class="summary-grid"><article class="summary-card"><span>Radios registrados</span><strong>${state.inventory.length}</strong><small>Inventario del backend</small></article><article class="summary-card"><span>Requieren atención</span><strong>${counts.highRisk + counts.review}</strong><small>${counts.highRisk} riesgo alto · ${counts.review} en revisión</small></article><article class="summary-card"><span>Sin evaluación vigente</span><strong>${counts.unevaluated + counts.unknown}</strong><small>Incluye información insuficiente</small></article><article class="summary-card"><span>Alertas</span><strong>${state.alertsLoaded ? state.alerts.length : "—"}</strong><small>${state.alertsLoaded ? (state.alertFilter ? `Última consulta filtrada por ${esc(state.alertFilter)}` : "Última consulta en Alertas") : "Abre Alertas para consultar el backend"}</small></article></div><div class="dashboard-columns"><section class="card"><div class="section-heading"><h3>Inventario prioritario</h3><button class="button secondary" data-live="navigate" data-target="inventario">Ver inventario</button></div>${state.inventory.length ? `<div class="compact-list">${state.inventory.slice(0, 5).map(item => { const audit = latestAudit(item.assetId); return `<div><span><b>${esc(item.ssid)}</b><small>${esc(item.assetId)} · ${esc(item.source)}</small></span>${audit && auditIsCurrent(audit, item) ? risk(audit.result?.level) : risk(null)}</div>`; }).join("")}</div>` : `<p class="lead">Todavía no hay radios registrados.</p>`}</section><section class="card"><div class="section-heading"><h3>Actividad reciente</h3><button class="button secondary" data-live="navigate" data-target="auditorias">Abrir historial</button></div>${recent.length ? `<div class="compact-list">${recent.map(audit => `<div><span><b>${esc(audit.assetId)}</b><small>${esc(date(audit.startedAt))}</small></span>${risk(audit.result?.level)}</div>`).join("")}</div>` : `<p class="lead">Aún no hay auditorías.</p>`}</section></div><p class="source-note">El panel muestra datos de la API local. Una evaluación completada no certifica que una red sea segura. La captura inalámbrica se valida por separado.</p>`;
  }
  function inventario() {
    return `<div class="section-heading"><div><h2>Inventario</h2><p class="lead">Una ficha por radio registrado. Abre los detalles para ver todos los datos observados.</p></div></div>${state.inventory.length ? `<div class="inventory-list">${state.inventory.map(item => { const audit = latestAudit(item.assetId); const currentLevel = audit && auditIsCurrent(audit, item); return `<article class="inventory-row card"><div class="inventory-main"><div><p class="eyebrow">${esc(item.assetId)}</p><h3>${esc(item.ssid)}</h3><p class="mini">${esc(item.securityProtocol || "Protocolo desconocido")} / ${esc(item.cipher || "Cifrado desconocido")} / ${esc(item.authentication || "Autenticación desconocida")} · Canal ${esc(item.channel ?? "—")} · ${esc(signal(item))}</p></div><div class="inventory-status">${currentLevel ? risk(audit.result?.level) : risk(null, audit ? "evaluación anterior" : "sin evaluación")}<small>${audit ? `Última evaluación: ${esc(date(audit.startedAt))}` : "Pendiente de evaluar"}</small></div></div><details class="inventory-details"><summary>Datos de la observación</summary><dl><div><dt>Estándar</dt><dd>${esc(item.wifiStandard || "Desconocido")}</dd></div><div><dt>Protocolo</dt><dd>${esc(item.securityProtocol || "Desconocido")}</dd></div><div><dt>Cifrado</dt><dd>${esc(item.cipher || "Desconocido")}</dd></div><div><dt>Autenticación</dt><dd>${esc(item.authentication || "Desconocido")}</dd></div><div><dt>Canal</dt><dd>${esc(item.channel ?? "—")}</dd></div><div><dt>Señal</dt><dd>${esc(signal(item))}</dd></div><div><dt>Observado</dt><dd>${esc(date(item.observedAt))}</dd></div><div><dt>Guardado</dt><dd>${esc(date(item.createdAt))}</dd></div><div><dt>Origen</dt><dd>${esc(item.source)}</dd></div></dl></details><div class="inventory-actions"><button class="button secondary" data-live="select" data-id="${esc(item.assetId)}">Seleccionar radio</button></div></article>`; }).join("")}</div>` : `<div class="blank"><h2>No hay redes disponibles</h2><p>La API devolvió un inventario vacío. La interfaz no añade redes simuladas.</p></div>`}`;
  }
  function chiefPermissionSummary(permission) {
    return `<div class="status"><strong>Permiso confirmado por el backend</strong><dl class="permission-summary"><dt>ID del permiso</dt><dd><code>${esc(permission.id)}</code></dd><dt>Vigente hasta</dt><dd>${esc(date(permission.expiresAt))}</dd></dl></div>`;
  }
  function autorizacion() {
    if (!current()) return `<h2>Autorización</h2><p>Primero debe existir un radio en el inventario.</p>`;
    const permission = state.permissions.get(state.selected);
    if (state.policy?.chiefApprovalRequired) return `<h2>Autorización del auditor jefe</h2><p class="lead">Organización: ${esc(state.policy.organization)} · reglas ${esc(state.policy.rulesVersion)}.</p><div class="notice">El auditor jefe registra el permiso fuera del navegador con su credencial privada. El token del jefe nunca se introduce en esta página.</div><div class="card"><div class="field"><label for="live-asset">Radio</label><select id="live-asset">${selectedOptions()}</select></div><p>Entrega al jefe el identificador <b>${esc(state.selected)}</b> y el alcance <code>configurationAssessment</code>. Cuando él registre el permiso, introduce aquí el ID que te comunique.</p><form id="live-permission-link"><div class="field"><label for="live-permission-id">ID del permiso aprobado</label><input id="live-permission-id" required maxlength="80" autocomplete="off"></div><button class="button">Comprobar permiso</button></form></div>${permission ? chiefPermissionSummary(permission) : ""}`;
    return `<h2>Autorización de evaluación</h2><p class="lead">Confirma el permiso para el radio seleccionado. El backend comprobará el alcance y la vigencia al evaluar.</p><div class="notice">Uso exclusivo con radios propios y autorización del laboratorio. La declaración del operador no verifica su identidad.</div><form id="live-authorization" class="card"><div class="field"><label for="live-asset">Radio</label><select id="live-asset">${selectedOptions()}</select></div><div class="field"><label for="live-actor">Nombre del operador que confirma</label><input id="live-actor" name="actorName" required maxlength="120"></div><div class="field"><label for="live-minutes">Vigencia en minutos</label><input id="live-minutes" name="minutes" type="number" min="1" max="1440" value="60" required></div><div class="field"><label for="live-reason">Motivo del permiso (queda en el registro)</label><input id="live-reason" name="reason" required maxlength="300" placeholder="Para qué se autoriza este radio"></div><label class="check"><input id="live-consent" name="confirmed" type="checkbox" required><span>Confirmo propiedad y permiso para evaluar este radio.</span></label><button class="button">Registrar permiso</button></form>${permission ? `<div class="status"><b>Permiso registrado en esta sesión.</b> Vence: ${esc(date(permission.expiresAt))}. El backend confirmará su validez al evaluar; puede haber sido revocado.</div>` : ""}${permitLog()}`;
  }
  function evaluacion() {
    const item = current();
    if (!item) return `<h2>Evaluación</h2><p>Primero debe existir un radio en el inventario.</p>`;
    const permission = state.permissions.get(item.assetId);
    const latest = latestAudit(item.assetId);
    return `<div class="section-heading"><div><h2>Evaluación de configuración</h2><p class="lead">El backend clasifica los metadatos observados. No mide la clave ni verifica toda la seguridad.</p></div></div><div class="evaluation-toolbar card"><div class="field"><label for="live-asset">Radio</label><select id="live-asset">${selectedOptions()}</select></div><div><p class="mini">${esc(item.securityProtocol || "Protocolo desconocido")} · ${esc(item.wifiStandard || "Estándar desconocido")} · ${esc(signal(item))}</p>${permission ? `<button class="button" data-live="evaluate">Evaluar con permiso registrado</button>` : `<p>Registra primero el permiso <code>configurationAssessment</code> para este radio.</p><button class="button secondary" data-live="navigate" data-target="autorizacion">Ir a autorización</button>`}</div></div>${permission && state.policy?.chiefApprovalRequired ? chiefPermissionSummary(permission) : ""}${latest ? `${!auditIsCurrent(latest, item) ? `<div class="status warn">Esta evaluación corresponde a una observación anterior. Evalúa nuevamente para obtener un nivel vigente.</div>` : ""}${result(latest)}` : `<div class="blank"><h3>Sin evaluación</h3><p>Aún no hay una evaluación registrada para este radio.</p></div>`}`;
  }
  function historial() {
    const selectedAudit = state.audits.find(audit => audit.id === state.openAudit);
    return `<div class="section-heading"><div><h2>Historial de auditorías</h2><p class="lead">Resultados persistidos por el backend, ordenados por fecha.</p></div></div>${state.audits.length ? `<div class="table-wrap history-table"><table><thead><tr><th>Fecha</th><th>Radio</th><th>Estado</th><th>Nivel</th><th>Detalle</th></tr></thead><tbody>${state.audits.map(audit => `<tr><td>${esc(date(audit.startedAt))}</td><td><b>${esc(audit.assetId)}</b></td><td>${esc(auditStatus(audit.status))}</td><td>${risk(audit.result?.level)}</td><td><button class="button secondary" data-live="open-audit" data-id="${esc(audit.id)}">Ver resultado</button></td></tr>`).join("")}</tbody></table></div><div class="history-mobile">${state.audits.map(audit => `<article class="card history-mobile-row"><p class="eyebrow">${esc(date(audit.startedAt))}</p><h3>${esc(audit.assetId)}</h3><p>${esc(auditStatus(audit.status))}</p>${risk(audit.result?.level)}<button class="button secondary" data-live="open-audit" data-id="${esc(audit.id)}">Ver resultado</button></article>`).join("")}</div>${selectedAudit ? `<section class="history-selected"><div class="section-heading"><h3>Detalle de la auditoría elegida</h3><button class="quiet" data-live="close-audit">Cerrar detalle</button></div>${result(selectedAudit)}</section>` : ""}` : `<div class="blank"><h3>Sin auditorías</h3><p>La API devolvió una lista vacía.</p></div>`}`;
  }
  function alertas() {
    const catalog = (state.alertIndicators && state.alertIndicators.indicators) || {};
    const indicatorLabels = { unknownRadioForAuthorizedSsid: "Radio desconocido anuncia el SSID autorizado", securityDowngrade: "Protección anunciada inferior a la línea base", securityMismatch: "Protocolo diferente al inventario", cipherMismatch: "Cifrado diferente al inventario", unexpectedChannel: "Canal fuera de la línea base", abruptSignalChange: "Cambio grande de señal" };
    const indicatorInfo = x => { const c = catalog[x] || {}; return { label: c.label || indicatorLabels[x] || x, explanation: c.explanation || "", recommendation: c.recommendation || "" }; };
    const content = state.alertLoading ? `<div class="blank" role="status">Consultando alertas de la API local…</div>` : state.alertError ? `<div class="error-box" role="alert"><h3>No se pudieron consultar las alertas</h3><p>${esc(state.alertError)}</p><button class="button" data-live="refresh-alerts">Reintentar</button></div>` : !state.alerts.length ? `<div class="blank"><h3>Sin alertas</h3><p>La API devolvió una lista vacía para este filtro.</p></div>` : `<div class="alert-list">${state.alerts.map(a => `<article class="card alert-record"><div class="assessment-head"><div><p class="eyebrow">${esc(date(a.observedAt))} · ${esc(a.assetId)}</p><h3>${a.level === "suspicious" ? "Varios indicios requieren revisión" : "Indicio por comprobar"}</h3></div><span class="risk-tag ${a.level === "suspicious" ? "risk-high" : "risk-review"}">${a.level === "suspicious" ? "Sospechosa" : "Revisar"} · ${esc(a.score)}/100</span></div><p>${esc(a.explanation)}</p><div class="finding-list"><h4>Base en el estándar del laboratorio</h4><ul class="alert-indicators">${a.indicators.map(x => { const info = indicatorInfo(x); return `<li class="alert-indicator"><b>${esc(info.label)}</b>${info.explanation ? `<p class="mini">${esc(info.explanation)}</p>` : ""}${info.recommendation ? `<p class="alert-action"><span>Qué hacer</span>${esc(info.recommendation)}</p>` : ""}</li>`; }).join("")}</ul></div><details class="assessment-details"><summary>Referencia y limitaciones</summary><p>Referencia de radio: ${esc(a.radioRef)}</p>${detailList("Antes de concluir", a.limitations)}</details></article>`).join("")}</div>`;
    return `<div class="section-heading"><div><h2>Alertas de puntos de acceso</h2><p class="lead">Indicios comparados con el inventario autorizado. Requieren verificación humana y no confirman una suplantación.</p></div></div><form id="live-alert-filter" class="card"><label for="alert-asset">Filtrar por assetId</label><input id="alert-asset" name="assetId" maxlength="80" value="${esc(state.alertFilter)}" placeholder="Identificador del radio"><button class="button">Consultar alertas</button></form>${content}<p class="source-note">La captura física sigue pendiente de validación. Una red mallada, extensor o cambio legítimo puede producir indicios similares.</p>`;
  }
  async function refreshAlerts() {
    const request = ++state.alertRequest;
    state.alertLoading = true; state.alertError = ""; state.alerts = []; state.alertsLoaded = false; render();
    try { const alerts = await api.listAlerts(state.alertFilter); if (request === state.alertRequest) { state.alerts = alerts; state.alertsLoaded = true; } }
    catch (error) { if (request === state.alertRequest) state.alertError = error.message; }
    finally { if (request === state.alertRequest) { state.alertLoading = false; render(); } }
  }
  function render() {
    const view = document.getElementById("view");
    const title = names[state.module] || state.module;
    document.getElementById("page-title").textContent = title;
    document.getElementById("crumb").textContent = `WIFIAUDIT / ${title.toUpperCase()}`;
    document.getElementById("integration-badge").textContent = state.module === "alertas" ? (state.alertError ? "ERROR DE API LOCAL" : "API LOCAL") : (state.error ? "API SIN CONEXIÓN" : "API LOCAL");
    document.querySelectorAll("nav [data-module]").forEach(button => {
      const active = button.dataset.module === state.module;
      button.classList.toggle("active", active);
      if (active) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    });
    const pages = { dashboard, inventario, autorizacion, evaluacion, resultados: historial, alertas, auditorias: historial, diccionarios, prueba, configuracion: config };
    view.innerHTML = state.module === "alertas" ? alertas() : state.loading ? `<h2>Consultando backend local…</h2>` : state.error ? `<div class="error-box"><h2>No se pudo consultar la API</h2><p>${esc(state.error)}</p><button class="button" data-live="refresh">Reintentar</button></div>` : pages[state.module] ? pages[state.module]() : `<div class="blank"><h2>Módulo pendiente de integración</h2><p>El backend local aún no ofrece esta operación. Usa el prototipo abierto como archivo para ver su demostración separada.</p></div>`;
  }
  function scopeLabel(scope) {
    return ({ passiveDiscovery: "Descubrimiento pasivo", configurationAssessment: "Evaluación de configuración",
      controlledCapture: "Captura controlada", controlledCredentialTest: "Prueba de credenciales" })[scope] || scope;
  }
  function permitLog() {
    const list = (state.authorizations || []).filter(a => a.assetId === state.selected);
    if (!list.length) return `<section class="card"><h3>Registro de permisos</h3><p class="mini">Aún no hay permisos registrados para este radio.</p></section>`;
    const rows = list.map(a => `<tr><td>${esc(scopeLabel(a.scope))}</td><td>${esc(a.actorName)}</td><td>${esc(a.reason || "—")}</td><td>${esc(date(a.grantedAt))}</td><td>${a.revokedAt ? "Revocado" : "Vigente hasta " + esc(date(a.expiresAt))}</td></tr>`).join("");
    return `<section class="card"><h3>Registro de permisos</h3><p class="mini">Cada permiso queda registrado con su motivo, operador y vigencia.</p><table class="permit-table"><thead><tr><th>Alcance</th><th>Operador</th><th>Motivo</th><th>Otorgado</th><th>Estado</th></tr></thead><tbody>${rows}</tbody></table></section>`;
  }
  function statusLabel(status) {
    return ({ completed: "Completada", failed: "Fallida", timedOut: "Tiempo agotado", cancelled: "Cancelada" })[status] || status;
  }
  function diccionarios() {
    const list = state.dictionaries || [];
    const editing = state.editingDictionary || null;
    const rows = list.length ? list.map(d => `<tr><td>${esc(d.name)}</td><td>${d.entryCount}</td><td>${(d.byteSize / 1024).toFixed(1)} KiB</td><td><code>${esc((d.sha256 || "").slice(0, 12))}…</code></td><td>${esc(date(d.createdAt))}</td><td class="permit-actions"><button class="button secondary small" data-live="edit-dictionary" data-id="${esc(d.id)}" data-name="${esc(d.name)}">Corregir</button> <button class="button secondary small" data-live="remove-dictionary" data-id="${esc(d.id)}">Retirar</button></td></tr>`).join("") : `<tr><td colspan="6" class="mini">Aún no hay diccionarios cargados.</td></tr>`;
    const editNote = editing ? `<p class="mini">Pega la lista corregida completa; al guardar se retira el diccionario anterior y se registra uno nuevo. Por seguridad no se muestra el contenido previo.</p>` : "";
    return `<div class="section-heading"><div><h2>Diccionarios</h2><p class="lead">Listas de contraseñas candidatas para la prueba controlada de credenciales. El motor del laboratorio las usa fuera del navegador; aquí se cargan y administran.</p></div></div>`
      + `<section class="card"><h3>${editing ? `Corregir diccionario «${esc(editing.name)}»` : "Cargar diccionario"}</h3>${editNote}<form id="live-dictionary"><div class="field"><label for="dict-name">Nombre</label><input id="dict-name" required maxlength="80" placeholder="p. ej. corpus-laboratorio"${editing ? ` value="${esc(editing.name)}"` : ""}></div><div class="field"><label for="dict-text">Entradas (una por línea)</label><textarea id="dict-text" required placeholder="contrasena-ejemplo-1&#10;contrasena-ejemplo-2"></textarea></div><div class="toolbar"><button class="button" type="submit">${editing ? "Guardar corrección" : "Cargar"}</button>${editing ? `<button class="button secondary" type="button" data-live="cancel-edit-dictionary">Cancelar</button>` : ""}<span class="mini" id="dict-notice"></span></div></form></section>`
      + `<section class="card"><h3>Diccionarios registrados</h3><table class="permit-table"><thead><tr><th>Nombre</th><th>Entradas</th><th>Tamaño</th><th>SHA-256</th><th>Cargado</th><th></th></tr></thead><tbody>${rows}</tbody></table></section>`;
  }
  function prueba() {
    const jobs = state.jobs || [];
    const rows = jobs.length ? jobs.map(j => `<tr><td>${esc(j.assetId)}</td><td>${j.recovered ? "Recuperada" : "No recuperada"}</td><td>${esc(statusLabel(j.status))}</td><td>${j.entriesTested}/${j.attempts}</td><td>${Math.round(j.elapsedMs)} ms</td><td><code>${esc((j.captureReferenceId || "").slice(0, 16))}</code></td><td>${esc(date(j.createdAt))}</td></tr>`).join("") : `<tr><td colspan="7" class="mini">Aún no hay pruebas registradas.</td></tr>`;
    return `<div class="section-heading"><div><h2>Prueba controlada</h2><p class="lead">Recuperación de contraseña WPA2-PSK sobre una captura propia y autorizada. La ejecuta el motor del laboratorio fuera del navegador; sus resultados quedan registrados aquí.</p></div></div>`
      + `<div class="notice">La prueba se corre con la herramienta del laboratorio (<code>lab_credential_test</code>) usando un permiso de alcance <code>controlledCredentialTest</code> y un diccionario registrado. El navegador no ejecuta la recuperación ni introduce contraseñas.</div>`
      + `<section class="card"><h3>Registro de pruebas</h3><table class="permit-table"><thead><tr><th>Radio</th><th>Resultado</th><th>Estado</th><th>Entradas/Intentos</th><th>Tiempo</th><th>Captura</th><th>Fecha</th></tr></thead><tbody>${rows}</tbody></table></section>`;
  }
  const RULE_ORDER = ["N01", "R01", "R02", "U01", "U02", "U03", "R03", "R04"];
  const RULE_MEANINGS = {
    N01: "Cuándo aplica: la observación es una conexión cableada (no WiFi), así que esta política de metadatos WiFi no corresponde.",
    R01: "Cuándo aplica: la red se declara abierta, sin protección de acceso WiFi. Riesgo alto por diseño.",
    R02: "Cuándo aplica: se observa un protocolo heredado (WEP, WPA) o cifrado TKIP. Riesgo alto por diseño.",
    U01: "Cuándo aplica: se informa SAE en el cifrado. SAE describe la autenticación, no el cifrado, así que falta el dato real.",
    U02: "Cuándo aplica: el protocolo está ausente o no lo cubre esta versión de reglas; no hay base para clasificar.",
    U03: "Cuándo aplica: el cifrado está ausente, es ambiguo o no está cubierto (p. ej. solo dice AES); falta el dato exacto.",
    R03: "Cuándo aplica: modo de transición WPA2/WPA3; falta verificar qué negocia de verdad cada cliente.",
    R04: "Cuándo aplica: se declara WPA2/WPA3 con cifrado moderno (CCMP/GCMP); los metadatos no bastan para aprobar sin más evidencia.",
  };
  function ruleEditors(r) {
    return RULE_ORDER.filter(id => r.rules[id]).map(id => {
      const rule = r.rules[id];
      const ro = r.editable ? "" : " readonly";
      return `<details class="rule-item"><summary><b>${id}</b> · ${esc(rule.name || levelLabel(rule.level))}</summary><p class="mini rule-meaning">${esc(RULE_MEANINGS[id] || "")}</p><div class="field"><label>Nombre descriptivo</label><input data-rule="${id}" data-field="name" maxlength="120"${ro} value="${esc(rule.name || "")}"></div><div class="field"><label>Explicación</label><textarea data-rule="${id}" data-field="explanation"${ro}>${esc(rule.explanation)}</textarea></div><div class="field"><label>Recomendaciones (una por línea)</label><textarea data-rule="${id}" data-field="recommendations"${ro}>${esc(rule.recommendations.join("\n"))}</textarea></div><div class="field"><label>Limitaciones (una por línea)</label><textarea data-rule="${id}" data-field="limitations"${ro}>${esc(rule.limitations.join("\n"))}</textarea></div></details>`;
    }).join("");
  }
  const ALERT_ORDER = ["unknownRadioForAuthorizedSsid", "securityDowngrade", "securityMismatch", "cipherMismatch", "unexpectedChannel", "abruptSignalChange"];
  function alertEditors(cat) {
    return ALERT_ORDER.filter(id => cat.indicators[id]).map(id => {
      const ind = cat.indicators[id];
      return `<details class="rule-item"><summary><b>${esc(ind.label || id)}</b></summary><div class="field"><label>Nombre</label><input data-alert="${id}" data-field="label" maxlength="500" value="${esc(ind.label)}"></div><div class="field"><label>Qué significa según el estándar</label><textarea data-alert="${id}" data-field="explanation">${esc(ind.explanation)}</textarea></div><div class="field"><label>Qué hacer (recomendación)</label><textarea data-alert="${id}" data-field="recommendation">${esc(ind.recommendation)}</textarea></div></details>`;
    }).join("");
  }
  function config() {
    const r = state.rules;
    const ac = state.alertIndicators;
    const alertsCard = !ac ? "" : `<section class="card"><div class="section-heading"><div><h3>Base de las alertas</h3><p class="mini">Define, por indicador, qué significa según tu estándar de seguridad y qué hacer. La vista de Alertas muestra esta base.</p></div><span class="mini">${esc(ac.version || "")}</span></div>${alertEditors(ac)}<div class="toolbar"><button class="button" data-live="save-alert-indicators">Guardar base de alertas</button><span class="mini" id="alert-notice"></span></div></section>`;
    const ct = state.policy || {};
    const chiefCard = ct.chiefApprovalRequired
      ? `<section class="card"><h3>Credencial del auditor jefe</h3><p class="mini">En modo instalable, la credencial se gestiona fuera de la aplicación.</p></section>`
      : `<section class="card"><div class="section-heading"><div><h3>Credencial del auditor jefe</h3><p class="mini">Protege los alcances sensibles (captura y prueba de credenciales): cuando está configurada, otorgarlos exige esta credencial.</p></div><span class="mini">${ct.chiefTokenConfigured ? "Configurada" : "Sin configurar"}</span></div><div class="chief-form">${ct.chiefTokenConfigured ? `<div class="field"><label for="chief-current">Credencial actual</label><input id="chief-current" type="password" autocomplete="off"></div>` : ""}<div class="field"><label for="chief-new">${ct.chiefTokenConfigured ? "Nueva credencial" : "Credencial"} (mín. 12 caracteres)</label><input id="chief-new" type="password" autocomplete="off" minlength="12"></div><div class="toolbar"><button class="button" data-live="save-chief-token">${ct.chiefTokenConfigured ? "Actualizar" : "Configurar"}</button>${ct.chiefTokenConfigured ? `<button class="button secondary" data-live="clear-chief-token">Quitar</button>` : ""}<span class="mini" id="chief-notice"></span></div></div></section>`;
    const rulesCard = !r ? "" : `<section class="card"><div class="section-heading"><div><h3>Reglas de evaluación</h3><p class="mini">${r.editable ? "Define el estándar de seguridad del laboratorio: explicación, recomendaciones y limitaciones de cada regla. La evaluación usa estas reglas." : "Reglas tomadas de la política firmada del auditor jefe (solo lectura)."}</p></div><span class="mini">${esc(r.organization || "")} · ${esc(r.version || "")}</span></div>${ruleEditors(r)}${r.editable ? `<div class="toolbar"><button class="button" data-live="save-rules">Guardar reglas</button><span class="mini" id="notice"></span></div>` : ""}</section>`;
    return `<div class="section-heading"><div><h2>Configuración</h2><p class="lead">Ajustes de esta sesión local.</p></div></div><section class="card"><h3>Datos del backend</h3><p class="mini">La información se carga al abrir la aplicación. Vuelve a cargarla cuando lo necesites; no se actualiza sola.</p><div class="toolbar"><button class="button" data-live="refresh">Actualizar datos</button></div><p class="mini">Radios: ${state.inventory.length} · Auditorías: ${state.audits.length}${state.policy?.chiefApprovalRequired ? " · Aprobación del auditor jefe activa" : ""}</p></section>${chiefCard}${rulesCard}${alertsCard}`;
  }
  async function refresh() {
    state.loading = true; state.error = ""; render();
    try {
      const [inventory, audits, policy, rules, authorizations, dictionaries, jobs, alertIndicators] = await Promise.all([api.listInventory(), api.listAudits(), api.policyStatus ? api.policyStatus() : { chiefApprovalRequired: false }, api.getPolicyRules ? api.getPolicyRules().catch(() => null) : null, api.listAuthorizations ? api.listAuthorizations().catch(() => []) : [], api.listDictionaries ? api.listDictionaries().catch(() => []) : [], api.listJobs ? api.listJobs().catch(() => []) : [], api.getAlertIndicators ? api.getAlertIndicators().catch(() => null) : null]);
      state.inventory = inventory.items;
      state.audits = audits;
      state.policy = policy;
      state.rules = rules;
      state.authorizations = authorizations;
      state.dictionaries = dictionaries;
      state.jobs = jobs;
      state.alertIndicators = alertIndicators;
      if (!state.inventory.some(item => item.assetId === state.selected)) state.selected = state.inventory[0]?.assetId || null;
    } catch (error) {
      state.inventory = []; state.audits = []; state.permissions.clear(); state.selected = null; state.policy = null;
      state.error = error.message;
    } finally { state.loading = false; render(); }
  }
  async function saveRules() {
    if (!state.rules?.editable) return;
    const payload = { organization: state.rules.organization, version: state.rules.version, rules: {} };
    for (const id of Object.keys(state.rules.rules)) {
      const base = state.rules.rules[id];
      const read = field => document.querySelector(`[data-rule="${id}"][data-field="${field}"]`)?.value ?? "";
      const lines = field => read(field).split("\n").map(line => line.trim()).filter(Boolean);
      const ruleName = read("name").trim();
      payload.rules[id] = {
        ...(ruleName ? { name: ruleName } : {}),
        level: base.level, explanation: read("explanation").trim(),
        recommendations: lines("recommendations"), limitations: lines("limitations"),
      };
    }
    try {
      state.rules = await api.savePolicyRules(payload);
      render();
      const notice = document.getElementById("notice");
      if (notice) notice.textContent = "Reglas guardadas; la evaluación ya las usa.";
    } catch (error) {
      const notice = document.getElementById("notice");
      if (notice) notice.textContent = error.message || "No se pudieron guardar las reglas.";
    }
  }

  async function saveAlertIndicators() {
    const ac = state.alertIndicators;
    if (!ac) return;
    const payload = { version: ac.version, indicators: {} };
    for (const id of Object.keys(ac.indicators)) {
      const read = field => document.querySelector(`[data-alert="${id}"][data-field="${field}"]`)?.value ?? "";
      payload.indicators[id] = { label: read("label").trim(), explanation: read("explanation").trim(), recommendation: read("recommendation").trim() };
    }
    try {
      state.alertIndicators = await api.saveAlertIndicators(payload);
      render();
      const notice = document.getElementById("alert-notice");
      if (notice) notice.textContent = "Base de alertas guardada; las alertas ya la usan.";
    } catch (error) {
      const notice = document.getElementById("alert-notice");
      if (notice) notice.textContent = error.message || "No se pudo guardar la base de alertas.";
    }
  }

  async function saveChiefToken(clear) {
    const token = clear ? "" : (document.getElementById("chief-new")?.value || "");
    const currentToken = document.getElementById("chief-current")?.value || "";
    if (!clear && token.length < 12) {
      const n = document.getElementById("chief-notice");
      if (n) n.textContent = "La credencial debe tener al menos 12 caracteres.";
      return;
    }
    try {
      const res = await api.setChiefToken({ token, currentToken });
      state.policy = { ...state.policy, chiefTokenConfigured: res.configured };
      render();
      const n = document.getElementById("chief-notice");
      if (n) n.textContent = res.configured ? "Credencial del auditor jefe configurada." : "Credencial retirada.";
    } catch (error) {
      const n = document.getElementById("chief-notice");
      if (n) n.textContent = error.message || "No se pudo guardar la credencial.";
    }
  }

  async function handleClick(event) {
    const button = event.target.closest("[data-module],[data-live]");
    if (!button) return;
    event.preventDefault();
    if (button.dataset.module || button.dataset.live === "navigate") { state.module = button.dataset.module || button.dataset.target; if (state.module === "alertas") return refreshAlerts(); }
    else if (button.dataset.live === "select") { state.selected = button.dataset.id; state.module = "autorizacion"; }
    else if (button.dataset.live === "refresh") return refresh();
    else if (button.dataset.live === "save-rules") return saveRules();
    else if (button.dataset.live === "save-alert-indicators") return saveAlertIndicators();
    else if (button.dataset.live === "save-chief-token") return saveChiefToken(false);
    else if (button.dataset.live === "clear-chief-token") return saveChiefToken(true);
    else if (button.dataset.live === "edit-dictionary") { state.editingDictionary = { id: button.dataset.id, name: button.dataset.name }; render(); document.getElementById("dict-text")?.focus(); return; }
    else if (button.dataset.live === "cancel-edit-dictionary") { state.editingDictionary = null; return render(); }
    else if (button.dataset.live === "remove-dictionary") {
      if (state.editingDictionary?.id === button.dataset.id) state.editingDictionary = null;
      try { await api.removeDictionary(button.dataset.id); state.dictionaries = (state.dictionaries || []).filter(d => d.id !== button.dataset.id); }
      catch (error) { state.error = error.message; }
      return render();
    }
    else if (button.dataset.live === "refresh-alerts") return refreshAlerts();
    else if (button.dataset.live === "open-audit") state.openAudit = button.dataset.id;
    else if (button.dataset.live === "close-audit") state.openAudit = null;
    else if (button.dataset.live === "download-report") { const audit = state.audits.find(item => item.id === button.dataset.id); if (audit) await downloadReport(audit); return; }
    else if (button.dataset.live === "print-report") { const audit = state.audits.find(item => item.id === button.dataset.id); if (audit) await printExecutiveReport(audit); return; }
    else if (button.dataset.live === "lab-executive") return openLabExecutive();
    else if (button.dataset.live === "close-executive") { document.getElementById("modal-root").querySelector("dialog")?.close(); return; }
    else if (button.dataset.live === "print-executive") { window.print(); return; }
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
    if (event.target.id === "live-permission-link") {
      event.preventDefault();
      const assetId = state.selected;
      const authorizationId = document.getElementById("live-permission-id").value.trim();
      state.permissions.delete(assetId);
      try {
        const permission = await api.validateAuthorization({ assetId, authorizationId });
        state.permissions.set(assetId, permission);
        state.module = "evaluacion";
        document.getElementById("notice").textContent = "Permiso del jefe confirmado por el backend.";
      } catch (error) { document.getElementById("notice").textContent = error.message; }
      return render();
    }
    if (event.target.id === "live-dictionary") {
      event.preventDefault();
      const name = document.getElementById("dict-name").value.trim();
      const text = document.getElementById("dict-text").value;
      const notice = document.getElementById("dict-notice");
      if (!name || !text.trim()) return;
      const editing = state.editingDictionary || null;
      try {
        const dictionary = await api.createDictionary(name, text);
        state.dictionaries = [dictionary, ...(state.dictionaries || [])];
        if (editing) {
          try { await api.removeDictionary(editing.id); } catch (ignored) { /* el nuevo ya quedó registrado */ }
          state.dictionaries = state.dictionaries.filter(item => item.id !== editing.id);
          state.editingDictionary = null;
        }
        render();
        const confirmation = document.getElementById("dict-notice");
        if (confirmation) confirmation.textContent = editing ? `Diccionario corregido: ${dictionary.entryCount} entradas.` : `Diccionario cargado: ${dictionary.entryCount} entradas.`;
      } catch (error) {
        if (notice) notice.textContent = error.message || "No se pudo cargar el diccionario.";
      }
      return;
    }
    if (event.target.id !== "live-authorization") return;
    event.preventDefault();
    const actorName = document.getElementById("live-actor").value.trim();
    const reason = document.getElementById("live-reason").value.trim();
    const validForMinutes = Number(document.getElementById("live-minutes").value);
    if (!actorName || !reason || !Number.isInteger(validForMinutes) || validForMinutes < 1 || validForMinutes > 1440) return;
    const assetId = state.selected;
    try {
      const permission = await api.authorize({ assetId, actorName, validForMinutes, reason, confirmed: document.getElementById("live-consent").checked });
      if (permission.assetId !== assetId || !permission.id) throw new Error("La respuesta de autorización no corresponde al radio seleccionado.");
      state.permissions.set(assetId, permission);
      state.authorizations = [permission, ...(state.authorizations || [])];
      state.module = "evaluacion";
      document.getElementById("notice").textContent = "Permiso registrado; el backend verificará su vigencia al evaluar.";
    } catch (error) { document.getElementById("notice").textContent = error.message; }
    render();
  }
  function start() {
    document.getElementById("flow-select").closest(".flow-control").hidden = true;
    document.getElementById("reset-data").hidden = true;
    document.querySelector('[data-module="resultados"]')?.remove?.();
    if (window.matchMedia?.("(max-width: 900px)").matches) {
      document.querySelector(".shell").classList.add("panel-hidden");
      document.getElementById("toggle-sidebar").setAttribute("aria-expanded", "false");
      document.getElementById("toggle-sidebar").setAttribute("aria-label", "Mostrar panel");
    }
    document.addEventListener("click", handleClick);
    document.addEventListener("submit", handleSubmit);
    document.addEventListener("change", event => { if (event.target.id === "live-asset") { state.selected = event.target.value; render(); } });
    const toggle = document.getElementById("toggle-sidebar");
    toggle.addEventListener("click", () => { const hidden = document.querySelector(".shell").classList.toggle("panel-hidden"); const label = hidden ? "Mostrar panel" : "Ocultar panel"; toggle.setAttribute("aria-expanded", String(!hidden)); toggle.setAttribute("aria-label", label); toggle.title = label; });
    refresh();
  }
  window.WifiAuditLive = { start };
})();
