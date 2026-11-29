// SignageCast – Verwaltung als Cockpit-Erweiterung. Spricht nur mit dem Datendienst im Container (127.0.0.1:8080).
// Im Docker-/Podman-Betrieb liefert app/verwaltung.py dieselbe Seite mit einem Cockpit-Ersatz aus (CONTAINER = true).
// Ohne Fremd-Bibliotheken; Texte Deutsch/Englisch (Sprache aus den Einstellungen).
"use strict";

const KOPF = { "X-SignageCast": "1", "Content-Type": "application/json" };
// Wer angemeldet ist – nur für das Änderungsprotokoll (seit 0.38); im Container gibt es nur einen Zugang
try { if (cockpit.user) cockpit.user().then((u) => { if (u && /^[\w.@ -]{1,40}$/.test(u.name || "")) KOPF["X-SignageCast-Benutzer"] = u.name; }).catch(() => {}); } catch (_) { /* egal */ }
const dienst = cockpit.http(8080, { address: "127.0.0.1" });
const dienstBinaer = cockpit.http(8080, { address: "127.0.0.1", binary: true });
const CONTAINER = !!cockpit.signagecastContainer;                       // ohne Cockpit (eigene Verwaltung, Port 19090)
const DOCKER = CONTAINER && cockpit.signagecastBetrieb !== "server";    // seit 0.75: 19090 gibt es auch auf LXC/VM/ISO
const hostSync = () => DOCKER ? T.hostSync.replace(" (Proxmox)", "") : T.hostSync;   // im Container ist der Host selten Proxmox
const IMAGE = "ghcr.io/thefrozn/signagecast:latest";
const SEITEN = { uebersicht, fernseher: fernseherSeite, player: (i) => playerSeite(i, false), einrichten: (i) => playerSeite(i, true), layout: layoutSeite, quellen: quellenSeite,
                 medien: mitOrte(medienSeite), galerie: mitOrte(galerieSeite), einspieler: einspielerSeite,
                 streams: teile(liveKopf, streamsSeite), kategorien: kategorienSeite, automatik: automatikSeite, radio: radioSeite,
                 einstellungen: einstellungenSeite,
                 allgemein: allgemeinSeite, ha: (i) => verbindung(i, "ha"), benachrichtigung: (i) => verbindung(i, "benachrichtigung"),
                 pult: (i) => pultSeite(i, "einstellung"), durchsage: (i) => durchsageSeite(i, "durchsage"), notfall: (i) => durchsageSeite(i, "notfall"),
                 updates: teile(updatesSeite, playerImagesKarte), sicherung: sicherungSeite, zustand: teile(speicherSeite, leistungSeite, umwandelnKarte, abschaltenKarte), zugang: zugangSeite,
                 protokoll: protokollSeite, ki: (i) => kiSeite(i, "einrichten"), fern: fernSeite, speicherorte: speicherorteSeite };
// ---------- Start ----------
document.addEventListener("DOMContentLoaded", async () => {
  versionPruefen(); setInterval(versionPruefen, 120000);
  try { await einstellungenLaden(); } catch (e) {
    $("#inhalt").innerHTML = `<div class="karte schlecht">SignageCast-Dienst nicht erreichbar / service not reachable: ${esc(e.message || e)}</div>`;
    return;
  }
  hinweiseZeichnen();
  $("#inhalt").addEventListener("input", aenderungMerken);
  $("#inhalt").addEventListener("change", aenderungMerken);
  let start = location.hash.slice(1);
  try { start = start || localStorage.getItem("signagecast-reiter") || "uebersicht"; } catch (_) { /* egal */ }
  if (E.assistent_fertig === false) { reiterZeichnen(); assistent($("#inhalt")); } else zeigeSeite(start);
  window.addEventListener("hashchange", () => { if (location.hash.slice(1) !== aktiv) zeigeSeite(location.hash.slice(1)); });
});
