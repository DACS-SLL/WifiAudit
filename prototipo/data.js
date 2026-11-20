const fallbackNetworks = [
  { id:"lab-01", name:"Laboratorio-A", channel:"6", signal:"−58 dBm", protocol:"WPA2", cipher:"CCMP", access:"Pendiente", note:"Configuración observada en datos de laboratorio." },
  { id:"lab-02", name:"Laboratorio-A", channel:"11", signal:"−71 dBm", protocol:"Desconocido", cipher:"Desconocido", access:"Pendiente", note:"Faltan datos para clasificar esta red." },
  { id:"lab-03", name:"Laboratorio-Invitados", channel:"1", signal:"−65 dBm", protocol:"WPA3", cipher:"CCMP", authentication:"SAE", access:"Pendiente", note:"Requiere revisión de resultados reales." }
];

const localNetworks = window.WifiAuditCapture?.networks || [];

window.WifiAuditData = {
  networks: localNetworks.length ? [...localNetworks, ...fallbackNetworks] : fallbackNetworks,
  captureSource: window.WifiAuditCapture?.source || "Datos de demostración",
  alerts: [
    { id:"ALT-01", network:"Laboratorio-A", reason:"Identificador no registrado para el mismo nombre de red.", confidence:"Revisar", status:"Pendiente" },
    { id:"ALT-02", network:"Laboratorio-Invitados", reason:"Sin diferencias relevantes frente al inventario autorizado.", confidence:"Baja", status:"Revisada" }
  ],
  dictionaries: [
    { id:"DIC-01", name:"diccionario-laboratorio-demo", status:"Validado", allowed:"Datos de prueba permitidos" },
    { id:"DIC-02", name:"diccionario-compatibilidad", status:"Pendiente de validar", allowed:"Pendiente de aprobación del responsable" }
  ]
};
