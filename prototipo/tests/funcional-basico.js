const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const read = file => fs.readFileSync(path.join(root, file), "utf8");
const assert = (condition, message) => { if (!condition) throw new Error(message); };

const html = read("index.html");
const app = read("app.js");
const data = read("data.js");
const css = read("styles.css") + read("overrides.css") + read("ui.css");

// Carga básica: archivos requeridos y referencias correctas.
["styles.css", "overrides.css", "ui.css", "captura-local.js", "data.js", "api.js", "live.js", "app.js"].forEach(file => {
  assert(html.includes(`"${file}"`), `index.html no carga ${file}`);
  assert(fs.existsSync(path.join(root, file)), `Falta ${file}`);
});

// Navegación: todos los módulos mostrados en el menú tienen página asociada.
const modules = [...html.matchAll(/data-module="([^"]+)"/g)].map(match => match[1]);
const expectedModules = ["dashboard", "inventario", "autorizacion", "evaluacion", "prueba", "diccionarios", "resultados", "alertas", "auditorias"];
expectedModules.forEach(module => {
  assert(modules.includes(module), `Falta el botón del módulo ${module}`);
  assert(app.includes(`function ${module}()`), `Falta la vista del módulo ${module}`);
});

// Acciones: cada botón generado tiene una implementación en el controlador.
const actions = [...app.matchAll(/data-action="([^"]+)"/g)].map(match => match[1]).filter(action => !action.includes("${"));
const uniqueActions = [...new Set(actions)];
uniqueActions.forEach(action => {
  assert(app.includes(`action === "${action}"`), `La acción ${action} no tiene controlador`);
});
assert(app.includes('action === "open-test"'), "La acción para abrir una prueba autorizada no tiene controlador");

// Controles globales.
assert(html.includes('id="toggle-sidebar"'), "Falta el botón para ocultar el panel");
assert(app.includes("classList.toggle(\"panel-hidden\")"), "El botón de panel no cambia el diseño");
assert(css.includes(".shell.panel-hidden"), "No existe el estilo del panel oculto");
assert(html.includes('id="reset-data"'), "Falta el botón para restablecer datos");

// Conexiones entre módulos y escenarios precargados.
assert(app.includes('state.module = "prueba"'), "La autorización no conduce a la prueba controlada");
assert(app.includes('AUD001') && app.includes('AUD002') && app.includes('AUD003') && app.includes('nextAuditId'), "Faltan IDs secuenciales o escenarios precargados en el historial");
assert(app.includes('status:"Completada"') && app.includes('status:"Cancelada"') && app.includes('status:"Fallida"'), "Faltan estados alternativos precargados");
assert(data.includes('window.WifiAuditCapture'), "No está preparada la carga de datos locales anonimizados");
assert(fs.existsSync(path.join(root, "captura-local.js")), "Falta el archivo de datos locales anonimizados");

// Operaciones solicitadas en las tablas y los informes.
assert(html.includes('id="flow-select"'), "Falta el selector de flujos");
assert(html.includes('id="modal-root"'), "Falta el contenedor de modales");
assert(app.includes('function paginate('), "Falta la paginación");
assert(app.includes('function inventoryRow('), "Falta la tabla de inventario conectada");
assert(app.includes('data-form="${isNetwork ? "network" : "dictionary"}"') && app.includes('form.dataset.form === "network"'), "Faltan formularios de creación y edición");
assert(app.includes('validate-dictionary'), "Falta la validación de diccionarios");
assert(app.includes('data-filter-table') && app.includes('download-report'), "Faltan filtros por columna o la descarga de informes");
assert(app.includes('result-network-select') && app.includes('generate-report') && app.includes('download-history-csv'), "Faltan detalle de resultados o exportación del historial");
assert(html.includes('inventory-empty') && html.includes('authorization-rejected') && html.includes('service-unavailable') && app.includes('scenarioNotice'), "Faltan los flujos alternativos globales");
assert(app.includes('api.authorize') && app.includes('loadInventoryFromApi') && fs.existsSync(path.join(root, 'api.js')), "Falta la integración de la interfaz con el adaptador de API");
const api = read('api.js');
assert(api.includes('/api/v1') && api.includes('allPages("networks")') && api.includes('/authorizations') && api.includes('/audits'), "El adaptador no implementa el contrato oficial");
assert(!api.includes('apiBase') && !api.includes('localStorage'), "El adaptador no debe aceptar una base remota ni almacenar credenciales");
assert(css.includes('.modal-backdrop') && css.includes('.pagination'), "Faltan estilos de modal o paginación");

// La interfaz no muestra etiquetas RF en el menú y las oculta en encabezados.
assert(!html.includes(">RF"), "El menú todavía contiene etiquetas RF visibles");
assert(css.includes(".card-head > .pill { display: none; }"), "Las etiquetas internas de encabezado siguen visibles");

console.log(`OK: ${expectedModules.length} módulos, ${uniqueActions.length} acciones, modales, paginación, auditorías y escenarios precargados verificados.`);
