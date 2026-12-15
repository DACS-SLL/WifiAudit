(() => {
  // El servidor local entrega la interfaz y añade el token al reenviar /api/v1.
  // file:// y páginas públicas permanecen en modo demostración.
  const local = ["127.0.0.1", "localhost"].includes(window.location.hostname)
    && window.location.port === "8765" && window.location.protocol === "http:";

  function apiError(code, message, status = 0) {
    return Object.assign(new Error(message), { code, status });
  }

  async function request(path, options = {}) {
    let response;
    try {
      response = await fetch(`/api/v1${path}`, {
        ...options,
        headers: { "Accept": "application/json", ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.headers || {}) },
        cache: "no-store"
      });
    } catch {
      throw apiError("service_unavailable", "No se pudo consultar el backend local.");
    }
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw apiError(body?.error?.code || "request_failed", body?.error?.message || "No se pudo completar la solicitud.", response.status);
    }
    return body;
  }

  function page(payload, resource) {
    if (!Array.isArray(payload?.items)) throw apiError("invalid_response", "La API devolvió una lista con formato no válido.");
    if (payload.items.some(item => !item || typeof item !== "object" || (resource === "networks" ? typeof item.assetId !== "string" || typeof item.ssid !== "string" : typeof item.id !== "string" || typeof item.assetId !== "string" || !item.result || typeof item.result !== "object" || !Array.isArray(item.result.recommendations) || !Array.isArray(item.result.limitations)))) throw apiError("invalid_response", "La API devolvió registros con formato no válido.");
    return payload.items;
  }

  async function allPages(resource) {
    const items = [];
    for (let offset = 0; offset < 10000; offset += 100) {
      const chunk = page(await request(`/${resource}?limit=100&offset=${offset}`), resource);
      items.push(...chunk);
      if (chunk.length < 100) return items;
    }
    throw apiError("result_limit", "La lista supera el límite de lectura; revisa la paginación.");
  }

  async function listAlerts(assetId = "") {
    if (!local) throw apiError("demo_only", "Las alertas reales requieren la API local.");
    const items = [];
    for (let offset = 0; offset < 10000; offset += 100) {
      const query = `limit=100&offset=${offset}${assetId ? `&assetId=${encodeURIComponent(assetId)}` : ""}`;
      const payload = await request(`/alerts?${query}`);
      if (!Array.isArray(payload?.items) || payload.items.some(a => !a || typeof a.assetId !== "string" || typeof a.radioRef !== "string" || !["review", "suspicious"].includes(a.level) || !Number.isFinite(a.score) || typeof a.observedAt !== "string" || typeof a.explanation !== "string" || !Array.isArray(a.indicators) || !a.indicators.every(x => typeof x === "string") || !Array.isArray(a.limitations) || !a.limitations.every(x => typeof x === "string"))) throw apiError("invalid_response", "La API devolvió alertas con formato no válido.");
      items.push(...payload.items);
      if (payload.items.length < 100) return items;
    }
    throw apiError("result_limit", "La lista de alertas supera el límite de lectura.");
  }

  window.WifiAuditApi = {
    listAlerts,
    mode: local ? "local" : "simulada",
    async policyStatus() {
      if (!local) return { mode: "demonstration", chiefApprovalRequired: false, organization: null, rulesVersion: "demo" };
      return request("/policy/status");
    },
    async getPolicyRules() {
      if (!local) throw apiError("demo_only", "El editor de reglas requiere la API local.");
      return request("/policy/rules");
    },
    async savePolicyRules(payload) {
      if (!local) throw apiError("demo_only", "El editor de reglas requiere la API local.");
      return request("/policy/rules", { method: "PUT", body: JSON.stringify(payload) });
    },
    async listAuthorizations(assetId = "") {
      if (!local) return [];
      const query = assetId ? `?assetId=${encodeURIComponent(assetId)}` : "";
      const payload = await request(`/authorizations${query}`);
      return Array.isArray(payload?.items) ? payload.items : [];
    },
    async getAlertIndicators() {
      if (!local) return null;
      return request("/policy/alert-indicators");
    },
    async saveAlertIndicators(payload) {
      if (!local) throw apiError("demo_only", "El catálogo de alertas requiere la API local.");
      return request("/policy/alert-indicators", { method: "PUT", body: JSON.stringify(payload) });
    },
    async listDictionaries() {
      if (!local) return [];
      const payload = await request("/dictionaries");
      return Array.isArray(payload?.items) ? payload.items : [];
    },
    async createDictionary(name, text) {
      if (!local) throw apiError("demo_only", "Los diccionarios requieren la API local.");
      return request(`/dictionaries?name=${encodeURIComponent(name)}`, {
        method: "POST", body: text, headers: { "Content-Type": "text/plain; charset=utf-8" },
      });
    },
    async removeDictionary(id) {
      if (!local) throw apiError("demo_only", "Los diccionarios requieren la API local.");
      return request(`/dictionaries/${encodeURIComponent(id)}`, { method: "DELETE" });
    },
    async listJobs(assetId = "") {
      if (!local) return [];
      const query = assetId ? `?assetId=${encodeURIComponent(assetId)}` : "";
      const payload = await request(`/jobs${query}`);
      return Array.isArray(payload?.items) ? payload.items : [];
    },
    async chiefTokenStatus() {
      if (!local) return { configured: false, managedExternally: false };
      return request("/policy/chief-token");
    },
    async setChiefToken(payload) {
      if (!local) throw apiError("demo_only", "La credencial del auditor jefe requiere la API local.");
      return request("/policy/chief-token", { method: "PUT", body: JSON.stringify(payload) });
    },
    async validateAuthorization({ assetId, authorizationId, scope = "configurationAssessment" }) {
      if (!local) throw apiError("demo_only", "La validación requiere la API local.");
      const permission = await request(`/authorizations/${encodeURIComponent(authorizationId)}/validity?assetId=${encodeURIComponent(assetId)}&scope=${encodeURIComponent(scope)}`);
      if (permission.id !== authorizationId || permission.assetId !== assetId || permission.scope !== scope) throw apiError("invalid_response", "El permiso no corresponde a este radio y alcance.");
      return permission;
    },
    async listInventory() {
      if (!local) return { items: structuredClone(window.WifiAuditData.networks), simulated: true };
      return { items: await allPages("networks") };
    },
    async authorize({ assetId, networkId, actorName, confirmed, validForMinutes = 60, reason = "" }) {
      if (!confirmed) {
        throw apiError("confirmation_required", "Debes confirmar propiedad y permiso para este radio.", 422);
      }
      if (!local) return { assetId: assetId || networkId, status: "Autorizada", message: "Permiso simulado para la demostración.", simulated: true };
      const permission = await request("/authorizations", {
        method: "POST",
        body: JSON.stringify({ assetId, actorName, confirmed: true, scope: "configurationAssessment", validForMinutes, reason })
      });
      if (!permission || typeof permission.id !== "string" || permission.assetId !== assetId || permission.scope !== "configurationAssessment") throw apiError("invalid_response", "La API devolvió una autorización inválida.");
      return permission;
    },
    async evaluate({ assetId, authorizationId }) {
      if (!local) throw apiError("demo_only", "La evaluación real requiere el backend local.");
      const audit = await request("/audits", {
        method: "POST",
        body: JSON.stringify({ assetId, authorizationId, operation: "configurationAssessment" })
      });
      page({items:[audit]}, "audits");
      if (audit.assetId !== assetId || audit.status !== "completed") throw apiError("invalid_response", "La API devolvió una auditoría inválida.");
      return audit;
    },
    async listAudits() {
      if (!local) return [];
      return allPages("audits");
    }
  };
})();
