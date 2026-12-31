// SignageCast – Anmeldeseite im Inselbetrieb (seit 0.98): Der Pi hat ohne Internet keine Uhrzeit. Beim Anmelden geht die
// des Browsers mit; übernommen wird sie erst nach richtigem Passwort und nur, wenn der Pi keine verlässliche hat.
"use strict";
document.querySelector("form").addEventListener("submit", (e) => {
  e.target.elements.uhr.value = Date.now();
  try { e.target.elements.zone.value = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (_) { /* egal */ }
});
