const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "..", "live.js"), "utf8");
const elements = new Map();
const listeners = {};
function element(id) {
  if (!elements.has(id)) elements.set(id, {
    textContent: "", innerHTML: "", value: "", checked: false, hidden: false,
    querySelector() { return { addEventListener() {}, showModal() {} }; },
    classList: { toggle() {} }, closest() { return element("flow-wrapper"); }, addEventListener() {}
  });
  return elements.get(id);
}
const document = {
  getElementById: element,
  createElement() { return { click() { downloadedName = this.download; } }; },
  querySelectorAll: () => [],
  querySelector: () => element("shell"),
  addEventListener(name, handler) { listeners[name] = handler; }
};
let fail = false;
let permissionCalls = 0;
let deferredAuthorization = false;
let finishAuthorization;
const api = {
  async listInventory() {
    if (fail) throw new Error("Backend desconectado");
    return { items: [{ assetId: "lab-01", ssid: "Red sintética", wifiStandard: "802.11ax", securityProtocol: "WPA2", cipher: "CCMP", authentication: "PSK", channel: 6, signalPercent: 74, signalDbm: null, source: "synthetic", observedAt: "2026-11-19T15:00:00Z", createdAt: "2026-11-19T15:00:01Z" }, { assetId: "lab-02", ssid: "Otra red sintética" }] };
  },
  async listAudits() { return [{ id: "audit-02", assetId: "lab-02", authorizationId: "perm-secreto", networkSnapshot: { ssid: "Red privada ejemplo" }, operation: "configurationAssessment", status: "completed", startedAt: "2026-11-19T15:00:00Z", finishedAt: "2026-11-19T15:00:02Z", durationMs: 2000, result: { level: "unknown", ruleId: "U02", rulesVersion: "2.0.0", explanation: "Segunda evaluación de Red privada ejemplo en 192.0.2.10 y AA:BB:CC:DD:EE:FF", recommendations: ["Revisar token=valorEjemplo y correo persona@example.invalid"], limitations: ["Sin evidencia para lab-02 ni perm-secreto"] } }]; },
  async authorize() { permissionCalls++; if (deferredAuthorization) return new Promise(resolve => { finishAuthorization = resolve; }); return { id: "perm-01", assetId: "lab-01", expiresAt: "2026-11-20T15:00:00Z" }; },
  async evaluate() { return { id: "audit-01", assetId: "lab-01", operation: "configurationAssessment", status: "completed", startedAt: "2026-11-19T14:00:00Z", finishedAt: "2026-11-19T14:00:01Z", durationMs: 1000, result: { level: "review", explanation: "Datos insuficientes para aprobar.", ruleId: "R04", rulesVersion: "2.0.0", recommendations: ["Verificar PMF"], limitations: ["Sin captura"] } }; }
};
const window = { WifiAuditApi: api };
let downloaded = null;
let downloadedName = null;
class TestBlob { constructor(parts) { downloaded = parts.join(""); } }
const URL = { createObjectURL() { return "blob:test"; }, revokeObjectURL() {} };
vm.runInNewContext(source, { window, document, Date, Blob: TestBlob, URL, setTimeout, TextEncoder, Uint8Array, crypto: require("node:crypto").webcrypto });
const tick = () => new Promise(resolve => setImmediate(resolve));
const click = (live, extra = {}) => listeners.click({ preventDefault() {}, target: { closest: () => ({ dataset: { live, ...extra } }) } });

(async () => {
  window.WifiAuditLive.start();
  await tick();
  assert(element("view").innerHTML.includes("Red sintética"));
  assert(element("view").innerHTML.includes("74 %"));
  assert(element("view").innerHTML.includes("Guardado"));
  assert(element("view").innerHTML.includes("WPA2 / CCMP / PSK"));
  assert(!element("view").innerHTML.includes("Autorizada"));

  await click("navigate", { target: "autorizacion" });
  element("live-actor").value = "Operador";
  element("live-reason").value = "Motivo de prueba";
  element("live-minutes").value = "60";
  element("live-consent").checked = true;
  await listeners.submit({ target: { id: "live-authorization" }, preventDefault() {} });
  assert.equal(permissionCalls, 1);
  assert(element("view").innerHTML.includes("Evaluar con permiso registrado"));
  await click("evaluate");
  assert(element("view").innerHTML.includes("Datos insuficientes para aprobar."));
  assert(element("view").innerHTML.includes("Sin captura"));
  await click("download-report", { id: "audit-01" });
  assert(downloaded.includes("Datos insuficientes para aprobar."));
  const firstReport = downloaded;
  const firstName = downloadedName;
  assert.match(firstName, /^wifiaudit-auditlog-[0-9a-f]{64}\.log$/);
  const hash = value => require("node:crypto").createHash("sha256").update(value).digest("hex");
  assert(firstName.includes(hash("audit-01")) && firstReport.includes(hash("lab-01")));
  const logLines = firstReport.trim().split("\n").map(line => JSON.parse(line));
  assert(logLines[0].type === "meta" && logLines[0].standard === "NIST SP 800-53 AU-3", "Falta la cabecera del log");
  const events = logLines.map(record => record.event);
  for (const event of ["audit.started", "assessment.evaluated", "audit.finished"]) assert(events.includes(event), `Falta el evento ${event}`);
  const evaluated = logLines.find(record => record.event === "assessment.evaluated");
  assert(evaluated.rule === "R04" && evaluated.finding.includes("Datos insuficientes para aprobar."), "El evento de evaluación no tiene regla ni hallazgo");
  assert(logLines.some(record => record.scope === "configurationAssessment"));
  assert(!downloaded.includes("lab-01") && !downloaded.includes("Red sintética"));
  await click("print-report", { id: "audit-02" });
  let printedHtml = element("modal-root").innerHTML;
  assert(printedHtml.includes("Informe ejecutivo") && printedHtml.includes("Segunda evaluación"));
  assert(!printedHtml.includes("Red privada ejemplo") && !printedHtml.includes("perm-secreto"));
  assert(printedHtml.includes("<span>Completada</span>") && !printedHtml.includes("<span>completed</span>"), "El estado del informe debe mostrarse en español");
  element("modal-root").innerHTML = "";
  await click("print-report", { id: "inexistente" });
  assert.equal(element("modal-root").innerHTML, "", "No generar PDF de una auditoría inexistente");
  downloaded = null;
  await click("download-report", { id: "audit-02" });
  assert.notEqual(downloadedName, firstName, "Cada auditoría debe tener archivo distinto");
  assert(downloadedName.includes(hash("audit-02")) && downloaded.includes(hash("lab-02")));
  const secondLines = downloaded.trim().split("\n").map(line => JSON.parse(line));
  assert(secondLines[0].rulesVersion === "2.0.0" && secondLines.find(record => record.event === "assessment.evaluated").rule === "U02" && secondLines.find(record => record.event === "audit.finished").durationMs === 2000);
  assert.notEqual(secondLines[0].auditRef, logLines[0].auditRef, "La referencia de auditoría debe diferir entre informes");
  assert(downloaded.includes("Segunda evaluación") && !downloaded.includes("Datos insuficientes para aprobar."), "El informe debe corresponder a la auditoría elegida");
  for (const secret of ["Red privada ejemplo", "192.0.2.10", "AA:BB:CC:DD:EE:FF", "valorEjemplo", "persona@example.invalid", "lab-02", "perm-secreto"]) assert(!downloaded.includes(secret), `Se filtró ${secret}`);
  downloaded = null;
  await click("download-report", { id: "inexistente" });
  assert.equal(downloaded, null, "Una auditoría inexistente no debe descargar otro informe");

  await click("navigate", { target: "autorizacion" });
  deferredAuthorization = true;
  const pending = listeners.submit({ target: { id: "live-authorization" }, preventDefault() {} });
  listeners.change({ target: { id: "live-asset", value: "lab-02" } });
  finishAuthorization({ id: "perm-02", assetId: "lab-01", expiresAt: "2026-11-20T15:00:00Z" });
  await pending;
  assert(element("view").innerHTML.includes("Registra primero el permiso"), "Un permiso de otra red no debe habilitar la evaluación");

  api.policyStatus = async () => ({ chiefApprovalRequired: true, organization: "Laboratorio", rulesVersion: "2.0.0" });
  api.validateAuthorization = async ({ assetId, authorizationId }) => {
    assert.equal(assetId, "lab-02");
    assert.equal(authorizationId, "perm-jefe-02");
    return { id: authorizationId, assetId, expiresAt: "2026-11-20T15:00:00Z" };
  };
  await click("refresh");
  await click("navigate", { target: "autorizacion" });
  element("live-permission-id").value = "perm-jefe-02";
  await listeners.submit({ target: { id: "live-permission-link" }, preventDefault() {} });
  const expiration = new Date("2026-11-20T15:00:00Z").toLocaleString("es-PE");
  for (const module of ["evaluacion", "autorizacion"]) {
    await click("navigate", { target: module });
    const view = element("view").innerHTML;
    assert(view.includes("<code>perm-jefe-02</code>"));
    assert(view.includes("Vigente hasta") && view.includes(expiration));
    assert(!view.includes('id="live-actor"') && !view.includes('type="password"'));
  }

  fail = true;
  await click("refresh");
  assert(element("view").innerHTML.includes("Backend desconectado"));
  assert(!element("view").innerHTML.includes("Red sintética"), "No mostrar datos antiguos tras error");
  assert.equal(element("integration-badge").textContent, "API SIN CONEXIÓN");
  console.log("OK: inventario real, permiso, evaluación y error sin datos antiguos.");
})().catch(error => { console.error(error); process.exitCode = 1; });
