(() => {
  const examples = [
    {assetId:"lab-radio-01",radioRef:"radio-012345abcdef",observedAt:"2026-11-23T15:30:00Z",level:"review",score:40,indicators:["Diferencia de canal observada"],explanation:"Se detectó una diferencia que requiere revisión.",limitations:["Los metadatos no confirman suplantación.","Captura física pendiente de validación."]},
    {assetId:"lab-radio-02",radioRef:"radio-abcdef123456",observedAt:"2026-11-23T15:45:00Z",level:"suspicious",score:75,indicators:["Configuración distinta a la línea base", "Radio no reconocido en el ejemplo"],explanation:"Se observaron varios indicios que requieren revisión humana.",limitations:["Los datos son sintéticos y no prueban un incidente.","Captura física pendiente de validación."]}
  ];
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  function renderAlert(a) { return `<article class="card"><div class="meta"><span class="badge">${a.level === "review" ? "Revisión" : "Sospechosa"} · ${esc(a.level)}</span><strong>Puntaje: ${esc(a.score)} / 100</strong></div><h2>Radio ${esc(a.radioRef)}</h2><p class="muted">assetId: ${esc(a.assetId)} · Fecha observada: ${esc(new Date(a.observedAt).toLocaleString("es-PE"))}</p><h3>Indicadores</h3><ul>${a.indicators.map(x=>`<li>${esc(x)}</li>`).join("")}</ul><h3>Explicación</h3><p>${esc(a.explanation)}</p><h3>Limitaciones</h3><ul>${a.limitations.map(x=>`<li>${esc(x)}</li>`).join("")}</ul></article>`; }
  function render(scenario, filter) {
    if(scenario === "loading") return '<p role="status">Consultando alertas… (simulación)</p>';
    if(scenario === "error") return '<div class="error" role="alert"><strong>No se pudieron consultar las alertas.</strong><p>Error de API simulado; intenta nuevamente cuando el servicio esté disponible.</p></div>';
    const rows = scenario === "empty" ? [] : examples.filter(x=>x.assetId.toLowerCase().includes(filter.trim().toLowerCase()));
    return rows.length ? rows.map(renderAlert).join("") : '<div class="blank"><h2>Sin alertas</h2><p>No hay alertas para el filtro seleccionado en esta demostración.</p></div>';
  }
  if (typeof module !== "undefined") module.exports = {render};
  if (typeof document !== "undefined") { const filter=document.getElementById("asset-filter"), scenario=document.getElementById("scenario"), output=document.getElementById("alerts"); const update=()=>output.innerHTML=render(scenario.value,filter.value); filter.addEventListener("input",update); scenario.addEventListener("change",update); update(); }
})();
