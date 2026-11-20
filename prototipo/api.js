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
        headers: { "Accept": "application/json", ...(options.body ? { "Content-Type": "application/json" } : {}) },
        cache: "no-store"
      });
    } catch {
      throw apiError("service_unavailable", "No se pudo consultar el backend local.");
    }
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw apiError(body.error?.code || "request_failed", body.error?.message || "No se pudo completar la solicitud.", response.status);
    }
    return body;
  }

  function page(payload) {
    if (!Array.isArray(payload?.items)) throw apiError("invalid_response", "La API devolvió una lista con formato no válido.");
    return payload.items;
  }

  window.WifiAuditApi = {
    mode: local ? "local" : "simulada",
    async listInventory() {
      if (!local) return { items: structuredClone(window.WifiAuditData.networks), simulated: true };
      return { items: page(await request("/networks?limit=100&offset=0")) };
    },
    async authorize({ assetId, networkId, actorName, confirmed, validForMinutes = 60 }) {
      if (!confirmed) {
        throw apiError("confirmation_required", "Debes confirmar propiedad y permiso para este radio.", 422);
      }
      if (!local) return { assetId: assetId || networkId, status: "Autorizada", message: "Permiso simulado para la demostración.", simulated: true };
      return request("/authorizations", {
        method: "POST",
        body: JSON.stringify({ assetId, actorName, confirmed: true, scope: "configurationAssessment", validForMinutes })
      });
    },
    async evaluate({ assetId, authorizationId }) {
      if (!local) throw apiError("demo_only", "La evaluación real requiere el backend local.");
      return request("/audits", {
        method: "POST",
        body: JSON.stringify({ assetId, authorizationId, operation: "configurationAssessment" })
      });
    },
    async listAudits() {
      if (!local) return [];
      return page(await request("/audits?limit=100&offset=0"));
    }
  };
})();
