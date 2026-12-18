const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "..", "api.js"), "utf8");
const response = (status, body) => ({ ok: status < 400, status, json: async () => body });

function adapter(location, fetch) {
  const window = { location, WifiAuditData: { networks: [{ id: "demo" }] } };
  vm.runInNewContext(source, { window, fetch, structuredClone });
  return window.WifiAuditApi;
}

(async () => {
  const calls = [];
  let next = [response(200, { items: [{ assetId: "lab-01", ssid: "Red sintética" }] }),
    response(201, { id: "perm-01", assetId: "lab-01", scope: "configurationAssessment" }),
    response(201, { id: "audit-01", assetId: "lab-01", status: "completed", result: { level: "review", recommendations: [], limitations: [] } }),
    response(200, { items: [{ id: "audit-01", assetId: "lab-01", result: { recommendations: [], limitations: [] } }] })];
  const api = adapter({ hostname: "127.0.0.1", port: "8765", protocol: "http:" }, async (url, options) => {
    calls.push({ url, options });
    return next.shift();
  });
  assert.equal(api.mode, "local");
  assert.equal((await api.listInventory()).items[0].assetId, "lab-01");
  const permission = await api.authorize({ assetId: "lab-01", actorName: "Operador", confirmed: true, validForMinutes: 60 });
  assert.equal(permission.id, "perm-01");
  await api.evaluate({ assetId: "lab-01", authorizationId: permission.id });
  assert.equal((await api.listAudits())[0].id, "audit-01");
  assert.deepEqual(calls.map(call => call.url), [
    "/api/v1/networks?limit=100&offset=0", "/api/v1/authorizations",
    "/api/v1/audits", "/api/v1/audits?limit=100&offset=0"
  ]);
  assert.deepEqual(JSON.parse(calls[1].options.body), {
    assetId: "lab-01", actorName: "Operador", confirmed: true,
    scope: "configurationAssessment", validForMinutes: 60, reason: ""
  });
  assert.deepEqual(JSON.parse(calls[2].options.body), {
    assetId: "lab-01", authorizationId: "perm-01", operation: "configurationAssessment"
  });
  assert(!calls.some(call => JSON.stringify(call).includes("Bearer")), "El navegador no debe manejar el token");

  const denied = adapter({ hostname: "localhost", port: "8765", protocol: "http:" },
    async () => response(403, { error: { code: "authorization_invalid", message: "Permiso vencido." } }));
  await assert.rejects(denied.evaluate({ assetId: "lab-01", authorizationId: "perm-01" }),
    error => error.status === 403 && error.code === "authorization_invalid" && error.message === "Permiso vencido.");
  const malformed = adapter({ hostname: "localhost", port: "8765", protocol: "http:" },
    async () => response(200, { items: null }));
  await assert.rejects(malformed.listInventory(), error => error.code === "invalid_response");
  const offsets = [];
  const paginated = adapter({ hostname: "localhost", port: "8765", protocol: "http:" }, async url => {
    offsets.push(url);
    return response(200, { items: offsets.length === 1 ? Array.from({ length: 100 }, (_, index) => ({ assetId: `lab-${index}`, ssid: "sintética" })) : [{ assetId: "lab-100", ssid: "sintética" }] });
  });
  assert.equal((await paginated.listInventory()).items.length, 101);
  assert.equal(offsets[1], "/api/v1/networks?limit=100&offset=100");
  for (const broken of [null, {}, { items: [null] }, { items: [{ assetId: "lab" }] }]) {
    const invalid = adapter({ hostname: "localhost", port: "8765", protocol: "http:" }, async () => response(200, broken));
    await assert.rejects(invalid.listInventory(), error => error.code === "invalid_response");
  }
  const badAudits = adapter({ hostname: "localhost", port: "8765", protocol: "http:" }, async () => response(200, { items: [{ id: "audit", assetId: "lab", result: { recommendations: "incorrecto" } }] }));
  await assert.rejects(badAudits.listAudits(), error => error.code === "invalid_response");
  const disconnected = adapter({ hostname: "localhost", port: "8765", protocol: "http:" }, async () => { throw new Error("sin red"); });
  await assert.rejects(disconnected.listInventory(), error => error.code === "service_unavailable");
  const nullError = adapter({ hostname: "localhost", port: "8765", protocol: "http:" }, async () => response(503, null));
  await assert.rejects(nullError.listInventory(), error => error.status === 503 && error.code === "request_failed");
  const wrongPermission = adapter({ hostname: "localhost", port: "8765", protocol: "http:" }, async () => response(201, { id: "p", assetId: "otra", scope: "configurationAssessment" }));
  await assert.rejects(wrongPermission.authorize({ assetId: "lab", confirmed: true }), error => error.code === "invalid_response");
  const wrongAudit = adapter({ hostname: "localhost", port: "8765", protocol: "http:" }, async () => response(201, { id: "a", assetId: "otra", status: "completed", result: { recommendations: [], limitations: [] } }));
  await assert.rejects(wrongAudit.evaluate({ assetId: "lab", authorizationId: "p" }), error => error.code === "invalid_response");
  const demo = adapter({ hostname: "ciber-five.vercel.app", port: "", protocol: "https:" },
    async () => { throw new Error("No debe consultar el backend"); });
  assert.equal(demo.mode, "simulada");
  assert.equal((await demo.listInventory()).simulated, true);
  console.log("OK: contrato 0.2, permisos, auditoría, errores y separación de demostración.");
})().catch(error => { console.error(error); process.exitCode = 1; });
