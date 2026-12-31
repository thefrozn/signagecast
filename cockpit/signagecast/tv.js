// SignageCast – Verwaltung als Cockpit-Erweiterung. Spricht nur mit dem Datendienst im Container (127.0.0.1:8080).
// Auf Port 19090 (eigene Verwaltung: Docker/Podman, seit 0.75 auch LXC/VM/ISO mit Zugängen) liefert app/verwaltung.py
// dieselbe Seite mit einem Cockpit-Ersatz aus (EIGEN = true). Seit 0.76 zeigt Cockpit nur noch den Weg dorthin, sobald 19090 läuft.
// Ohne Fremd-Bibliotheken; Texte Deutsch/Englisch (Sprache aus den Einstellungen).
"use strict";

const KOPF = { "X-SignageCast": "1", "Content-Type": "application/json" };
// Wer angemeldet ist – nur für das Änderungsprotokoll (seit 0.38); im Container gibt es nur einen Zugang
try { if (cockpit.user) cockpit.user().then((u) => { if (u && /^[\w.@ -]{1,40}$/.test(u.name || "")) KOPF["X-SignageCast-Benutzer"] = u.name; }).catch(() => {}); } catch (_) { /* egal */ }
const dienst = cockpit.http(8080, { address: "127.0.0.1" });
const dienstBinaer = cockpit.http(8080, { address: "127.0.0.1", binary: true });
const EIGEN = !!cockpit.signagecastEigen;                          // ohne Cockpit (eigene Verwaltung, Port 19090)
let KANAELE = [];                                              // seit 0.78: Kanäle eines beschränkten Zugangs (leer = alle)
let GRUPPEN_EIGEN = [];                                        // seit 0.82: seine Kanalgruppen (leer = keine Beschränkung über Gruppen)
let ROLLE = "verwalten";                                           // seit 0.77: Rolle des Zugangs (19090); Cockpit darf alles
const DOCKER = EIGEN && cockpit.signagecastBetrieb !== "server";  // seit 0.75: 19090 gibt es auch auf LXC/VM/ISO
const hostSync = () => DOCKER ? T.hostSync.replace(" (Proxmox)", "") : T.hostSync;   // im Container ist der Host selten Proxmox
const IMAGE = "ghcr.io/thefrozn/signagecast:latest";
const SEITEN = { uebersicht, fernseher: fernseherSeite, gruppen: gruppenSeite, wiedergabe: wiedergabeSeite, player: (i) => playerSeite(i, false), einrichten: (i) => playerSeite(i, true), layout: layoutSeite, quellen: quellenSeite,
                 medien: mitOrte(medienSeite), galerie: mitOrte(galerieSeite), einspieler: einspielerSeite,
                 streams: teile(liveKopf, streamsSeite), kategorien: kategorienSeite, automatik: automatikSeite, radio: radioSeite,
                 einstellungen: einstellungenSeite,
                 allgemein: allgemeinSeite, ha: (i) => verbindung(i, "ha"), benachrichtigung: (i) => verbindung(i, "benachrichtigung"),
                 pult: (i) => pultSeite(i, "einstellung"), durchsage: (i) => durchsageSeite(i, "durchsage"), notfall: (i) => durchsageSeite(i, "notfall"),
                 updates: teile(updatesSeite, playerImagesKarte), sicherung: sicherungSeite, zustand: teile(speicherSeite, kompaktKarte, leistungSeite, umwandelnKarte, abschaltenKarte), zugang: zugangSeite,
                 protokoll: protokollSeite, netzwerk: netzwerkSeite, ki: (i) => kiSeite(i, "einrichten"), fern: fernSeite, speicherorte: speicherorteSeite };
// seit 0.76: Läuft die eigene Verwaltung (es gibt Zugänge und 19090 ist an), zeigt Cockpit nur noch den Weg dorthin und
// die Zugänge – der Rettungsweg, wenn ein Passwort vergessen ist. Ohne Zugang (oder wenn 19090 nicht läuft) bleibt alles wie bisher.
async function umgezogen() {
  let d;
  try { d = await holen("/api/konten"); } catch (_) { return false; }
  if (!d.aktiv) return false;
  const Z = T.zg, url = `${d.https ? "https" : "http"}://${location.hostname || d.eigene_ip}:${d.port}`;   // wie Cockpit gerade erreicht wird
  for (const x of ["#reiter", "#unter", "#menue", "#durchsageKnopf", "#notfallKnopf"]) { const n = $(x); if (n) n.hidden = true; }
  $("#inhalt").innerHTML = `<div class="karte"><h2>${esc(Z.umzug)}</h2><p>${esc(Z.umzugText)}</p>
      <div class="zeile"><a class="knopf haupt" href="${esc(url)}" target="_blank" rel="noopener">${esc(Z.umzugOeffnen)}</a> <span class="leise">${esc(url)}</span></div>
      <p class="leise">${esc(Z.umzugZertifikat)}</p></div><div id="zgKonten"></div>`;
  await kontenKarte($("#zgKonten"), true);
  return true;
}
// ---------- Start ----------
document.addEventListener("DOMContentLoaded", async () => {
  versionPruefen(); setInterval(versionPruefen, 120000);
  try { await einstellungenLaden(); } catch (e) {
    $("#inhalt").innerHTML = `<div class="karte schlecht">SignageCast-Dienst nicht erreichbar / service not reachable: ${esc(e.message || e)}</div>`;
    return;
  }
  if (!EIGEN && await umgezogen()) return;
  if (EIGEN) {
    try {
      const u = (await cockpit.user()) || {}; ROLLE = u.rolle || "verwalten"; KANAELE = ROLLE === "inhalte" ? u.kanaele || [] : [];
      // seit 0.82: dazu die Kanäle seiner Gruppen (/api/gruppen zeigt einem beschränkten Zugang nur seine, nur_eigene).
      // Beschränkt, aber ohne Kanal: Platzhalter „-“, damit KANAELE nicht leer ist (leer hieße „alle“) – geprüft wird
      // ohnehin in der Verwaltung (19090).
      if (ROLLE === "inhalte") {
        const g = await holen("/api/gruppen").catch(() => ({ gruppen: [], nur_eigene: !KANAELE.length, fehlt: true }));   // unklar: lieber „kein Kanal“ zeigen als „alle“
        if (g.nur_eigene) {
          GRUPPEN_EIGEN = (g.gruppen || []).map((x) => x.id);
          KANAELE = [...new Set(KANAELE.concat(...(g.gruppen || []).map((x) => x.kanaele)))];
          if (!KANAELE.length) KANAELE = ["-"];
        }
      }
    } catch (_) { /* bleibt */ }
  }
  document.body.dataset.rolle = ROLLE;
  hinweiseZeichnen();
  $("#inhalt").addEventListener("input", aenderungMerken);
  $("#inhalt").addEventListener("change", aenderungMerken);
  let start = location.hash.slice(1);
  try { start = start || localStorage.getItem("signagecast-reiter") || "uebersicht"; } catch (_) { /* egal */ }
  if (E.assistent_fertig === false) { reiterZeichnen(); assistent($("#inhalt")); } else zeigeSeite(start);
  window.addEventListener("hashchange", () => { if (location.hash.slice(1) !== aktiv) zeigeSeite(location.hash.slice(1)); });
});
