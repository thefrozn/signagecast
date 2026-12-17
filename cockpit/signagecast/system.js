// SignageCast – Verwaltung: System: Leistungstest, Player-Images, Speicher, Updates.
// Teil der Verwaltung (seit 0.72.2 aus tv.js herausgelöst, Inhalt unverändert). Klassisches Skript ohne Module:
// alle Teile teilen sich die globalen Namen; Reihenfolge in index.html (Start zuletzt in tv.js).
"use strict";
// ---------- Leistungstest (seit 0.18) ----------
async function leistungSeite(inhalt) {
  const info = await holen("/api/leistung");
  const host = info.eigene_ip || location.hostname;
  inhalt.innerHTML = `<div class="karte"><h2>${esc(T.lt.server)}</h2><p class="leise">${esc(T.lt.serverText)}</p>
      <div class="zeile"><button class="knopf haupt" id="ltStart">${esc(T.lt.start)}</button><span class="leise">${esc(T.lt.ziel)}</span></div>
      <div id="ltErg"></div>
      <div class="zeile"><button class="knopf" id="ltTon">${esc(T.lt.tonNeu)}</button><span class="leise">${esc(T.lt.tonNeuText)}</span></div></div>
    <div class="karte"><h2>${esc(T.lt.geraet)}</h2><p class="leise">${esc(T.lt.geraetText)}</p>
      ${E.fernseher.map((t) => `<div class="zeile"><b>${esc(t.name)}</b><code>http://${esc(host)}:${info.port}/test?tv=${esc(t.id)}</code></div>`).join("")}
      <h3>${esc(T.lt.letzteGeraete)}</h3><div id="ltGeraete"></div></div>`;
  const zeigen = (erg) => {
    if (!erg) return;
    const s = erg.system, z = (w, ok) => `<td class="${ok ? "gut" : "schlecht"}">${w ?? "–"}</td>`;
    $("#ltErg").innerHTML = `<p class="leise">${esc(erg.zeit)}</p><div class="tabelle-rahmen"><table class="tabelle">
      <tr><th></th><th>${esc(T.lt.seite)}</th><th>${esc(T.lt.kodierung)}</th><th>${esc(T.lt.tempo)}</th><th>${esc(T.lt.verloren)}</th><th>${esc(T.lt.cpuKette)}</th></tr>
      ${erg.fernseher.map((t) => `<tr><td><b>${esc(t.name)}</b><br><span class="leise">${t.aufloesung === 2160 ? "4K" : "Full HD"} · ${t.codec === "h265" ? "H.265" : "H.264"} · ${ENC_KURZ[t.encoder] || ""} · ${t.bitrate_mbit} Mbit/s</span></td>
        ${t.laeuft ? z(t.fps_seite, (t.fps_seite ?? 25) >= 22) + z(t.fps_kodierung, (t.fps_kodierung ?? 25) >= 24) + z(t.tempo != null ? t.tempo + "×" : null, (t.tempo ?? 1) >= 0.97)
          + z((t.verworfen ?? 0) + (t.doppelt ?? 0), (t.verworfen ?? 0) + (t.doppelt ?? 0) <= erg.dauer_s * 2) + `<td>${t.cpu_kerne ?? "–"}</td>`
          : `<td colspan="5" class="leise">${esc(T.lt.aus)}</td>`}</tr>`).join("")}</table></div>
      <p>${esc(T.lt.system)}: ${esc(T.lt.cpu)} <b class="${(s.cpu ?? 0) > 85 ? "schlecht" : (s.cpu ?? 0) > 70 ? "warn" : "gut"}">${s.cpu ?? "–"} %</b> (${s.kerne} ${esc(T.lt.kerne)}) ·
        ${esc(T.lt.ram)} <b class="${s.ram_frei_mb < 400 ? "schlecht" : "gut"}">${s.ram_frei_mb} MB</b> / ${s.ram_gesamt_mb} MB${s.gpu_last != null ? ` · ${esc(T.lt.gpu)} ${s.gpu_last} %` : ""}</p>
      <h3>${esc(T.lt.empfehlungen)}</h3><ul class="todo">${erg.empfehlungen.map((x) =>
        `<li class="${x.stufe === "gut" ? "gut" : x.stufe === "info" ? "info" : "warn"}">${esc((T.lt.empf[x.code] || (() => x.code))(x.p || {}))}</li>`).join("")}</ul>`;
  };
  const geraete = (l) => {
    $("#ltGeraete").innerHTML = l.length ? `<ul class="todo">${l.map((g) => {
      const tv = (E.fernseher.find((t) => t.id === g.tv) || {}).name || g.tv;
      const ok = (g.verloren || 0) <= (g.dekodiert || 0) * 0.02 && !g.stocken;
      return `<li class="${ok ? "gut" : "warn"}">${esc(g.zeit)} · <b>${esc(tv)}</b> · ${esc(g.mbit ?? "–")} Mbit/s · ${esc(g.verloren)}/${esc(g.dekodiert)} · ${esc(g.stocken)}×<br>
        <span class="leise">${esc(g.geraet)}</span></li>`; }).join("")}</ul>` : `<p class="leise">${esc(T.lt.keine)}</p>`;
  };
  zeigen(info.letzte); geraete(info.geraete);
  $("#ltTon").onclick = (e) => aktion(e.target, () => senden("/api/aktion/ton-neu", {}), T.lt.tonNeuOk);
  $("#ltStart").onclick = (e) => aktion(e.target, async () => {
    e.target.textContent = T.lt.laeuftTest;
    try { zeigen((await senden("/api/leistung/test", {})).ergebnis); } finally { e.target.textContent = T.lt.start; }
  }, null);
  clearInterval(timer);
  timer = setInterval(() => holen("/api/leistung").then((d) => geraete(d.geraete)).catch(() => {}), 10000);
}

// „Zu erledigen“ (seit 0.17): wichtig (warn) zuerst, Tipps danach; jeder Eintrag führt zur passenden Seite
// „Zu erledigen“: Warnungen berechnet der Dienst (todo_warn, mit Kennung), Hinweise und Tipps die Verwaltung. Seit 0.35
// lässt sich jeder Eintrag außer dem Startpasswort ausblenden (todo_aus, gespeichert beim Dienst):
// Tipp dauerhaft, Update nur für diese Version, Warnung bis das Problem einmal weg war.
let TODO_ZEIGEN = false;
const TODO_WARN = {
  ha: () => [T.todo.ha, "ha"], bildrate: (w) => [T.todo.bildrate(w.name), "leistung"],
  allgemein: (w) => [T.todo.allgemein(w.grund, String(w.seit || "").slice(11)), "streams"], doppelt: (w) => [T.todo.doppelt(w.name), "leistung"],
  player: (w) => [T.todo.player(w.name), "player/" + w.key.slice(7)], stimmung: (w) => [T.todo.stimmung(w.name), "player/" + w.key.slice(9)],
  geraet_wartet: (w) => [T.todo.geraetWartet(w.anzahl, w.modell), "player"], sicherung_fehler: () => [T.todo.sicherungFehler, "sicherung"],
  bn_fehler: () => [T.todo.bnFehler, "benachrichtigung"], datenbank: (w) => [T.todo.datenbank(w.grund), "speicher"],
  datenbank_umzug: (w) => [T.todo.datenbankUmzug(w.grund), "speicher"], wetter: () => [T.todo.wetter, "allgemein"],
  internet: (w) => [T.todo.internet(w.seit), "uebersicht"], bild: (w) => [T.todo.bild(w.name, w.befund), "leistung"],
  player_basis: (w) => [T.todo.playerBasis(w.art, w.alt, w.neu), "updates"],
  speicherort: (w) => [T.todo.speicherort(w.name), "speicherorte/" + w.key.slice(12)],
  usb: (w) => [T.todo.usb(w.name, w.fehler), "speicherorte/" + w.key.slice(4)],
  uhrzeit: (w) => [T.todo.uhrzeit(w.plan), "zustand"], pi_strom: (w) => [T.todo.piStrom(w.jetzt, w.seit_start), "zustand"],
  speicher: (w) => [T.todo.speicher(w.stufe, String(w.frei).replace(".", E.sprache === "en" ? "." : ",")), "speicher"],
};
async function todoZeichnen(s) {
  const l = [];
  const neu = (stufe, text, seite, key, art) => l.push({ stufe, text, seite, key, art });
  for (const w of s.todo_warn || []) {
    const f = TODO_WARN[w.key.split(":")[0]];
    if (f) { const [text, seite] = f(w); neu("warn", text, seite, w.key === "speicher" && w.stufe === "rot" ? null : w.key, "warn"); }   // voll: nicht ausblendbar
  }
  if (s.neue_version) neu("info", T.todo.update(s.neue_version), DOCKER ? "uebersicht" : "updates", "update:" + s.neue_version, "update");
  if (s.kodierung && s.kodierung.art === "software") neu("info", T.todo.software, "uebersicht", "software", "tipp");
  if (E.sicherung.plan === "aus") neu("tipp", T.todo.sicherung, "sicherung", "sicherung", "tipp");
  const B = E.benachrichtigung;
  if (!B.telegram.aktiv && !B.email.aktiv && !B.ha.aktiv) neu("tipp", T.todo.benachrichtigung, "benachrichtigung", "benachrichtigung", "tipp");
  if (EIGEN) {                          // Sicherheitslücke: nicht ausblendbar (kein key)
    try { if ((await (await fetch("/verwaltung/info", { credentials: "same-origin" })).json()).startpasswort) neu("warn", T.todo.passwort, "zugang"); } catch (_) { /* egal */ }
  }
  const ziel = $("#todo");
  if (!ziel) return;
  const aus = new Set(s.todo_aus || []);
  const rang = { warn: 0, info: 1, tipp: 2 };
  l.sort((a, b) => rang[a.stufe] - rang[b.stufe]);
  const sichtbar = l.filter((x) => !x.key || !aus.has(x.key)), versteckt = l.filter((x) => x.key && aus.has(x.key));
  const zeile = (x, ist_aus) => `<li class="${x.stufe}${ist_aus ? " aus" : ""}">${x.seite === "uebersicht" ? esc(x.text)
    : x.seite.includes("/") ? `<a href="#${esc(x.seite)}" data-panel="${esc(x.seite)}" data-titel="${esc(x.text)}">${esc(x.text)}</a>`
    : `<a href="#${x.seite}">${esc(x.text)}</a>`}${ist_aus ? ` <span class="leise">(${esc(T.todoAusgeblendet)})</span>
      <button class="todo-knopf todo-ein" data-todo-ein="${esc(x.key)}">${esc(T.todoEin)}</button>`
    : x.key ? `<button class="todo-knopf todo-x" data-todo-aus="${esc(x.key)}" title="${esc(T.todoAus[x.art])}" aria-label="${esc(T.todoAus[x.art])}">✕</button>` : ""}</li>`;
  ziel.innerHTML = (sichtbar.length ? sichtbar.map((x) => zeile(x, false)).join("") : `<li class="gut">${esc(T.todoOk)}</li>`)
    + (versteckt.length ? `<li class="todo-versteckt"><a href="#" data-todo-zeigen>${esc(TODO_ZEIGEN ? T.todoVerbergen : T.todoVersteckt(versteckt.length))}</a></li>`
      + (TODO_ZEIGEN ? versteckt.map((x) => zeile(x, true)).join("") : "") : "");
  const umschalten = async (pfad, key, knopf) => {
    knopf.disabled = true;
    try { s.todo_aus = (await senden(pfad, { key })).todo_aus; } catch (f) { knopf.disabled = false; melden(f.message, true); return; }
    todoZeichnen(s);
  };
  ziel.querySelectorAll("[data-todo-aus]").forEach((b) => { b.onclick = () => umschalten("/api/todo/aus", b.dataset.todoAus, b); });
  ziel.querySelectorAll("[data-todo-ein]").forEach((b) => { b.onclick = () => umschalten("/api/todo/ein", b.dataset.todoEin, b); });
  const z = ziel.querySelector("[data-todo-zeigen]");
  if (z) z.onclick = (ev) => { ev.preventDefault(); TODO_ZEIGEN = !TODO_ZEIGEN; todoZeichnen(s); };
}

async function uebersicht(inhalt) {
  inhalt.innerHTML = `
    <div id="alarmHinweis"></div>
    <div class="karte" id="todoKarte"><h2>${esc(T.todoTitel)}</h2><ul class="todo" id="todo"></ul></div>
    <div id="updateHinweis"></div>
    <div class="raster" id="tvs"></div>
    <div class="raster" id="kacheln"></div>
    <div class="raster">
      <div class="karte"><h2>${esc(T.vorschau)}</h2>
        ${E.fernseher.length > 1 ? `<div class="zeile"><select id="vTv">${E.fernseher.map((t) => `<option value="${esc(t.id)}">${esc(t.name)}</option>`).join("")}</select></div>` : ""}
        <img class="vorschau" id="vorschau" alt="">
        <p class="leise" id="vorschauText"></p>
        <div class="zeile"><button class="knopf" id="vNeu">${esc(T.vorschauNeu)}</button></div></div>
      <div class="karte"><h2>${esc(T.aufgaben)}</h2><div id="aufgaben"></div>
        <div class="zeile"><button class="knopf" id="sNeu">${esc(T.seiteNeu)}</button>
          <button class="knopf" id="kNeu">${esc(T.ketteNeu)}</button><button class="knopf" id="lNeu">${esc(T.listeNeu)}</button></div>
        <p class="leise">${esc(DOCKER ? T.systemSeitenContainer : T.systemSeiten)}</p>
        <p class="leise"><a href="https://github.com/thefrozn/signagecast" target="_blank" rel="noopener">${esc(T.projektseite)}</a> ·
          <a href="https://github.com/thefrozn/signagecast/issues" target="_blank" rel="noopener">${esc(T.fehlerMelden)}</a></p></div>
    </div>`;
  $("#vNeu").onclick = () => vorschau();
  if ($("#vTv")) $("#vTv").onchange = () => vorschau();
  $("#sNeu").onclick = (e) => aktion(e.target, () => senden("/api/aktion/seite-neu-laden"), T.erledigt);
  $("#kNeu").onclick = (e) => aktion(e.target, () => senden("/api/aktion/kette-neu-starten"), T.erledigt);
  $("#lNeu").onclick = (e) => aktion(e.target, () => senden("/api/liste/neu"), T.erledigt);
  const zeichnen = async () => {
    const s = await holen("/api/status");
    $("#tvs").innerHTML = s.fernseher.map((t) => {
      const w = t.wache;
      return `<div class="karte"><div class="leise">${esc(t.name)} · /${esc(t.id)}</div>
        <div class="wert">${t.laeuft ? `<span class="gut">${esc(T.laeuft)}</span>` : esc(T.aus)}</div>
        <div class="leise">${t.aktuell ? esc(t.aktuell.name) : ""}${w ? ` · <b class="${/hd/.test(w.stufe) ? "gut" : "schlecht"}">${esc(stufeText(w.stufe))}</b> ${esc((w.codec || "").split(".")[0])}${w.kbps ? " · " + Math.round(w.kbps / 1000) + " Mbit/s" : ""}` : ""}</div>
        <div class="leise">${esc(T.tonAnzeige)}: ${esc(T.tonArt[t.ton])}${t.sender ? " · ♪ " + esc(t.sender) : ""}${t.video ? "" : " · " + esc(T.videoZeigen) + ": " + esc(T.nein)}</div>
        ${((s.schalten || {})[t.id] || {}).ha ? (() => { const h = s.schalten[t.id].ha;
          return `<div class="leise">${esc(T.geraetHa)}: <b class="${h.zustand === "an" ? "gut" : h.zustand === "aus" ? "" : "schlecht"}">${esc(T.haZustand[h.zustand] || h.zustand)}</b>${h.quelle ? " · " + esc(h.quelle) : ""}</div>`; })() : ""}
        ${t.bild === "schwarz" || t.bild === "steht" ? `<div class="schlecht">${esc(T.bildBefund[t.bild])}</div>` : ""}
        ${t.pult_layout ? `<div class="leise">${esc(T.pultLayout(t.pult_layout.name, uhrzeit(t.pult_layout.bis), t.pult_layout.von))}</div>` : ""}</div>`;
    }).join("");
    const k = [
      [T.zuschauer, String(s.stream.zuschauer), ""],
      [T.internet, s.netz && s.netz.offline ? `<span class="schlecht">${esc(T.offline)}</span>` : `<span class="gut">${esc(T.online)}</span>`,
        esc(s.netz && s.netz.offline ? T.offlineSeit(uhrzeit(s.netz.seit)) : T.onlineText)],
      [T.wetterKarte, s.wetter.jetzt ? `${s.wetter.jetzt.temperatur} °C` : (s.wetter.quelle === "ha" ? "HA" : "–"),
        esc(s.wetter.quelle === "met" ? `MET Norway · ${s.wetter.abruf || ""}${s.wetter.fehler ? " · " + meldungText(s.wetter.fehler_m, s.wetter.fehler) : ""}` : T.wetterQuelleArt.ha)],
      [T.zeitKarte, s.zeit_quelle && s.zeit_quelle.abweichung_s != null ? `${s.zeit_quelle.abweichung_s > 0 ? "+" : ""}${s.zeit_quelle.abweichung_s} s` : "–",
        esc((s.zeit_quelle || {}).korrektur === false && (s.zeit_quelle || {}).host_synchronisiert ? hostSync()
            : (s.zeit_quelle || {}).korrektur ? T.hostNichtSync : "") + "<br>" +
        esc(`${(s.zeit_quelle || {}).server || ""} · ${(s.zeit_quelle || {}).zeitzone || ""}`) +
        (Math.abs((s.zeit_quelle || {}).abweichung_s || 0) > 2 ? `<br><span class="warn">${esc(T.zeitWarnung)}</span>` : "")],
      [T.ha, s.ha.ok ? `<span class="gut">${esc(T.verbunden)}</span>` : `<span class="schlecht">${esc(T.getrennt)}</span>`,
        esc(s.ha.ok ? s.ha.url : T.haFehler[s.ha.code] ? T.haFehler[s.ha.code] + (s.ha.detail ? ": " + s.ha.detail : "") : (s.ha.fehler || s.ha.url))],
      [T.rotation, String(s.anzahl_in_rotation), `${esc(T.liste)} ${esc(T.zuletzt)} ${esc(s.liste.zeit || "–")}` +
        (s.liste.pause_bis > Date.now() / 1000 ? ` · <span class="warn">${esc(T.pause)} ${uhrzeit(s.liste.pause_bis)}</span>` : "")],
      [T.cpu, s.cpu_prozent != null ? s.cpu_prozent + " %" : "–", `${esc(T.last)} ${s.last.map((x) => x.toFixed(2)).join(" / ")} · ${s.kerne} ${esc(T.kerne)}`],
      [T.ram, `${s.ram_mb.frei} MB`, `${esc(T.von)} ${s.ram_mb.gesamt} MB · ${esc(T.platte)} ${s.platte_gb.frei} / ${s.platte_gb.gesamt} GB`],
      [T.laufzeit, dauer(s.laufzeit_s), `Version ${esc(s.version)}`],
    ];
    if (s.kodierung) k.splice(3, 0, [T.kodierungKarte, esc(T.kodierungArt[s.kodierung.art] || s.kodierung.art),
      esc(`${s.kodierung.codec}, ${s.kodierung.max_hoehe === 2160 ? "4K" : "Full HD"}${s.kodierung.treiber ? " · " + s.kodierung.treiber : ""}`) +
      (s.kodierung.art === "software" ? `<br><span class="warn">${esc(T.kodierungSoftware)}</span>` : "")]);
    const hinweis = $("#updateHinweis");
    if (hinweis) hinweis.innerHTML = s.neue_version ? `<div class="karte warn"><b>${esc(T.neueVersion(s.neue_version))}</b>
      ${DOCKER ? `<p class="leise">${esc(T.updateTextContainer)}</p><pre>docker pull ${IMAGE}\ndocker compose up -d   # oder: docker rm -f signagecast &amp;&amp; docker run …</pre>`
        : `<pre>curl -fsSL https://raw.githubusercontent.com/thefrozn/signagecast/main/install.sh | sh</pre><p class="leise">${esc(T.updateText)}</p>`}
      <p class="leise"><a href="${esc(s.projekt)}/releases" target="_blank" rel="noopener">${esc(T.aenderungen)}</a></p></div>` : "";
    todoZeichnen(s);
    holen("/api/alarm").then((a) => {
      const z = $("#alarmHinweis");
      if (!z) return;
      z.innerHTML = a.jetzt ? `<div class="karte warn"><b>⚠ ${esc(T.al.laeuft(a.jetzt.zeit, a.jetzt.von))}</b><p>${esc(a.jetzt.text)}</p>
        <button class="knopf gefahr" id="alarmBeenden">${esc(T.al.aus)}</button></div>` : "";
      const k2 = $("#alarmBeenden");
      if (k2) k2.onclick = (ev) => aktion(ev.target, async () => { await senden("/api/alarm", { aus: true }); z.innerHTML = ""; notfallStand(null); }, T.al.beendet);
    }).catch(() => {});
    $("#kacheln").innerHTML = k.map(([t, w2, u]) => `<div class="karte"><div class="leise">${esc(t)}</div><div class="wert">${w2}</div><div class="leise">${u}</div></div>`).join("");
    $("#aufgaben").innerHTML = s.aufgaben.map((a) => `<div class="zeile"><b>${esc(T.aufgabe[a.name] || a.name)}</b>
      <span class="leise">${esc(a.alle_s ? T.alleSek(a.alle_s) + (a.nur_stream ? ", " + T.nurStream : "") : a.wann || T.deaktiviert)}${a.zuletzt ? " · " + esc(T.zuletzt) + " " + esc(a.zuletzt.zeit || "") : ""}</span></div>`).join("");
  };
  await zeichnen();
  vorschau();
  timer = setInterval(() => zeichnen().catch(() => {}), 5000);
}
async function vorschau() {
  const img = $("#vorschau"), txt = $("#vorschauText");
  if (!img) return;
  try {
    const tv = $("#vTv") ? $("#vTv").value : E.fernseher[0].id;
    const daten = await dienstBinaer.get("/api/vorschau.jpg", { tv }, { "X-SignageCast": "1" });
    const url = URL.createObjectURL(new Blob([daten], { type: "image/jpeg" }));
    img.onload = () => URL.revokeObjectURL(url);
    img.src = url; img.style.display = ""; txt.textContent = new Date().toLocaleTimeString(ORT());
  } catch (_) { img.style.display = "none"; txt.textContent = T.keineVorschau; }
}

// ---------- Player-Images unter Einstellungen → System → Updates (seit 0.66, UI-Regel 5.5: Wartung) ----------
async function playerImagesKarte(inhalt) {
  let P = await holen("/api/player");
  const mb = (b) => Math.round(b / 1e6);
  const text = (b, pc) => b.phase === "laedt" ? `<span class="warn">${esc(T.pl.basisLaedt(mb(b.geladen), mb(b.gesamt) || "…"))}</span>`
    : (b.phase === "fehler" ? `<span class="schlecht">${esc(T.pl.basisFehler)}: ${esc(meldungText(b, b.fehler))}</span> ` : "")
      + (b.vorhanden ? `<span class="gut">${esc(T.pl.basisBereit(b.vorhanden.version, b.vorhanden.erstellt || ""))}</span>`
        + (b.veraltet ? ` <span class="warn">⚠ ${esc(T.pl.basisAlt(b.server))}</span>` : "") : esc(pc ? T.pl.pc.basisFehlt : T.pl.basisFehlt));
  const laedt = () => P.basis.phase === "laedt" || P.basis_pc.phase === "laedt";
  const zeichnen = () => {
    inhalt.innerHTML = `<div class="karte"><h2>${esc(T.ding.images)}</h2><p class="leise">${esc(T.ding.imagesText)}</p>
      ${[["pi", "Raspberry Pi", P.basis], ["pc", "PC", P.basis_pc]].map(([art, name, b]) => `<div class="zeile"><label>${esc(name)}</label><span>${text(b, art === "pc")}</span>
        <button class="knopf${b.veraltet ? " haupt" : ""}" data-basis="${art}" ${laedt() ? "disabled" : ""}>${esc(b.vorhanden ? T.pl.basisNeu : T.pl.basisLaden)}</button></div>`).join("")}</div>`;
    inhalt.querySelectorAll("[data-basis]").forEach((k) => { k.onclick = (e) => aktion(e.target, async () => {
      await senden("/api/player/basis-laden", { art: k.dataset.basis }); P = await holen("/api/player"); zeichnen(); folgen(); }, null); });
  };
  const folgen = () => {                      // während des Ladens alle 3 s nachführen, nur solange die Seite offen ist
    const t = setInterval(async () => {
      if (aktiv !== "updates" || !document.body.contains(inhalt)) { clearInterval(t); return; }
      try { P = await holen("/api/player"); } catch (_) { return; }
      zeichnen();
      if (!laedt()) clearInterval(t);
    }, 3000);
  };
  zeichnen();
  if (laedt()) folgen();
}

// ---------- Speicher (seit 0.45): Lage des Datenverzeichnisses und was wie viel belegt ----------
async function speicherSeite(inhalt) {
  const d = await holen("/api/speicher"), l = d.lage;
  const ZIEL = { galerie: "galerie", medien: "medien", pdf: "layout", bilder: "layout", sicherungen: "sicherung", einspieler: "einspieler",
                 quelldateien: "quellen", player: "einrichten" };
  const bereiche = Object.entries(d.bereiche).filter(([, b]) => b > 0).sort((a, b) => b[1] - a[1]);
  const summe = bereiche.reduce((a, [, b]) => a + b, 0);
  const sonst = Math.max(0, l.gesamt - l.frei - summe);
  const pct = (b) => (l.gesamt ? b / l.gesamt * 100 : 0).toFixed(2) + "%";
  inhalt.innerHTML = `<div class="karte"><h2>${esc(T.reiter.speicher)} <span class="${l.stufe === "gruen" ? "gut" : l.stufe === "gelb" ? "warn" : "schlecht"}">${esc(T.spStufe[l.stufe])}</span></h2>
      <p class="leise">${esc(T.spText)}</p>
      <div class="spbalken gross" role="img" aria-label="${esc(T.spFrei(gbText(l.frei), gbText(l.gesamt)))}">
        ${bereiche.map(([k, b], i) => `<div class="sp-${i % 6}" data-breite="${pct(b)}" title="${esc(T.spBereiche[k] || k)}: ${esc(groesseText(b))}"></div>`).join("")}
        <div class="sp-sonst" data-breite="${pct(sonst)}" title="${esc(T.spSonst)}"></div>
        <div class="sp-frei" data-breite="${pct(Math.max(0, l.frei - l.reserve))}"></div><div class="sp-reserve" data-breite="${pct(Math.min(l.frei, l.reserve))}" title="${esc(T.spReserve(gbText(l.reserve)))}"></div></div>
      <p><b>${esc(T.spFrei(gbText(l.frei), gbText(l.gesamt)))}</b> · ${esc(T.spReserve(gbText(l.reserve)))}</p>
      <table class="sptabelle">${bereiche.map(([k, b], i) => `<tr><td><span class="spfarbe sp-${i % 6}"></span>${esc(T.spBereiche[k] || k)}</td><td>${esc(groesseText(b))}</td>
          <td>${ZIEL[k] ? `<a href="#${ZIEL[k]}">${esc(T.spAufraeumen)}</a>` : ""}</td></tr>`).join("")}
        <tr><td><span class="spfarbe sp-sonst"></span>${esc(T.spSonst)}</td><td>${esc(groesseText(sonst))}</td><td></td></tr></table>
      <p class="leise">${esc(T.spOrt)}: <code>${esc(d.pfad)}</code></p></div>`;
  breitenSetzen(inhalt);
}
// Cockpit erlaubt kein style="…" im HTML (Content-Security-Policy) – Breiten deshalb per Skript setzen
function breitenSetzen(wurzel) { wurzel.querySelectorAll("[data-breite]").forEach((d) => { d.style.width = d.dataset.breite; }); }

// ---------- Updates (seit 0.13): Anfrage an das root-Skript, Stand aus dessen Statusdateien ----------
async function updatesSeite(inhalt) {
  // Zeit aus dem Zeitstempel in Ortszeit (das root-Skript läuft in der Systemzeit des Containers, oft UTC)
  const wann = (x) => (x && x.ts ? new Date(x.ts * 1000).toLocaleString(E.sprache === "en" ? "en-GB" : "de-DE", { dateStyle: "short", timeStyle: "short" }) : (x && x.zeit) || "");
  const zeichnen = async () => {
    const d = await holen("/api/updates");
    // seit 0.85: Stand vor dem Update – Programm und Daten wie vor dem letzten Update (Downgrades nur so)
    const staende = d.staende || [], laeuftSchon = (d.letzte && d.letzte.phase === "laeuft") || d.anfrage_offen;
    const standKarte = (container) => `<div class="karte"><h2>${esc(T.upStaende)}</h2>
        <p class="leise">${esc(container ? T.upStaendeDocker : T.upStaendeText)}</p>
        ${staende.length ? `<ul>${staende.map((s) => `<li>${esc(T.upStandZeile(s.version, new Date(s.zeit * 1000).toLocaleString(ORT())))}</li>`).join("")}</ul>
          <div class="zeile"><button class="knopf" data-a="zurueck" ${laeuftSchon ? "disabled" : ""}>${esc(T.upZurueck(staende[0].version))}</button></div>`
          : `<p>${esc(T.upKeinStand)}</p>`}</div>`;
    const knoepfe = () => inhalt.querySelectorAll("[data-a]").forEach((k) => {
      k.onclick = (e) => {
        if (k.dataset.a === "zurueck" && !confirm(d.moeglich ? T.upZurueckFrage(staende[0].version) : T.upZurueckFrageDocker(staende[0].version))) return;
        aktion(e.target, async () => { await senden("/api/updates/anfrage", { aktion: k.dataset.a }); setTimeout(() => zeichnen().catch(() => {}), 1500); }, T.upGestartet);
      };
    });
    if (!d.moeglich) {
      inhalt.innerHTML = `<div class="karte"><h2>Updates</h2><p>${esc(T.upContainer)}</p>
        <pre>docker pull ghcr.io/thefrozn/signagecast:latest\ndocker compose up -d</pre><p class="leise">Podman: podman auto-update</p></div>
        ${d.betrieb === "container" ? standKarte(true) : ""}`;
      knoepfe();
      return;
    }
    const p = d.pruefung || {}, pakete = p.pakete || [], sicher = pakete.filter((x) => x.sicherheit).length;
    const neueste = d.neue_version || p.neueste || "";
    const neuer = d.neue_version && d.neue_version !== "v" + d.version;
    const l = d.letzte, laeuft = (l && l.phase === "laeuft") || d.anfrage_offen;
    const U = E.updates;
    inhalt.innerHTML = `<div class="karte"><h2>${esc(T.upSc)}</h2>
        <p>${esc(T.upInstalliert)}: <b>${esc(d.version)}</b> · ${esc(T.upNeueste)}: <b>${esc(neueste || "–")}</b>${neuer ? "" : ` <span class="gut">${esc(T.upAktuell)}</span>`}</p>
        <p class="leise">${esc(T.upScText)}</p>
        <div class="zeile">${neuer ? `<button class="knopf haupt" data-a="signagecast" ${laeuft ? "disabled" : ""}>${esc(T.upJetzt)}</button>` : ""}
          <a href="https://github.com/thefrozn/signagecast/releases" target="_blank" rel="noopener">${esc(T.aenderungen)}</a></div></div>
      <div class="karte"><h2>${esc(T.upSystem)}</h2>
        <p>${p.zeit ? `${pakete.length ? esc(T.upAnzahl(pakete.length, sicher)) : esc(T.upKeine)} · ${esc(T.upGeprueft)} ${esc(wann(p))}` : esc(T.upNie)}
          ${p.neustart_noetig ? `<br><span class="warn">${esc(T.upNeustart)}</span>` : ""}</p>
        ${pakete.length ? `<details><summary>${pakete.length}</summary>${pakete.map((x) => `<div class="leise">${x.sicherheit ? "🔒 " : ""}${esc(x.name)} ${esc(x.alt)} → ${esc(x.neu)}</div>`).join("")}</details>` : ""}
        <div class="zeile"><button class="knopf" data-a="pruefen" ${laeuft ? "disabled" : ""}>${esc(T.upPruefen)}</button>
          ${pakete.length ? `<button class="knopf haupt" data-a="system" ${laeuft ? "disabled" : ""}>${esc(T.upAlle)}</button>` : ""}
          ${sicher ? `<button class="knopf" data-a="sicherheit" ${laeuft ? "disabled" : ""}>${esc(T.upNurSicher)}</button>` : ""}</div></div>
      ${standKarte(false)}
      <div class="karte"><h2>${esc(T.upLetzte)}</h2><p>${l ? `<b>${esc(T.upAktion[l.aktion] || l.aktion)}</b> · ${esc(T.upPhase[l.phase] || l.phase)}${E.sprache === "de" || l.phase === "fehler" ? " · " + esc(l.meldung) : ""} · ${esc(wann(l))}` : "–"}</p></div>
      <div class="karte"><h2>${esc(T.upAuto)}</h2>
        <div class="zeile"><label>${esc(T.upAutoSystem)}</label><select id="upSys">${["melden", "sicherheit", "auto"].map((k) => `<option value="${k}" ${k === U.system ? "selected" : ""}>${esc(T.upModus[k])}</option>`).join("")}</select></div>
        <div class="zeile"><label>${esc(T.upAutoSc)}</label><select id="upSc">${["melden", "auto"].map((k) => `<option value="${k}" ${k === U.signagecast ? "selected" : ""}>${esc(T.upModus[k])}</option>`).join("")}</select></div>
        <div class="zeile"><label>${esc(T.upFenster)}</label><input type="time" id="upVon" value="${esc(U.fenster_von)}"> – <input type="time" id="upBis" value="${esc(U.fenster_bis)}"></div>
        <p class="leise">${esc(T.upAutoText)}</p>
        <div class="zeile"><button class="knopf haupt" id="upOk">${esc(T.speichern)}</button></div></div>`;
    knoepfe();
    $("#upOk").onclick = (e) => speichernE({ updates: { system: $("#upSys").value, signagecast: $("#upSc").value,
                                                        fenster_von: $("#upVon").value, fenster_bis: $("#upBis").value } }, e.target);
    clearInterval(timer);
    timer = setInterval(() => { if (laeuft) zeichnen().catch(() => {}); }, 3000);   // während einer Aktion mitlaufen
  };
  await zeichnen();
}

