(() => {
  const query = new URLSearchParams(window.location.search);
  const configuredBase = query.get("apiBase") || window.localStorage.getItem("wifiaudit-api-base") || "";
  const apiBase = configuredBase.replace(/\/$/, "");
  const clone = value => JSON.parse(JSON.stringify(value));

  function apiError(code, message, status = 0) {
    return Object.assign(new Error(message), { code, status });
  }

  async function request(path, options = {}) {
    let response;
    try {
      response = await fetch(`${apiBase}${path}`, {
        headers: { "Content-Type": "application/json", ...(options.headers || {}) },
        ...options
      });
    } catch {
      throw apiError("SERVICE_UNAVAILABLE", "No se pudo consultar el servicio. Intenta nuevamente.", 0);
    }
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw apiError(body.code || "REQUEST_FAILED", body.message || "No se pudo completar la solicitud.", response.status);
    }
    return body;
  }

  const mockNetworks = () => clone(window.WifiAuditData.networks || []);

  window.WifiAuditApi = {
    mode: apiBase ? "remota" : "simulada",
    baseUrl: apiBase,
    async listInventory() {
      if (!apiBase) {
        return {
          items: mockNetworks(),
          meta: { source: window.WifiAuditData.captureSource || "Datos de demostración", simulated: true }
        };
      }
      const payload = await request("/v1/inventory");
      if (!Array.isArray(payload.items)) {
        throw apiError("INVALID_RESPONSE", "El servicio devolvió un inventario con formato no válido.");
      }
      return payload;
    },
    async authorize({ networkId, confirmed }) {
      if (!confirmed) {
        throw apiError("AUTH_CONFIRMATION_REQUIRED", "Debes confirmar propiedad y permiso para esta red.", 422);
      }
      if (!apiBase) {
        return { networkId, status: "Autorizada", message: "Autorización registrada en el entorno de demostración." };
      }
      return request("/v1/authorizations", {
        method: "POST",
        body: JSON.stringify({ networkId, confirmed: true })
      });
    }
  };
})();
