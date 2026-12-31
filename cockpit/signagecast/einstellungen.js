// SignageCast – Verwaltung: Einstellungen: Anzeige, Verbindung (Allgemein, HA, Benachrichtigungen), Sicherung, Fernstandorte, Kacheln, Konten & Zugang.
// Teil der Verwaltung (seit 0.72.2 aus tv.js herausgelöst, Inhalt unverändert). Klassisches Skript ohne Module:
// alle Teile teilen sich die globalen Namen; Reihenfolge in index.html (Start zuletzt in tv.js).
"use strict";
// ---------- Anzeige ----------
async function anzeige(inhalt) {
  const ents = await entitaeten();
  inhalt.innerHTML = `<datalist id="ents">${ents.filter((x) => x.id.startsWith("weather.")).map((x) => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")}</datalist>
    <div class="karte"><h2>${esc(T.reiter.anzeige)}</h2>
      <div class="zeile"><label>${esc(T.sprache)}</label><select id="sprache"><option value="de">Deutsch</option><option value="en">English</option></select></div>
      <div class="zeile"><label>${esc(T.wetterQuelle)}</label><select id="wetterQ" class="breit">${Object.keys(T.wetterQuelleArt).map((k) =>
        `<option value="${k}" ${k === E.anzeige.wetter_quelle ? "selected" : ""}>${esc(T.wetterQuelleArt[k])}</option>`).join("")}</select></div>
      <p class="leise" id="metText">${esc(T.metText)}</p>
      <div class="zeile" id="haZeile"><label>${esc(T.wetter)}</label><input type="text" id="wetter" list="ents" value="${esc(E.anzeige.wetter)}"></div>
      <p class="leise" id="haText">${esc(T.wetterText)}</p>
      <div class="zeile"><button class="knopf haupt" id="okAnz">${esc(T.speichern)}</button>
        ${(E.hinweise_aus || []).length ? `<button class="knopf" id="hinweiseEin">${esc(T.hinweiseEin)}</button>` : ""}</div></div>`;
  if ($("#hinweiseEin")) $("#hinweiseEin").onclick = async (e) => { await speichernE({ hinweise_aus: [] }, e.target); e.target.remove(); };
  $("#sprache").value = E.sprache || "de";
  const sicht = () => { const ha = $("#wetterQ").value === "ha"; $("#haZeile").style.display = ha ? "" : "none"; $("#haText").style.display = ha ? "" : "none"; $("#metText").style.display = ha ? "none" : ""; };
  $("#wetterQ").onchange = sicht; sicht();
  $("#okAnz").onclick = async (e) => {
    await speichernE({ sprache: $("#sprache").value, anzeige: { wetter_quelle: $("#wetterQ").value, wetter: $("#wetter").value } }, e.target);
    T = TEXTE[E.sprache] || TEXTE.de; reiterZeichnen(); hinweiseZeichnen();
  };
}

// ---------- Verbindung ----------
// Verschlüsselung für Pult, Webhook und MCP (seit 0.96, UI-Regel Punkt 3: global → Kachel „Konten & Zugang“): Fingerabdruck
// des eigenen Zertifikats (dasselbe wie für Port 19090) und der Schalter „http sperren“. Geräte und TV-Seiten bleiben http.
async function tlsKarte(inhalt) {
  const Z = T.zg, info = (await holen("/api/ki")).tls;
  if (!info || !info.an) { inhalt.innerHTML = `<div class="karte"><h2>${esc(Z.tls)}</h2><p class="leise">${esc(Z.tlsKeins)}</p></div>`; return; }
  inhalt.innerHTML = `<div class="karte"><h2>${esc(Z.tls)}</h2><p class="leise">${esc(Z.tlsText)}</p>
      <div class="zeile"><label>${esc(Z.tlsFp)}</label><code class="mono umbruch">${esc(info.kennung.sha256)}</code></div>
      <p class="leise">${esc(Z.tlsFpText)}</p>
      <div class="zeile"><label>${schalter("nurHttps", E.verschluesselung.nur_https)} ${esc(Z.tlsSperren)}</label></div>
      <p class="warn">⚠ ${esc(Z.tlsSperrenText)}</p>
      <div class="zeile"><button class="knopf haupt" id="tlsOk">${esc(T.speichern)}</button></div></div>`;
  $("#tlsOk").onclick = (e) => speichernE({ verschluesselung: { nur_https: inhalt.querySelector("[name=nurHttps]").checked } }, e.target);
}

// Meldungen per Webhook (seit 0.31.1 bei den Durchsagen: nimmt Meldungen für die Fernseher an, schickt nichts hinaus)
async function webhookKarte(inhalt) {
  const info = await holen("/api/ha/einrichtung"), tls = info.tls || {};
  // seit 0.96: Schlüssel zuletzt in der Adresse (?token=) übergeben → Hinweis auf den Kopf „Authorization“
  const inAdresse = tls.token_in_adresse ? `<p class="warn">⚠ ${esc(T.whTokenAdresse(new Date(tls.token_in_adresse * 1000).toLocaleString()))}</p>` : "";
  inhalt.innerHTML = `<div class="karte"><h2>${esc(T.whTitel)}</h2><p class="leise">${esc(T.whText)}</p>${inAdresse}
      <div class="zeile"><label><input type="checkbox" id="whAktiv" ${E.webhook.aktiv ? "checked" : ""}> ${esc(T.whAktiv)}</label>
        <span class="leise" id="whStand">${esc(E.webhook.token ? T.whVorhanden : T.whKeiner)}</span></div>
      <div class="zeile"><button class="knopf" id="whNeu">${esc(T.whNeu)}</button></div><div id="whErg"></div></div>`;
  $("#whAktiv").onchange = (e) => speichernE({ webhook: { aktiv: e.target.checked } }, e.target);
  $("#whNeu").onclick = (e) => {
    if (E.webhook.token && !confirm(T.whNeuFrage)) return;
    aktion(e.target, async () => {
      const r = await senden("/api/webhook/neu", {});
      E = r.einstellungen; $("#whAktiv").checked = true; $("#whStand").textContent = T.whVorhanden;
      const host = info.eigene_ip || location.hostname;
      // seit 0.96 über https: -k nimmt das eigene Zertifikat an, --pinnedpubkey prüft dafür genau diesen Schlüssel
      const beispiel = tls.an
        ? `curl -X POST https://${host}:${r.port}/meldung -k \\\n  --pinnedpubkey "${tls.kennung.pin}" \\\n  -H "Authorization: Bearer ${r.token}" \\\n  -H "Content-Type: application/json" \\\n  -d '{"text": "Hallo", "dauer": 60, "stil": "info"}'`
        : `curl -X POST http://${host}:${r.port}/meldung \\\n  -H "Authorization: Bearer ${r.token}" \\\n  -H "Content-Type: application/json" \\\n  -d '{"text": "Hallo", "dauer": 60, "stil": "info"}'`;
      $("#whErg").innerHTML = `<p>${esc(T.whEinmal)}</p><pre>${esc(r.token)}</pre><p class="leise">${esc(T.whBeispiel)}</p><pre>${esc(beispiel)}</pre>`
        + (tls.an ? `<p class="leise">${esc(T.whHttps)}</p>` : "");
    }, null);
  };
}

// „Abschalten ohne Zuschauer“ (seit 0.31.1 unter Einstellungen → System → Leistung)
// Videos umwandeln (seit 0.72): global, deshalb hier unter System › Zustand (UI-Regel, Entscheidungsbaum Punkt 3)
function umwandelnKarte(inhalt) {
  const S = T.mt;
  inhalt.innerHTML = `<div class="karte"><h2>${esc(S.umwandelnKarte)}</h2><p class="leise">${esc(S.umwandelnKarteText)}</p>
      <div class="zeile"><label>${schalter("umwandeln", E.mediathek.umwandeln)} ${esc(S.umwandelnSchalter)}</label></div>
      <div class="zeile"><button class="knopf haupt" id="okUmw">${esc(T.speichern)}</button></div></div>`;
  $("#okUmw").onclick = (e) => speichernE({ mediathek: { umwandeln: inhalt.querySelector("[name=umwandeln]").checked } }, e.target);
}
// Kompakt-Image für den Pi (seit 0.86): Hostname und Streammodus – Betrieb, also System › Zustand (UI-Regel Punkt 5)
async function kompaktKarte(inhalt) {
  if (!KOMPAKT) { inhalt.innerHTML = ""; return; }
  const S = T.kp, k = await holen("/api/kompakt");
  const dr = k.drosselung || {}, n = (l) => (l || []).map((x) => S.drossel[x] || x).join(", ");
  inhalt.innerHTML = `<div class="karte"><h2>${esc(S.titel)}</h2><p class="leise">${esc(S.text)}</p>
      <h3>${esc(S.netzwerk)}</h3>
      <div class="zeile"><label for="kpHost">${esc(S.hostname)}</label><input id="kpHost" value="${esc(k.hostname)}" maxlength="63" autocapitalize="off" spellcheck="false"></div>
      <p class="leise">${esc(S.hostnameText(k.hostname))}</p>
      <h3>${esc(S.stream)}</h3>
      <div class="zeile"><label>${schalter("kpStream", k.streammodus)} ${esc(S.streamSchalter)}</label></div>
      <p class="warn">⚠ ${esc(S.streamHinweis)}</p>
      <div class="zeile"><button class="knopf haupt" id="kpOk">${esc(T.speichern)}</button></div>
      <h3>${esc(S.zustand)}</h3>
      <p>${esc(k.uhr_abgeglichen ? S.uhrOk : S.uhrNicht)}</p>
      <p class="${dr.jetzt && dr.jetzt.length ? "schlecht" : dr.seit_start && dr.seit_start.length ? "warn" : ""}">${esc(
        dr.jetzt && dr.jetzt.length ? S.drosselJetzt(n(dr.jetzt)) : dr.seit_start && dr.seit_start.length ? S.drosselWar(n(dr.seit_start)) : k.drosselung ? S.drosselOk : S.drosselUnbekannt)}</p></div>`;
  $("#kpOk").onclick = (e) => aktion(e.target, async () => {
    const neu = { streammodus: inhalt.querySelector("[name=kpStream]").checked };
    const h = $("#kpHost").value.trim().toLowerCase();
    if (h !== k.hostname) neu.hostname = h;
    await senden("/api/kompakt", neu);
    E.streammodus = neu.streammodus;
  }, S.gespeichert);
}
// Netzwerk des Kompakt-Images (seit 0.98): Heimnetz oder eigenes WLAN (Inselbetrieb). Vor dem Umstellen steht da, wie man
// die Verwaltung danach erreicht; klappt der neue Weg nicht, bleibt der Pi beim alten (kompakt.py netz_wechseln).
async function netzwerkSeite(inhalt) {
  const S = T.nw;
  if (!KOMPAKT) { inhalt.innerHTML = `<div class="karte"><p>${esc(S.nurKompakt)}</p></div>`; return; }
  const [n, k] = await Promise.all([holen("/api/kompakt/netzwerk"), holen("/api/kompakt")]);
  const insel = n.modus === "insel", darf = ROLLE === "verwalten";
  const quelle = insel ? (n.uhr.unbekannt ? S.uhrUnbekannt : S.quelle[n.uhr.quelle] || "") : k.uhr_abgeglichen ? T.kp.uhrOk : T.kp.uhrNicht;
  inhalt.innerHTML = `<div class="karte"><h2>${esc(S.titel)}</h2>
      <p><b>${esc(insel ? S.istInsel(n.ssid) : S.istHeimnetz)}</b></p>
      ${n.fehler ? `<p class="schlecht">${esc(S.fehler[n.fehler] || n.fehler)}</p>` : ""}
      <div class="zeile"><label><input type="radio" name="nwModus" value="heimnetz" ${insel ? "" : "checked"}> ${esc(S.heimnetz)}</label></div>
      <p class="leise">${esc(S.heimnetzText)}</p>
      <div class="zeile"><label><input type="radio" name="nwModus" value="insel" ${insel ? "checked" : ""} ${n.wlan || insel ? "" : "disabled"}> ${esc(S.insel)}</label></div>
      <p class="leise">${esc(n.wlan || insel ? S.inselText : S.keinWlan)}</p>
      <div id="nwInsel"><div class="zeile"><label for="nwName">${esc(S.name)}</label><input type="text" id="nwName" value="${esc(n.ssid || n.ssid_vorschlag)}" maxlength="32" autocapitalize="off" spellcheck="false"></div>
        <div class="zeile"><label for="nwPw">${esc(S.passwort)}</label><input type="text" id="nwPw" value="${insel ? "" : esc(n.vorschlag)}" placeholder="${insel ? esc(S.unveraendert) : ""}" maxlength="63" autocapitalize="off" autocomplete="off" spellcheck="false">
          ${insel ? `<button class="knopf" id="nwNeu">${esc(S.neuesPw)}</button>` : ""}</div>
        <p class="leise">${esc(S.passwortText)}</p></div>
      <div id="nwHeim"><div class="zeile"><label for="nwWlan">${esc(S.wlan)}</label><input type="text" id="nwWlan" maxlength="32" autocapitalize="off" spellcheck="false"></div>
        <div class="zeile"><label for="nwWlanPw">${esc(S.wlanPw)}</label><input type="password" id="nwWlanPw" maxlength="63" autocomplete="off"></div>
        <p class="leise">${esc(S.wlanText)}</p></div>
      <div class="zeile"><button class="knopf haupt" id="nwOk" ${darf ? "" : "disabled"}>${esc(S.umstellen)}</button></div>
      <h3>${esc(S.uhr)}</h3><p>${esc(quelle)}</p></div>`;
  const wahl = () => inhalt.querySelector("[name=nwModus]:checked").value;
  const zeigen = () => {
    $("#nwInsel").hidden = wahl() !== "insel";
    $("#nwHeim").hidden = wahl() !== "heimnetz" || !insel;
    $("#nwOk").hidden = wahl() === "heimnetz" && !insel;
  };
  inhalt.querySelectorAll("[name=nwModus]").forEach((x) => { x.onchange = zeigen; });
  zeigen();
  if (insel) $("#nwNeu").onclick = () => { $("#nwPw").value = n.vorschlag; };
  $("#nwOk").onclick = (e) => {
    const nachInsel = wahl() === "insel", name = $("#nwName").value.trim(), pw = $("#nwPw").value;
    if (!confirm(nachInsel ? S.frageInsel(name, pw || S.unveraendert) : S.frageHeimnetz(k.hostname))) return;
    aktion(e.target, async () => {
      await senden("/api/kompakt/netzwerk", nachInsel ? { modus: "insel", ssid: name, passwort: pw }
        : { modus: "heimnetz", wlan: $("#nwWlan").value.trim(), wlan_passwort: $("#nwWlanPw").value });
      // die Verbindung bricht gleich ab: der neue Weg bleibt auf der Seite stehen
      inhalt.innerHTML = `<div class="karte"><h2>${esc(S.laeuft)}</h2><p class="nw-weg">${esc(nachInsel ? S.wegInsel(name, pw || S.unveraendert) : S.wegHeimnetz(k.hostname))}</p></div>`;
    }, null);
  };
}
function abschaltenKarte(inhalt) {
  inhalt.innerHTML = `<div class="karte"><h2>${esc(T.abschaltenTitel)}</h2>
      <div class="zeile"><label>${esc(T.abschalten)}</label><input type="number" id="abschalten" value="${E.stream.abschalten_s}" min="10" max="3600"></div>
      <div class="zeile"><button class="knopf haupt" id="okAbs">${esc(T.speichern)}</button></div></div>`;
  $("#okAbs").onclick = (e) => speichernE({ stream: { abschalten_s: Number($("#abschalten").value) } }, e.target);
}

async function verbindung(inhalt, teil = "ha") {
  const info = await holen("/api/ha/einrichtung");
  // Ohne erreichbares HA kennt der Dienst seine IP nicht: dann die Adresse aus dem Browser (bei Docker die des Hosts,
  // die HA ohnehin sieht), sofern sie eine IPv4-Adresse ist – sonst ein Platzhalter
  if (!info.eigene_ip && /^\d{1,3}(\.\d{1,3}){3}$/.test(location.hostname)) info.eigene_ip = location.hostname;
  const ip = info.eigene_ip || T.ipPlatzhalter;
  const yaml = `homeassistant:
  auth_providers:
    - type: trusted_networks
      trusted_networks:
        - ${ip}/32
      trusted_users:
        ${ip}/32: ${T.benutzerIdPlatzhalter}
      allow_bypass_login: true
    - type: homeassistant`;
  const B = E.benachrichtigung;
  inhalt.innerHTML = `<div class="karte" data-teil="ha">
      <div class="zeile"><label>${esc(T.haUrl)}</label><input type="url" id="url" value="${esc(E.ha.url)}"></div>
      <div class="zeile"><button class="knopf haupt" id="ok">${esc(T.speichern)}</button><button class="knopf" id="test">${esc(T.testen)}</button></div>
      <p id="testErg"></p></div>
    <div class="karte" data-teil="allgemein"><h2>${esc(T.standort)}</h2>
      <div class="zeile"><input type="text" id="ortText" placeholder="${esc(T.ortSuche)}" value="${esc(E.standort.name || "")}">
        <button class="knopf" id="ortSuchen">${esc(T.suchen)}</button></div>
      <div id="orte"></div>
      <div class="zeile"><input type="number" step="0.0001" id="breite" value="${E.standort.breite}" aria-label="${esc(T.breite)}">
        <input type="number" step="0.0001" id="laenge" value="${E.standort.laenge}" aria-label="${esc(T.laenge)}">
        <button class="knopf" id="ausHA">${esc(T.standortAusHA)}</button><button class="knopf haupt" id="okOrt">${esc(T.speichern)}</button></div></div>
    <div class="karte" data-teil="allgemein"><h2>${esc(T.zeitTitel)}</h2><p class="leise">${esc(T.zeitText)}</p>
      <div class="zeile"><label>${esc(T.ntpServer)}</label><input type="text" id="ntp" value="${esc(E.zeit.ntp)}" placeholder="${esc(T.ntpAuto)}"></div>
      <div class="zeile"><label>${esc(T.zeitzone)}</label><select id="zone" class="breit"><option value="">${esc(T.systemZone)}</option></select></div>
      <div class="zeile"><button class="knopf haupt" id="okZeit">${esc(T.speichern)}</button><span class="leise" id="zeitStand"></span></div></div>
    <div class="karte" data-teil="benachrichtigung"><h2>${esc(T.bnTitel)}</h2><p class="leise">${esc(T.bnText)}</p>
      <h3>${esc(T.bnTelegram)}</h3>
      <div class="zeile"><label><input type="checkbox" id="bnTgAktiv" ${B.telegram.aktiv ? "checked" : ""}> ${esc(T.bnAktiv)}</label></div>
      <div class="zeile"><label>${esc(T.bnBotToken)}</label><input type="password" id="bnTgToken" value="${esc(B.telegram.token)}" autocomplete="off"></div>
      <div class="zeile"><label>${esc(T.bnChatId)}</label><input type="text" id="bnTgChat" value="${esc(B.telegram.chat_id)}"></div>
      <p class="leise">${esc(T.bnTgSatz)} ${anbieterLink("telegram_botfather", T.bnTgLinkBot)} · ${anbieterLink("telegram_anleitung", T.bnTgLinkAnleitung)}</p>
      <div class="zeile"><button class="knopf" id="bnTgTest">${esc(T.bnTesten)}</button></div><div id="bnTgVorschau"></div>
      <h3>${esc(T.bnEmail)}</h3>
      <div class="zeile"><label><input type="checkbox" id="bnEmAktiv" ${B.email.aktiv ? "checked" : ""}> ${esc(T.bnAktiv)}</label></div>
      <div class="zeile"><label>${esc(T.bnServer)}</label><input type="text" id="bnEmServer" value="${esc(B.email.server)}">
        <input type="number" id="bnEmPort" min="1" max="65535" value="${B.email.port}" aria-label="${esc(T.bnPort)}"></div>
      <div class="zeile"><label>${esc(T.bnBenutzer)}</label><input type="text" id="bnEmBenutzer" value="${esc(B.email.benutzer)}" autocomplete="off"></div>
      <div class="zeile"><label>${esc(T.bnPasswort)}</label><input type="password" id="bnEmPw" value="${esc(B.email.passwort)}" autocomplete="new-password"></div>
      <div class="zeile"><label>${esc(T.bnEmpfaenger)}</label><input type="text" id="bnEmAn" value="${esc(B.email.empfaenger)}"></div>
      ${erweitert(T.erweitert, `
      <div class="zeile"><label>${esc(T.bnSicherheit)}</label><select id="bnEmSich">${["starttls", "ssl", "keine"].map((v) =>
        `<option value="${v}" ${B.email.sicherheit === v ? "selected" : ""}>${v === "keine" ? "–" : v.toUpperCase()}</option>`).join("")}</select></div>
      <div class="zeile"><label>${esc(T.bnAbsender)}</label><input type="text" id="bnEmVon" value="${esc(B.email.absender)}"></div>`)}
      <div class="zeile"><button class="knopf" data-test="email">${esc(T.bnTest)}</button></div>
      <h3>${esc(T.bnHA)}</h3>
      <div class="zeile"><label><input type="checkbox" id="bnHaAktiv" ${B.ha.aktiv ? "checked" : ""}> ${esc(T.bnAktiv)}</label></div>
      <div class="zeile"><label>${esc(T.bnDienst)}</label><input type="text" id="bnHaDienst" value="${esc(B.ha.dienst)}" placeholder="notify.notify"></div>
      <div class="zeile"><button class="knopf" data-test="ha">${esc(T.bnTest)}</button></div>
      <h3>${esc(T.bnEreignisse)}</h3>
      ${Object.keys(T.bnEr).filter((k) => k !== "hardware" || KOMPAKT).map((k) => `<div class="zeile"><label><input type="checkbox" data-er="${k}" ${B.ereignisse[k] ? "checked" : ""}> ${esc(T.bnEr[k])}</label></div>`).join("")}
      <div class="zeile"><button class="knopf haupt" id="bnOk">${esc(T.speichern)}</button></div><div id="bnLetzte" class="leise"></div></div>
    <div class="karte" data-teil="ha"><h2>${esc(T.anleitung)}</h2>${T.anleitungText(info.eigene_ip).map((z) => `<p>${esc(z)}</p>`).join("")}
      <pre>${esc(yaml)}</pre><p>${esc(T.anleitungEnde)}</p></div>
    ${EIGEN ? `<div class="karte" data-teil="zugang"><h2>${esc(T.verwaltungTitel)}</h2>
      <div class="zeile"><label>${esc(T.pwAlt)}</label><input type="password" id="pwAlt" autocomplete="current-password"></div>
      <div class="zeile"><label>${esc(T.pwNeu)}</label><input type="password" id="pwNeu" autocomplete="new-password" minlength="8"></div>
      <div class="zeile"><button class="knopf haupt" id="pwOk">${esc(T.pwAendern)}</button>
        <form method="post" action="/abmelden"><button class="knopf" type="submit">${esc(T.abmelden)}</button></form></div></div>` : ""}`;
  const bnDaten = () => ({ benachrichtigung: {
    telegram: { aktiv: $("#bnTgAktiv").checked, token: $("#bnTgToken").value.trim(), chat_id: $("#bnTgChat").value.trim() },
    email: { aktiv: $("#bnEmAktiv").checked, server: $("#bnEmServer").value.trim(), port: Number($("#bnEmPort").value),
      sicherheit: $("#bnEmSich").value, benutzer: $("#bnEmBenutzer").value.trim(), passwort: $("#bnEmPw").value,
      absender: $("#bnEmVon").value.trim(), empfaenger: $("#bnEmAn").value.trim() },
    ha: { aktiv: $("#bnHaAktiv").checked, dienst: $("#bnHaDienst").value.trim() || "notify.notify" },
    ereignisse: Object.fromEntries([...inhalt.querySelectorAll("[data-er]")].map((x) => [x.dataset.er, x.checked])) } });
  $("#bnOk").onclick = (e) => speichernE(bnDaten(), e.target);
  for (const k of inhalt.querySelectorAll("[data-test]")) {
    k.onclick = (e) => aktion(e.target, async () => {          // erst speichern, dann mit den gespeicherten Daten testen
      E = (await senden("/api/einstellungen", bnDaten())).einstellungen;
      await senden("/api/benachrichtigung/test", { kanal: k.dataset.test });
    }, T.bnTestOk);
  }
  // seit 0.88 (UI-Regel Punkt 20): Telegram testen – Bot und Chat als Vorschau, dann die Testnachricht
  $("#bnTgTest").onclick = async (e) => {
    const v = $("#bnTgVorschau"); v.innerHTML = `<p class="leise">${esc(T.laedt)}</p>`; e.target.disabled = true;
    try {
      E = (await senden("/api/einstellungen", bnDaten())).einstellungen;
      const r = (await senden("/api/benachrichtigung/testen", {})).telegram;
      v.innerHTML = `<p class="gut">✓ ${esc(T.bnTgOk(r.bot, r.bot_name, r.chat))}</p>`;
    } catch (f) { v.innerHTML = `<p class="schlecht">✗ ${esc(f.message)}</p>`; }
    finally { e.target.disabled = false; }
  };
  holen("/api/status").then((s) => {
    const l = s.benachrichtigung || [];
    if (l.length) $("#bnLetzte").textContent = T.bnLetzte + ": " + l.slice(0, 3).map((x) => `${x.zeit} ${x.betreff}` +
      Object.entries(x.ergebnis).map(([k, f]) => ` · ${k} ${f ? "✗ " + f : "✓"}`).join("")).join(" | ");
  }).catch(() => {});
  if (EIGEN) $("#pwOk").onclick = (e) => aktion(e.target, async () => {
    const r = await fetch("/verwaltung/passwort", { method: "POST", credentials: "same-origin",
      headers: { "X-SignageCast": "1", "Content-Type": "application/json" },
      body: JSON.stringify({ alt: $("#pwAlt").value, neu: $("#pwNeu").value }) });
    const d = await r.json();
    if (!d.ok) throw new Error(d.fehler);
    $("#pwAlt").value = ""; $("#pwNeu").value = ""; hinweiseZeichnen();
  }, T.pwGeaendert);
  const test = async () => {
    const r = await holen("/api/ha/test");
    $("#testErg").innerHTML = r.ok ? `<span class="gut">${esc(T.testOk(r.version))}</span> · ${esc(r.ort || "")}` : `<span class="schlecht">${esc(T.haFehler[r.code] ? T.haFehler[r.code] + (r.detail ? ": " + r.detail : "") : r.fehler)}</span>`;
    return r;
  };
  $("#ok").onclick = (e) => aktion(e.target, async () => { const d = await senden("/api/einstellungen", { ha: { url: $("#url").value } }); E = d.einstellungen; ENTITAETEN = null; await test(); });
  $("#test").onclick = (e) => aktion(e.target, test, null);
  $("#ausHA").onclick = (e) => aktion(e.target, async () => {
    const r = await test(); if (!r.ok) throw new Error(r.fehler);
    $("#breite").value = r.breite; $("#laenge").value = r.laenge;
  }, null);
  holen("/api/zeitzonen").then((z) => {
    $("#zone").options[0].textContent = `${T.systemZone} (${z.system})`;
    for (const n of z.zeitzonen) $("#zone").add(new Option(n, n, false, n === E.zeit.zeitzone));
  }).catch(() => {});
  const zeitStand = async () => {
    const s = await holen("/api/status"), z = s.zeit_quelle || {};
    $("#zeitStand").textContent = (z.host_synchronisiert && !z.korrektur ? hostSync() + " · " : z.korrektur ? T.hostNichtSync + " · " : "") +
      (z.server ? `${z.server}: ${T.abweichung} ${z.abweichung_s ?? "?"} s · ${z.gemessen || ""}${z.fehler ? " · " + meldungText(z.fehler_m, z.fehler) : ""}` : "");
  };
  zeitStand();
  $("#okZeit").onclick = (e) => aktion(e.target, async () => {
    const d = await senden("/api/einstellungen", { zeit: { ntp: $("#ntp").value.trim(), zeitzone: $("#zone").value } });
    E = d.einstellungen; setTimeout(() => zeitStand().catch(() => {}), 5000);
  });
  $("#okOrt").onclick = (e) => speichernE({ standort: { breite: Number($("#breite").value), laenge: Number($("#laenge").value), name: $("#ortText").value } }, e.target);
  const ortSuchen = (e) => aktion(e.target, async () => {
    const r = await holen("/api/ort/suche?q=" + encodeURIComponent($("#ortText").value));
    if (!r.ok) throw new Error(r.fehler);
    const ziel = $("#orte"); ziel.innerHTML = "";
    for (const o of r.orte) {
      const z = el(`<div class="zeile eintrag"><span>${esc(o.name)}</span><span class="leise">${o.breite} / ${o.laenge}</span>
        <button class="knopf haupt">${esc(T.uebernehmen)}</button></div>`);
      z.querySelector("button").onclick = (ev) => aktion(ev.target, async () => {
        $("#breite").value = o.breite; $("#laenge").value = o.laenge; $("#ortText").value = o.name.split(",")[0];
        const d = await senden("/api/einstellungen", { standort: { breite: o.breite, laenge: o.laenge, name: o.name.split(",")[0] } });
        E = d.einstellungen; ziel.innerHTML = "";
      }, T.ortGesetzt);
      ziel.appendChild(z);
    }
  }, null);
  $("#ortSuchen").onclick = ortSuchen;
  $("#ortText").onkeydown = (e) => { if (e.key === "Enter") ortSuchen({ target: $("#ortSuchen") }); };
  // Eine Seite je Teil: die übrigen Karten bleiben unsichtbar im DOM (ihre Knöpfe sind schon verbunden)
  for (const k of inhalt.querySelectorAll("[data-teil]")) k.hidden = k.dataset.teil !== teil;
}
async function allgemeinSeite(inhalt) {
  inhalt.innerHTML = `<div id="tAnz"></div><div id="tVerb"></div>`;
  await anzeige($("#tAnz"));
  await verbindung($("#tVerb"), "allgemein");
}

// ---------- Sicherung ----------
// Änderungsprotokoll (seit 0.38): wer hat wann was geändert – Verwaltung, Pult, Webhook, System. Nur Art und Bereich.
// Protokoll-Zeilen (seit 0.66 gemeinsam für Einstellungen → System → Protokoll und den Reiter „Verlauf“ jedes Dings)
function protAktion(x) {
  const P = T.prot, k = x.aktion, m = k.match(/^(stream|radio|player|terminal)_(.+)$/);
  return P.aktion[k] || (m && P.aktion[m[1] + "_*"] ? P.aktion[m[1] + "_*"](m[2]) : k);
}
const protWer = (x) => x.wer === "Verwaltung" ? T.prot.quellen.verwaltung : x.wer;
function protDetail(x) {
  const P = T.prot;
  if (/^bild_/.test(x.aktion)) return x.detail.replace(/: (schwarz|steht)$/, (_, b) => ": " + P.befund[b]);
  if (x.aktion !== "einstellungen") return x.detail;
  return x.detail.split("; ").map((teil) => {
    const m = teil.match(/^layouts\.(neu|geaendert|geloescht): (.*)$/);
    if (m) return `${P.layouts[m[1]]}: ${m[2]}`;
    return teil.split(", ").map((b) => P.bereich[b] || b).join(", ");
  }).join(" · ");
}
function protTabelle(l) {
  const P = T.prot;
  return `<div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th>${esc(P.zeit)}</th><th>${esc(P.wer)}</th><th>${esc(P.was)}</th></tr></thead><tbody>
    ${l.map((x) => `<tr><td class="leise">${esc(x.zeit.slice(0, 16))}</td><td>${esc(protWer(x))}${(P.quellen[x.quelle] || x.quelle) !== protWer(x) ? `<br><span class="leise">${esc(P.quellen[x.quelle] || x.quelle)}</span>` : ""}</td>
      <td>${esc(protAktion(x))}${x.detail ? `<br><span class="leise">${esc(protDetail(x))}</span>` : ""}</td></tr>`).join("")}</tbody></table></div>`;
}
// Reiter „Verlauf“ (seit 0.66): Protokoll eines Dings ("kanal:tv", "geraet:…")
async function verlaufZeichnen(ziel, ding) {
  ziel.innerHTML = `<p class="leise">${esc(T.laedt)}</p>`;
  const d = await holen("/api/protokoll?ding=" + encodeURIComponent(ding));
  ziel.innerHTML = d.eintraege.length ? `<p class="leise">${esc(T.prot.verlaufText)}</p>` + protTabelle(d.eintraege.slice(0, 100))
    : `<p class="leise">${esc(T.prot.verlaufLeer)}</p>`;
}
// „Letzte Änderung“ in Listen (seit 0.66): Zeit aus dem Protokoll, Datum kurz
const zuletztText = (z, ding) => z && z[ding] ? new Date(z[ding].replace(" ", "T")).toLocaleString(ORT(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";

async function protokollSeite(inhalt) {
  const d = await holen("/api/protokoll"), P = T.prot;
  let filter = "", n = 100;
  const zeichnen = () => {
    const l = d.eintraege.filter((x) => !filter || x.quelle === filter);
    inhalt.innerHTML = `<div class="karte"><h2>${esc(P.titel)}</h2><p class="leise">${esc(P.text)}</p>
      <div class="zeile"><label for="prFilter">${esc(P.quelle)}</label><select id="prFilter"><option value="">${esc(P.alle)}</option>
        ${["verwaltung", "pult", "webhook", "system"].map((q) => `<option value="${q}" ${q === filter ? "selected" : ""}>${esc(P.quellen[q])}</option>`).join("")}</select></div>
      ${l.length ? protTabelle(l.slice(0, n)) + (l.length > n ? `<div class="zeile"><button class="knopf" id="prMehr">${esc(P.mehr)}</button></div>` : "")
        : `<p class="leise">${esc(P.leer)}</p>`}</div>
      <div class="karte"><h2>${esc(T.wg.einstTitel)}</h2><p class="leise">${esc(T.wg.einstText)} <a href="#wiedergabe">${esc(T.reiter.wiedergabe)}</a></p>
        <div class="zeile"><label>${esc(T.wg.einstAn)}</label>${schalter("wgAn", E.wiedergabe.an)}</div>
        <div class="zeile"><label for="wgTage">${esc(T.wg.tage)}</label><input type="number" id="wgTage" min="1" max="3650" value="${E.wiedergabe.tage}" class="b80"></div>
        ${ROLLE === "verwalten" ? `<div class="zeile"><button class="knopf haupt" id="wgOk">${esc(T.speichern)}</button></div>` : ""}</div>`;
    if ($("#wgOk")) $("#wgOk").onclick = (e) => speichernE({ wiedergabe: { an: inhalt.querySelector("[name=wgAn]").checked,
                                                                          tage: Math.max(1, Math.min(3650, Number($("#wgTage").value) || 90)) } }, e.target);   // seit 0.84
    $("#prFilter").onchange = (e) => { filter = e.target.value; n = 100; zeichnen(); };
    if ($("#prMehr")) $("#prMehr").onclick = () => { n += 200; zeichnen(); };
  };
  zeichnen();
}

// KI-Assistenten im Heimnetz (seit 0.40): Computer verbinden (Datei für Claude Desktop, Befehl/Link für Claude Code,
// Cursor, VS Code) und wieder entfernen. Der Schlüssel wird nur direkt nach dem Verbinden gezeigt.
// ---------- Fernstandorte (seit 0.41; seit 0.42 einfach per Anmelde-Link) ----------
async function fernSeite(inhalt) {
  const F = T.fern, FL = F.link;
  let d = await holen("/api/fernnetz"), pruefung = null, link = "", timer = null, wahl = null;
  const PVE = "lxc.cgroup2.devices.allow: c 10:200 rwm\nlxc.mount.entry: /dev/net/tun dev/net/tun none bind,create=file";
  const neu = async () => { d = await holen("/api/fernnetz"); zeichnen(); };
  const beobachten = (bis) => { clearInterval(timer); timer = setInterval(async () => {
    if (!document.body.contains(inhalt.firstElementChild)) { clearInterval(timer); return; }
    d = await holen("/api/fernnetz"); if (bis(d)) { clearInterval(timer); link = ""; } zeichnen(); }, 3000); };
  const kopierFeld = (text, zeilen) => `<div class="zeile"><textarea readonly rows="${zeilen}" class="mono">${esc(text)}</textarea>
      <button class="knopf" data-kopieren>${esc(F.kopieren)}</button></div>`;
  const linkHtml = () => {
    const h = d.hier, e = d.einrichtung || {};
    let x = `<h3>${esc(FL.s1)}</h3>`;
    if (!h) {
      if (!d.einrichten_moeglich) x += `<p class="leise">${esc(FL.container)}</p>`;
      else if (e.phase === "laeuft") x += `<p>${esc(FL.laeuft)}</p>`;
      else {
        if (e.phase === "fehler") x += `<p class="schlecht">⚠ ${esc(FL.fehler[e.meldung] || e.meldung)}</p>` + (e.meldung === "kein_tun" || !d.tun ? kopierFeld(PVE.replace(/^/gm, "") + "\n# /etc/pve/lxc/<ID>.conf, dann: pct reboot <ID>", 4) : "");
        else if (!d.tun) x += `<p class="leise">${esc(FL.fehler.kein_tun)}</p>` + kopierFeld(PVE + "\n# /etc/pve/lxc/<ID>.conf, dann: pct reboot <ID>", 4);
        x += `<div class="zeile"><button class="knopf haupt" id="fnEinrichten">${esc(FL.einrichten)}</button></div><p class="leise">${esc(FL.einrichtenText)}</p>`;
      }
      return x;
    }
    x += `<p class="gut">✓ Tailscale ${esc(e.version || "")}</p><h3>${esc(FL.s2)}</h3>`;
    if (!h.laeuft) {
      const url = link || h.url;
      x += `<div class="zeile"><button class="knopf haupt" id="fnVerbinden">${esc(FL.verbinden)}</button></div><p class="leise">${esc(FL.verbindenText)}</p>`
        + (url ? `<p><a class="knopf" href="${esc(url)}" target="_blank" rel="noopener">${esc(FL.oeffnen)}</a> <span class="leise">${esc(FL.wartet)}</span></p>` : "");
      return x;
    }
    x += `<p class="gut">✓ ${esc(FL.verbunden(h.name, h.ip, h.konto))}</p><h3>${esc(FL.s3)}</h3>`;
    x += d.fernnetz.art === "link" && d.fernnetz.server === h.ip
      ? `<p class="gut">✓ ${esc(FL.an)}</p><div class="zeile"><button class="knopf" id="fnPruefen">${esc(F.pruefen)}</button><button class="knopf" id="fnAus">${esc(FL.aus)}</button></div>`
      : `<div class="zeile"><button class="knopf haupt" id="fnEin">${esc(FL.einschalten)}</button></div>`;
    return x;
  };
  const zeichnen = () => {
    const k = d.fernnetz, art = wahl || (k.art === "aus" ? "link" : k.art);
    inhalt.innerHTML = `<div class="karte"><h2>${esc(F.titel)}</h2><p class="leise">${esc(F.text)}</p>
        <p><a href="https://github.com/thefrozn/signagecast/blob/main/docs/REMOTE.md" target="_blank" rel="noopener">${esc(F.anleitung)}</a></p>
        ${d.userspace ? `<p class="schlecht">⚠ ${esc(F.userspace)}</p>` : ""}
        <div class="zeile"><label for="fnArt">${esc(F.art)}</label><select id="fnArt">${["link", "tailscale", "headscale", "aus"].map((a) =>
          `<option value="${a}" ${a === art ? "selected" : ""}>${esc(F.arten[a])}</option>`).join("")}</select></div>
        ${art === "link" ? linkHtml() : art === "aus" ? `<div class="zeile"><button class="knopf haupt" id="fnSpeichern">${esc(T.speichern)}</button></div>` : `
          <div class="zeile"><label for="fnServer">${esc(F.server)}</label><input type="text" id="fnServer" value="${esc(k.server)}" placeholder="100.64.0.1" inputmode="decimal"></div>
          <p class="leise">${esc(F.serverText)}${d.tailnet_ip && d.tailnet_ip !== k.server ? ` <button class="knopf klein" id="fnVorschlag">${esc(F.vorschlag(d.tailnet_ip))}</button>` : ""}</p>
          <div data-fn="tailscale" ${art === "tailscale" ? "" : "hidden"}>
            <div class="zeile"><label for="fnCid">${esc(F.clientId)}</label><input type="text" id="fnCid" value="${esc(k.client_id)}" autocomplete="off"></div>
            <div class="zeile"><label for="fnCsec">${esc(F.clientSecret)}</label><input type="password" id="fnCsec" value="${esc(k.client_secret)}" autocomplete="new-password"></div>
            <p class="leise">${esc(F.clientText)} ${anbieterLink("tailscale_oauth", F.linkOauth)} · ${anbieterLink("tailscale_anleitung", F.linkOauthAnleitung)}</p></div>
          <div data-fn="headscale" ${art === "headscale" ? "" : "hidden"}>
            <div class="zeile"><label for="fnUrl">${esc(F.url)}</label><input type="text" id="fnUrl" value="${esc(k.url)}" placeholder="https://headscale.example.org"></div>
            <div class="zeile"><label for="fnKey">${esc(F.apiKey)}</label><input type="password" id="fnKey" value="${esc(k.api_key)}" autocomplete="new-password"></div>
            <p class="leise">${esc(F.apiSatz)} <code>${esc(F.apiText)}</code> ${anbieterLink("headscale_apikey", F.linkHeadscale)}</p>
            <div class="zeile"><label for="fnBen">${esc(F.benutzer)}</label><input type="text" id="fnBen" value="${esc(k.benutzer)}" inputmode="numeric"></div></div>
          <div class="zeile"><label for="fnTag">${esc(F.tag)}</label><input type="text" id="fnTag" value="${esc(k.tag)}"></div>
          <p class="leise">${esc(F.tagText)}</p>
          <div class="zeile"><button class="knopf haupt" id="fnSpeichern">${esc(T.speichern)}</button>
            ${k.art === art && k.server ? `<button class="knopf" id="fnPruefen">${esc(F.pruefen)}</button>` : ""}</div>`}
        ${pruefung ? `<p class="gut">✓ ${esc(F.geprueft(pruefung.geraete, pruefung.server_name))}</p>` : ""}</div>
      ${art !== "aus" ? `<div class="karte"><h2>${esc(F.regel)}</h2><p class="leise">${esc(F.regelText)}</p>
        ${kopierFeld(JSON.stringify(d.regel, null, 2), 12)}
        ${art !== "headscale" ? `<p><a href="${ANBIETER.tailscale_acl}" target="_blank" rel="noopener">${esc(F.editor)}</a></p>` : ""}</div>` : ""}`;
    $("#fnArt").onchange = () => { wahl = $("#fnArt").value; pruefung = null; zeichnen(); };
    inhalt.querySelectorAll("[data-kopieren]").forEach((b) => { b.onclick = async () => {
      const t = b.parentElement.querySelector("textarea"); t.select();
      try { await navigator.clipboard.writeText(t.value); } catch (_) { document.execCommand("copy"); }
      b.textContent = F.kopiert; setTimeout(() => { b.textContent = F.kopieren; }, 2000); }; });
    if ($("#fnVorschlag")) $("#fnVorschlag").onclick = () => { $("#fnServer").value = d.tailnet_ip; };
    if ($("#fnEinrichten")) $("#fnEinrichten").onclick = (e) => aktion(e.target, async () => {
      await senden("/api/updates/anfrage", { aktion: "tailscale" });
      d.einrichtung = { phase: "laeuft" }; zeichnen();
      beobachten((x) => x.hier || (x.einrichtung && x.einrichtung.phase === "fehler"));
    }, null);
    if ($("#fnVerbinden")) $("#fnVerbinden").onclick = (e) => {
      const fenster = window.open("about:blank", "_blank");          // im Klick öffnen – sonst blockiert der Browser
      aktion(e.target, async () => {
        const h = (await senden("/api/fernnetz/anmelden", {})).hier;
        link = h.url || "";
        if (fenster) { if (link) fenster.location = link; else fenster.close(); }
        d.hier = h; zeichnen();
        beobachten((x) => x.hier && x.hier.laeuft);
      }, null).then(() => { if (fenster && !link) try { fenster.close(); } catch (_) { /* egal */ } });
    };
    const speichern = async (daten) => { const r = await senden("/api/fernnetz", daten); d.fernnetz = r.fernnetz; d.regel = r.regel; wahl = null; pruefung = null; zeichnen(); };
    if ($("#fnEin")) $("#fnEin").onclick = (e) => aktion(e.target, () => speichern({ art: "link" }));
    if ($("#fnAus")) $("#fnAus").onclick = (e) => aktion(e.target, () => speichern({ art: "aus" }));
    if ($("#fnSpeichern")) $("#fnSpeichern").onclick = (e) => aktion(e.target, () => speichern(art === "aus" ? { art: "aus" } : {
      art, server: $("#fnServer").value.trim(), tag: $("#fnTag").value.trim(), client_id: $("#fnCid").value.trim(), client_secret: $("#fnCsec").value,
      url: $("#fnUrl").value.trim(), api_key: $("#fnKey").value, benutzer: $("#fnBen").value.trim() }));
    if ($("#fnPruefen")) $("#fnPruefen").onclick = (e) => aktion(e.target, async () => {
      pruefung = (await senden("/api/fernnetz/pruefen", {})).pruefung; zeichnen(); }, null);
  };
  zeichnen();
  if ((d.einrichtung || {}).phase === "laeuft") beobachten((x) => x.hier || (x.einrichtung && x.einrichtung.phase !== "laeuft"));
}

// seit 0.65 zwei Teile: "einrichten" (Einstellungen → KI-Assistenten) und "zugaenge" (Liste unter Konten & Zugang)
async function kiSeite(inhalt, teil = "einrichten") {
  const K = T.ki;
  let d = await holen("/api/ki"), ergebnis = null;
  const lokal = /^(localhost|127\.|\[?::1)/.test(location.hostname);
  let adresse = (!lokal && location.hostname) || d.eigene_ip || "";
  if (adresse.includes(":") && !adresse.startsWith("[")) adresse = `[${adresse}]`;
  const b64 = (t) => btoa(String.fromCharCode(...new TextEncoder().encode(t)));
  const laden = (e) => herunterladen("/api/ki/datei", { id: e.id }, e.datei, "application/octet-stream");   // seit 0.40.1
  const feld = (wert, zeilen) => `<div class="zeile"><textarea readonly rows="${zeilen || 2}" class="mono">${esc(wert)}</textarea>
      <button class="knopf" data-kopieren>${esc(K.kopieren)}</button></div>`;
  const ergebnisHtml = (e) => {
    if (!e) return "";
    let h = `<div class="karte"><h2>✓ ${esc(K.fertig(e.name))}</h2>`;
    if (e.art === "desktop") {
      h += `<ol>${K.desktop.map((s) => `<li>${esc(s)}</li>`).join("")}</ol><p class="leise">🔒 ${esc(K.desktopSicher)}</p>
        <div class="zeile"><button class="knopf" id="kiNochmal">${esc(K.nochmal)}</button></div>`;
    } else {
      const kopf = { Authorization: "Bearer " + e.schluessel };
      if (e.art === "code") {
        h += `<p>${esc(K.befehl)}</p>` + feld(`claude mcp add --transport http signagecast ${e.url} --header "Authorization: Bearer ${e.schluessel}"`, 3);
      } else if (e.art === "cursor") {
        const cfg = { url: e.url, headers: kopf };
        h += `<div class="zeile"><a class="knopf haupt" href="cursor://anysphere.cursor-deeplink/mcp/install?name=signagecast&config=${encodeURIComponent(b64(JSON.stringify(cfg)))}">${esc(K.link)}</a></div>
          <p class="leise">${esc(K.linkText)}</p>` + feld(JSON.stringify({ mcpServers: { signagecast: cfg } }, null, 1), 6);
      } else {
        const cfg = { type: "http", url: e.url, headers: kopf };
        h += `<p>${esc(K.befehl)}</p>` + feld(`code --add-mcp '${JSON.stringify(Object.assign({ name: "signagecast" }, cfg))}'`, 3)
          + `<p class="leise">${esc(K.vscodeWin)}</p>` + feld(JSON.stringify({ servers: { signagecast: cfg } }, null, 1), 6);
      }
      h += `<p class="warn">⚠ ${esc(K.einmal)}</p><p class="leise">${esc(K.unverschluesselt)}</p>`;
    }
    return h + `</div>`;
  };
  const zeichnen = () => {
    const c = d.computer;
    const liste = `<div class="karte"><h2>${esc(teil === "zugaenge" ? T.zg.ki : K.liste)}</h2>
        ${c.length ? `<div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th>${esc(K.name)}</th><th>${esc(K.programm)}</th><th>${esc(K.zuletzt)}</th><th></th></tr></thead><tbody>
          ${c.map((x) => `<tr><td><b>${esc(x.name)}</b><br><span class="leise">${esc(x.erstellt)}</span></td><td>${esc(K.arten[x.art] || x.art)}<br><span class="leise">${esc(K.rechte[x.recht])}</span></td>
            <td>${x.wartet ? `<span class="leise">${esc(K.wartet)}</span>` : x.abgelaufen ? `<span class="schlecht">${esc(K.abgelaufen)}</span>`
              : `${esc(x.zuletzt || K.nie)}${x.ip ? `<br><span class="leise">${esc(x.ip)}</span>` : ""}`}</td>
            <td><button class="knopf gefahr" data-weg="${esc(x.id)}">${esc(K.entfernen)}</button></td></tr>`).join("")}</tbody></table></div>`
          : `<p class="leise">${esc(K.keine)}</p>`}</div>`;
    inhalt.innerHTML = teil === "zugaenge" ? liste : `<div class="karte"><h2>${esc(K.titel)}</h2><p class="leise">${esc(K.text)}</p>
        <p><a href="https://github.com/thefrozn/signagecast/blob/main/docs/MCP.md" target="_blank" rel="noopener">${esc(K.anleitung)}</a></p>
        <p class="leise"><a href="#zugang">${esc(T.zg.kiVerweis(c.length))}</a></p></div>
      ${ergebnisHtml(ergebnis)}
      <div class="karte"><h2>${esc(K.neu)}</h2>
        <div class="zeile"><label for="kiName">${esc(K.name)}</label><input type="text" id="kiName" maxlength="30" placeholder="${esc(K.namePlatz)}"></div>
        <div class="zeile"><label for="kiArt">${esc(K.programm)}</label><select id="kiArt">
          ${["desktop", "code", "cursor", "vscode"].map((a) => `<option value="${a}" ${a === "desktop" && !d.https ? "disabled" : ""}>${esc(K.arten[a])}</option>`).join("")}</select></div>
        ${d.https ? "" : `<p class="leise">${esc(K.keinHttps)}</p>`}
        <div class="zeile"><label for="kiRecht">${esc(K.recht)}</label><select id="kiRecht">
          ${["aendern", "lesen"].map((r) => `<option value="${r}">${esc(K.rechte[r])}</option>`).join("")}</select></div>
        <div class="zeile"><label for="kiAdresse">${esc(K.adresse)}</label><input type="text" id="kiAdresse" value="${esc(adresse)}"></div>
        <p class="leise">${esc(K.adresseText)}</p>
        <div class="zeile"><button class="knopf haupt" id="kiVerbinden">${esc(K.verbinden)}</button></div></div>`;
    if (!d.https && $("#kiArt")) $("#kiArt").value = "code";
    inhalt.querySelectorAll("[data-kopieren]").forEach((k) => {
      k.onclick = async () => {
        const f = k.parentElement.querySelector("textarea");
        f.select();
        try { await navigator.clipboard.writeText(f.value); } catch (_) { document.execCommand("copy"); }
        k.textContent = K.kopiert;
        setTimeout(() => { k.textContent = K.kopieren; }, 2000);
      };
    });
    if ($("#kiNochmal")) $("#kiNochmal").onclick = () => laden(ergebnis);
    inhalt.querySelectorAll("[data-weg]").forEach((k) => {
      k.onclick = () => {
        const x = d.computer.find((y) => y.id === k.dataset.weg);
        if (!x || !confirm(K.entfernenFrage(x.name))) return;
        aktion(k, async () => {
          d.computer = (await senden("/api/ki/entfernen", { id: x.id })).computer;
          if (ergebnis && ergebnis.id === x.id) ergebnis = null;
          zeichnen();
        }, K.entfernt);
      };
    });
    if (teil === "zugaenge") return;
    $("#kiVerbinden").onclick = (e) => aktion(e.target, async () => {
      const name = $("#kiName").value.trim(), art = $("#kiArt").value;
      adresse = $("#kiAdresse").value.trim();
      const r = await senden("/api/ki/neu", { name, art, recht: $("#kiRecht").value, adresse });
      d.computer = r.computer;
      ergebnis = { id: r.id, name: d.computer.find((y) => y.id === r.id).name, art: r.datei ? "desktop" : art, url: r.url, schluessel: r.schluessel, datei: r.datei };
      if (r.datei) laden(ergebnis);
      zeichnen();
      inhalt.scrollIntoView({ behavior: "smooth" });
    }, null);
  };
  zeichnen();
}

// ---------- Einstellungen als Kacheln (seit 0.65, docs/UI-RULES.md Punkt 3) ----------
// Jede Kachel: Symbol, Name, ein Satz, Status in Klartext. Fällt eine Abfrage aus, fehlt nur ihr Status.
async function einstellungenSeite(inhalt) {
  const K = T.ka;
  const nw = KOMPAKT ? await holen("/api/kompakt/netzwerk").catch(() => null) : null;
  const [st, ki, pu, so, fe] = (await Promise.allSettled([holen("/api/status"), holen("/api/ki"), holen("/api/pult"), holen("/api/speicherorte"), holen("/api/fernnetz")]))
    .map((r) => r.status === "fulfilled" ? r.value : null);
  const B = E.benachrichtigung;
  const wege = [B.telegram.aktiv && "Telegram", B.email.aktiv && "E-Mail", B.ha.aktiv && "Home Assistant"].filter(Boolean);
  const zugaenge = 1 + (E.pult.zugaenge || []).length + (ki ? ki.computer.length : 0) + (E.webhook.token ? 1 : 0);   // 1 = Anmeldung an der Verwaltung
  const status = {
    allgemein: [(E.standort || {}).name || "", ""],
    ha: st ? [st.ha.ok ? K.verbunden : K.getrennt, st.ha.ok ? "gut" : "schlecht"] : null,
    benachrichtigung: [wege.length ? wege.join(", ") : K.aus, wege.length ? "gut" : ""],
    zugang: [K.zugaenge(zugaenge), ""],
    ki: ki ? [K.computer(ki.computer.length), ""] : null,
    speicherorte: so ? [K.orte(so.orte.length), ""] : null,
    pult: pu ? [(pu.stimmen[E.pult.stimme] || {}).bereit ? K.stimme : K.keineStimme, ""] : null,
    automatik: [E.suche.aktiv ? K.suche(E.suche.uhrzeit) : K.sucheAus, ""],
    fern: fe ? (fe.tailnet_ip ? [K.verbunden + " · " + fe.tailnet_ip, "gut"] : [K.nichtEingerichtet, ""]) : null,
    netzwerk: nw ? [nw.modus === "insel" ? T.nw.insel : T.nw.heimnetz, ""] : null,
    system: st ? (st.neue_version ? [K.update(st.neue_version), "warn"] : [K.version(st.version), ""]) : null,
  };
  inhalt.innerHTML = `<div class="einst-kacheln">${kachelnDa().map(([k, seiten]) => {
    const [text, stil] = status[k] || ["", ""];
    return `<a class="einst-kachel" href="#${seiten[0]}"><i class="mdi ${SYMBOL[k]}" aria-hidden="true"></i>
      <b>${esc(kachelName(k))}</b><span class="leise">${esc(K.satz[k])}</span>${text ? `<span class="stand ${stil}">${esc(text)}</span>` : ""}</a>`;
  }).join("")}</div>`;
}

// Konten der eigenen Verwaltung (seit 0.75): benannte Konten für Port 19090 – im Container die einzige Anmeldung, sonst
// zusätzlich zu Cockpit (aus, solange es kein Konto gibt). Passwort setzen beendet die Sitzungen dieses Kontos.
async function kontenKarte(ziel, umzug = false) {   // umzug: in Cockpit, wenn 19090 läuft (tv.js umgezogen)
  const Z = T.zg, d = await holen("/api/konten");
  const GR = ((await holen("/api/gruppen").catch(() => ({ gruppen: [] }))).gruppen) || [];   // seit 0.82: Kanalgruppen
  const url = `${d.https ? "https" : "http"}://${d.eigene_ip || location.hostname}:${d.port}`;
  const darf = ROLLE === "verwalten";                // seit 0.77: andere Rollen sehen die Zugänge nur
  // seit 0.78: Zugang mit „Inhalte“ auf Kanäle beschränken (keiner gewählt = alle) – nur, wenn es mehr als einen Kanal gibt
  // seit 0.82 auch auf Kanalgruppen (Kanäle und Gruppen zusammen; beides leer = alle). Eine gelöschte Gruppe bleibt am
  // Zugang stehen und zählt als leer – er bekommt dadurch nie alle Kanäle.
  const grName = (id) => (GR.find((g) => g.id === id) || {}).name || T.gr.geloescht;
  const kanalText = (k) => (k.kanaele || []).length || (k.gruppen || []).length
    ? Z.nurKanaele([kanalNamen(k.kanaele || []), ...(k.gruppen || []).map((g) => T.gr.ziel + " " + grName(g))].filter((x) => x).join(", ")) : Z.kanaeleAlle;
  const kanalWahl = (k) => k.rolle !== "inhalte" || (E.fernseher.length < 2 && !GR.length) ? "" : `<details data-kwahl><summary>${esc(Z.kanaele)}: ${esc(kanalText(k))}</summary>
      ${E.fernseher.map((t) => `<label class="abstand-r"><input type="checkbox" data-kkanal value="${esc(t.id)}" ${(k.kanaele || []).includes(t.id) ? "checked" : ""}> ${esc(t.name)}</label>`).join("")}
      ${GR.length || (k.gruppen || []).length ? `<div><span class="leise abstand-r">${esc(T.gr.ziel)}:</span>${GR.concat((k.gruppen || []).filter((id) => !GR.some((g) => g.id === id)).map((id) => ({ id, name: T.gr.geloescht })))
        .map((g) => `<label class="abstand-r"><input type="checkbox" data-kgruppe value="${esc(g.id)}" ${(k.gruppen || []).includes(g.id) ? "checked" : ""}> ${esc(g.name)}</label>`).join("")}</div>` : ""}
      <button class="knopf" data-kkanaele>${esc(T.speichern)}</button></details>`;
  const rollenWahl = (wahl) => Object.keys(Z.rollen).map((r) => `<option value="${r}"${r === wahl ? " selected" : ""}>${esc(Z.rollen[r])}</option>`).join("");
  const zeichnen = (konten, aktiv) => {
    ziel.innerHTML = `<div class="karte"><h2>${esc(Z.konten)}</h2><p class="leise">${esc(Z.kontenText)}</p>
      ${DOCKER || umzug ? "" : `<p>${esc(Z.kontenServer(url))} · <b>${esc(aktiv ? Z.kontenAktiv : Z.kontenAus)}</b>${aktiv ? ` · <a href="${esc(url)}" target="_blank" rel="noopener">${esc(url)}</a>` : ""}</p>`}
      ${umzug ? `<p class="leise">${esc(Z.umzugKonten)}</p>` : ""}
      <div class="liste">${konten.map((k) => listenZeile({ daten: ` data-konto="${esc(k.name)}"`, name: esc(k.name),
        info: [...(darf ? [] : [`<span>${esc(Z.rollen[k.rolle] || k.rolle)}${k.rolle === "inhalte" && ((k.kanaele || []).length || (k.gruppen || []).length) ? " · " + esc(kanalText(k)) : ""}</span>`]), ...(k.startpasswort ? [`<span class="leise">${esc(Z.kontoStart)}</span>`] : [])],
        aktion: darf ? `<select data-krolle aria-label="${esc(Z.rolle)}">${rollenWahl(k.rolle)}</select>${kanalWahl(k)}
          <input type="password" data-kpw autocomplete="new-password" minlength="8" placeholder="${esc(Z.kontoPwSetzen)}" class="b150">
          <button class="knopf" data-ksetzen>${esc(T.speichern)}</button>
          ${konten.length > 1 ? `<button class="knopf gefahr" data-kloeschen>${esc(Z.kontoLoeschen)}</button>` : ""}` : "" })).join("")}</div>
      ${darf ? `<h3>${esc(Z.kontoNeu)}</h3>
      <div class="zeile"><label for="kName">${esc(Z.kontoName)}</label><input type="text" id="kName" autocomplete="off" autocapitalize="none" spellcheck="false" class="b150"></div>
      <div class="zeile"><label for="kPw">${esc(Z.kontoPw)}</label><input type="password" id="kPw" autocomplete="new-password" minlength="8"></div>
      <div class="zeile"><label for="kRolle">${esc(Z.rolle)}</label><select id="kRolle">${rollenWahl("verwalten")}</select></div>
      <ul class="leise">${Object.keys(Z.rollen).map((r) => `<li><b>${esc(Z.rollen[r])}</b>: ${esc(Z.rollenText[r])}</li>`).join("")}</ul>
      ${E.fernseher.length > 1 || GR.length ? `<p class="leise">${esc(Z.kanaeleText)} ${esc(Z.gruppenText)}</p>` : ""}
      <div class="zeile"><button class="knopf haupt" id="kNeu">${esc(Z.kontoNeu)}</button></div>` : ""}</div>`;
    if (!darf) return;
    const los = (daten, text) => async (e) => aktion(e.target, async () => {
      const r = await senden("/api/konten", daten());
      zeichnen(r.konten, r.aktiv);
    }, text);
    $("#kNeu").onclick = los(() => ({ aktion: "neu", name: $("#kName").value, passwort: $("#kPw").value, rolle: $("#kRolle").value }), Z.kontoAngelegt);
    for (const z of ziel.querySelectorAll("[data-konto]")) {
      const n = z.dataset.konto;
      z.querySelector("[data-ksetzen]").onclick = los(() => ({ aktion: "passwort", name: n, passwort: z.querySelector("[data-kpw]").value }), Z.kontoPwGesetzt);
      z.querySelector("[data-krolle]").onchange = los(() => ({ aktion: "rolle", name: n, rolle: z.querySelector("[data-krolle]").value }), Z.rolleGesetzt);
      const kk = z.querySelector("[data-kkanaele]");
      if (kk) kk.onclick = los(() => ({ aktion: "kanaele", name: n, kanaele: [...z.querySelectorAll("[data-kkanal]:checked")].map((c) => c.value),
                                         gruppen: [...z.querySelectorAll("[data-kgruppe]:checked")].map((c) => c.value) }), Z.kanaeleGesetzt);
      const l = z.querySelector("[data-kloeschen]");
      if (l) l.onclick = (e) => { if (confirm(Z.kontoLoeschenFrage(n))) los(() => ({ aktion: "loeschen", name: n }), Z.kontoGeloescht)(e); };
    }
  };
  zeichnen(d.konten, d.aktiv);
}

// Öffentliche API /api/v1 (seit 0.80): Schalter und Tokens – eigener Zugangstyp neben den KI-Assistenten (UI-RULES Punkt 5:
// Unterobjekt von „Konten & Zugang“, Schalter in derselben Kachel). Token nur einmal sichtbar, gespeichert nur als Prüfwert.
async function apiKarte(ziel) {
  const A = T.zg.api;
  let d = await holen("/api/api-zugang"), ergebnis = null;
  const url = `https://${d.eigene_ip || location.hostname}:${d.port}/api/v1`;
  const zeichnen = () => {
    if (!d.verfuegbar) {
      ziel.innerHTML = `<div class="karte"><h2>${esc(A.titel)}</h2><p class="leise">${esc(A.text)}</p><p>${esc(DOCKER ? A.nichtDocker : A.keineDb)}</p></div>`;
      return;
    }
    ziel.innerHTML = `<div class="karte"><h2>${esc(A.titel)}</h2><p class="leise">${esc(A.text)}</p>
      <p><a href="https://github.com/thefrozn/signagecast/blob/main/docs/API.md" target="_blank" rel="noopener">${esc(A.anleitung)}</a></p>
      <div class="zeile"><label><input type="checkbox" id="apiAn" ${d.an ? "checked" : ""}> <b>${esc(A.schalter)}</b></label></div>
      ${d.an ? `<p>${esc(A.adresse)}: <code>${esc(url)}</code> · ${esc(A.beschreibung)}: <code>${esc(url)}/openapi.json</code></p>` : ""}
      ${ergebnis ? `<div class="karte"><h3>✓ ${esc(A.fertig(ergebnis.name))}</h3>
        <div class="zeile"><textarea readonly rows="2" class="mono" id="apiToken">${esc(ergebnis.token)}</textarea><button class="knopf" id="apiKopieren">${esc(A.kopieren)}</button></div>
        <p class="warn">⚠ ${esc(A.einmal)}</p><p class="leise">${esc(A.aufruf)}</p>
        <div class="zeile"><textarea readonly rows="2" class="mono">${esc(`curl -k -H "Authorization: Bearer ${ergebnis.token}" ${url}/status`)}</textarea></div></div>` : ""}
      <h3>${esc(A.tokens)}</h3>
      ${d.tokens.length ? `<div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th>${esc(A.name)}</th><th>${esc(A.recht)}</th><th>${esc(A.zuletzt)}</th><th></th></tr></thead><tbody>
        ${d.tokens.map((x) => `<tr><td><b>${esc(x.name)}</b><br><span class="leise mono">${esc(x.anfang)}…</span> <span class="leise">· ${esc(A.erstellt)} ${esc(x.erstellt)}</span></td>
          <td>${esc(A.rechte[x.recht] || x.recht)}<br><span class="${x.abgelaufen ? "schlecht" : "leise"}">${esc(x.abgelaufen ? A.abgelaufen + " " + x.ablauf : x.ablauf || A.ohneAblauf)}</span></td>
          <td>${esc(x.zuletzt || A.nie)}</td>
          <td><button class="knopf gefahr" data-apiweg="${esc(x.id)}">${esc(A.widerrufen)}</button></td></tr>`).join("")}</tbody></table></div>`
        : `<p class="leise">${esc(A.keine)}</p>`}
      <h3>${esc(A.neu)}</h3>
      <div class="zeile"><label for="apiName">${esc(A.name)}</label><input type="text" id="apiName" maxlength="30" placeholder="${esc(A.namePlatz)}"></div>
      <div class="zeile"><label for="apiRecht">${esc(A.recht)}</label><select id="apiRecht">
        ${d.rechte.map((r) => `<option value="${r}">${esc(A.rechte[r])}</option>`).join("")}</select></div>
      <div class="zeile"><label for="apiAblauf">${esc(A.ablauf)}</label><input type="date" id="apiAblauf"></div>
      <div class="zeile"><button class="knopf haupt" id="apiNeu">${esc(A.neu)}</button></div></div>`;
    $("#apiAn").onchange = (e) => aktion(e.target, async () => {
      d = Object.assign(d, await senden("/api/api-zugang", { aktion: "an", wert: e.target.checked }));
      zeichnen();
    }, A.geschaltet);
    $("#apiNeu").onclick = (e) => aktion(e.target, async () => {
      const r = await senden("/api/api-zugang", { aktion: "neu", name: $("#apiName").value.trim(), recht: $("#apiRecht").value, ablauf: $("#apiAblauf").value });
      d = Object.assign(d, r);
      ergebnis = { name: r.neu.name, token: r.token };
      zeichnen();
    }, null);
    if ($("#apiKopieren")) $("#apiKopieren").onclick = async () => {
      const f = $("#apiToken");
      f.select();
      try { await navigator.clipboard.writeText(f.value); } catch (_) { document.execCommand("copy"); }
      $("#apiKopieren").textContent = A.kopiert;
    };
    ziel.querySelectorAll("[data-apiweg]").forEach((k) => {
      k.onclick = () => {
        const x = d.tokens.find((y) => y.id === k.dataset.apiweg);
        if (!x || !confirm(A.widerrufenFrage(x.name))) return;
        aktion(k, async () => {
          d = Object.assign(d, await senden("/api/api-zugang", { aktion: "entfernen", id: x.id }));
          ergebnis = null;
          zeichnen();
        }, A.widerrufen_ok);
      };
    });
  };
  zeichnen();
}

// ---------- Konten & Zugang (seit 0.65): alle Anmeldungen bei SignageCast an einer Stelle ----------
// Zugangsdaten zu fremden Diensten (HA-Token, Telegram, SMB, YouTube-API, Tailscale) bleiben bei ihrer Verbindung; hier nur der Weg dorthin.
async function zugangSeite(inhalt) {
  const Z = T.zg;
  inhalt.innerHTML = `<div id="zgVerw"></div><div id="zgKonten"></div><div id="zgTls"></div><div id="zgPult"></div><div id="zgKi"></div><div id="zgApi"></div><div id="zgWh"></div>
    <div class="karte"><h2>${esc(Z.andere)}</h2><p class="leise">${esc(Z.andereText)}</p>
      <ul>${Object.entries(Z.dienste).map(([k, t]) => `<li><a href="#${k}">${esc(t)}</a></li>`).join("")}</ul></div>`;
  if (EIGEN) await verbindung($("#zgVerw"), "zugang");
  else $("#zgVerw").innerHTML = `<div class="karte"><h2>${esc(Z.verwaltung)}</h2><p>${esc(Z.cockpit)}</p>
      <p class="leise"><a href="https://github.com/thefrozn/signagecast/blob/main/docs/INSTALL.md#forgot-the-password-reset" target="_blank" rel="noopener">${esc(Z.vergessen)}</a></p></div>`;
  await kontenKarte($("#zgKonten"));
  if (ROLLE !== "verwalten") return;                  // seit 0.77: andere Rollen ändern hier nur ihr eigenes Passwort
  await tlsKarte($("#zgTls"));
  await pultSeite($("#zgPult"), "zugaenge");
  await kiSeite($("#zgKi"), "zugaenge");
  await apiKarte($("#zgApi"));
  await webhookKarte($("#zgWh"));
}

async function sicherungSeite(inhalt) {
  // Sicherung als ZIP (seit 0.12): Einstellungen, Streams, Strikes, Bilder, Verlauf. Mit Zugangsdaten und Passwörtern nur
  // AES-256-verschlüsselt mit starkem Passwort. Alte .json-Sicherungen lassen sich weiter einspielen.
  const S = E.sicherung;
  const groesse = (b) => (b > 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1024)) + " KB");
  let ortWahl = null, ziel = Object.assign({ ort: "", pfad: "" }, S.ziel || {});   // seit 0.48: Speicherorte
  const zeichnen = async () => {
    const d = await holen("/api/sicherungen"), SO = SOT();
    let orte = [];
    try { orte = (await soLaden(true)).orte; } catch (_) { /* ohne Speicherorte */ }
    const schreibbar = orte.filter((o) => o.schreiben || o.id === ziel.ort);
    inhalt.innerHTML = `<div class="karte"><h2>${esc(T.sichNeu)}</h2><p class="leise">${esc(T.sicherungText)}</p>
        <div class="zeile"><label><input type="checkbox" id="mitGeheim"> <b>${esc(T.mitGeheimFrage)}</b></label></div>
        <div id="pwBlock" hidden><p class="leise">${esc(T.pwPflicht)}</p>
          <div class="zeile"><label>${esc(T.pw1)}</label><input type="password" id="pw1" autocomplete="new-password"></div>
          <div class="zeile"><label>${esc(T.pw2)}</label><input type="password" id="pw2" autocomplete="new-password"></div>
          <p class="leise" id="pwStaerke"></p></div>
        <div class="zeile"><button class="knopf haupt" id="erstellen">${esc(T.sichErstellen)}</button></div></div>
      <div class="karte"><h2>${esc(T.sichListe)}</h2>
        ${d.liste.length ? d.liste.map((x) => `<div class="zeile eintrag"><span class="flex1">${esc(x.zeit)} · ${esc(x.auto ? T.sichAuto : T.sichManuell)} · ${groesse(x.groesse)}
            ${x.verschluesselt ? " · 🔒 AES-256" : ""}${x.geheim ? " · " + esc(T.sichMitGeheim) : ""}</span>
            <button class="knopf" data-laden="${esc(x.name)}">${esc(T.herunterladen)}</button><button class="knopf gefahr" data-weg="${esc(x.name)}">✕</button></div>`).join("")
          : `<p class="leise">${esc(T.sichKeine)}</p>`}
        ${d.auto ? `<p class="leise">${esc(T.sichLetzteAuto)}: ${esc(d.auto.zeit)}${d.auto.fehler ? ` <span class="schlecht">${esc(meldungText(d.auto.fehler_m, d.auto.fehler))}</span>` : ""}
          ${d.auto.ziel_ok === true ? ` · <span class="gut">${esc(SO.sichZielOk)}</span>` : d.auto.ziel_ok === false ? ` · <span class="schlecht">${esc(SO.sichZielFehler)}: ${esc(meldungText(d.auto.ziel_fehler_m))}</span>` : ""}</p>` : ""}</div>
      <div class="karte"><h2>${esc(T.sichAutoTitel)}</h2>
        <div class="zeile"><label>${esc(T.sichPlan)}</label><select id="plan">${["aus", "taeglich", "woechentlich"].map((k) => `<option value="${k}" ${k === S.plan ? "selected" : ""}>${esc(T.sichPlanArt[k])}</option>`).join("")}</select>
          <select id="wtag">${T.wochentage.map((w, i) => `<option value="${i}" ${i === S.wochentag ? "selected" : ""}>${esc(w)}</option>`).join("")}</select>
          <input type="time" id="uhr" value="${esc(S.uhrzeit)}"></div>
        <div class="zeile"><label>${esc(T.sichBehalten)}</label><input type="number" id="behalten" min="1" max="60" value="${S.behalten}"></div>
        <div class="zeile"><label><input type="checkbox" id="autoGeheim" ${S.mit_geheimnissen ? "checked" : ""}> ${esc(T.mitGeheimFrage)}</label></div>
        <div id="autoPw" ${S.mit_geheimnissen ? "" : "hidden"}><div class="zeile"><label>${esc(T.pw1)}</label><input type="password" id="apw1" value="${esc(S.passwort)}" autocomplete="new-password"></div>
          <div class="zeile"><label>${esc(T.pw2)}</label><input type="password" id="apw2" value="${esc(S.passwort)}" autocomplete="new-password"></div></div>
        <p class="leise">${esc(T.sichAutoText)}</p>
        ${schreibbar.length ? `<div class="zeile"><label for="sichZielOrt">${esc(SO.sichZiel)}</label><select id="sichZielOrt"><option value="">${esc(SO.sichZielAus)}</option>
            ${schreibbar.map((o) => `<option value="${esc(o.id)}" ${o.id === ziel.ort ? "selected" : ""}>${esc(o.name)}</option>`).join("")}</select>
            <button class="knopf" id="sichZielOrdner" ${ziel.ort ? "" : "hidden"}>${esc(SO.sichZielOrdner)}</button><span class="leise" id="sichZielPfad">${ziel.ort ? "/" + esc(ziel.pfad) : ""}</span>
            <span class="leise" id="sichZielExp" ${(orte.find((o) => o.id === ziel.ort) || {}).art === "usb" ? "hidden" : ""}>(${esc(SO.experimentell)})</span></div><p class="leise">${esc(SO.sichZielHinweis)}</p>` : ""}
        <div class="zeile"><button class="knopf haupt" id="autoOk">${esc(T.speichern)}</button></div></div>
      <div class="karte"><h2>${esc(T.sicherungEinspielen)}</h2>
        <div class="zeile"><input type="file" id="datei" data-so="aus" accept=".zip,.json,application/zip,application/json">
          ${orte.length ? `<button class="knopf" id="sichOrt">📁 ${esc(SO.sichAus)}</button>` : ""}<span class="leise" id="sichOrtWahl">${ortWahl ? esc(SO.sichGewaehlt(soName(ortWahl.ort), ortWahl.pfad)) : ""}</span></div>
        <div class="zeile"><label>${esc(T.pwEinspielen)}</label><input type="password" id="pwEin" autocomplete="off"></div>
        <div class="zeile"><label><input type="checkbox" id="mitStrikes"> ${esc(T.mitStrikes)}</label></div>
        <div class="zeile"><button class="knopf" id="ein">${esc(T.sicherungEinspielen)}</button></div></div>`;
    const staerke = () => {
      const p = $("#pw1").value, arten = [/[a-z]/, /[A-Z]/, /\d/, /[^a-zA-Z\d]/].filter((r) => r.test(p)).length;
      const gut = p.length >= 12 && (arten >= 3 || p.length >= 20) && new Set(p).size >= 6;
      $("#pwStaerke").innerHTML = !p ? "" : gut ? `<span class="gut">${esc(T.pwGut)}</span>` : `<span class="schlecht">${esc(T.pwSchwach)}</span>`;
      return gut;
    };
    $("#mitGeheim").onchange = () => { $("#pwBlock").hidden = !$("#mitGeheim").checked; };
    if ($("#sichOrt")) $("#sichOrt").onclick = async () => {
      const w = await soWaehlen({ filter: /\.zip$/i });
      if (!w || !w.length) return;
      ortWahl = w[0]; $("#datei").value = ""; $("#sichOrtWahl").textContent = SO.sichGewaehlt(soName(ortWahl.ort), ortWahl.pfad);
    };
    $("#datei").onchange = () => { ortWahl = null; $("#sichOrtWahl").textContent = ""; };
    if ($("#sichZielOrt")) {
      $("#sichZielOrt").onchange = () => {
        ziel = { ort: $("#sichZielOrt").value, pfad: "" }; $("#sichZielOrdner").hidden = !ziel.ort; $("#sichZielPfad").textContent = ziel.ort ? "/" : "";
        $("#sichZielExp").hidden = (orte.find((o) => o.id === ziel.ort) || {}).art === "usb";   // seit 0.87: USB nicht mehr experimentell
      };
      $("#sichZielOrdner").onclick = async () => {
        const w = await soWaehlen({ ordner: true, nurSchreiben: true });
        if (!w) return;
        ziel = w; $("#sichZielOrt").value = w.ort; $("#sichZielPfad").textContent = "/" + w.pfad;
        $("#sichZielOrt").dispatchEvent(new Event("input", { bubbles: true }));          // Karte als geändert markieren
      };
    }
    $("#pw1").oninput = staerke;
    $("#autoGeheim").onchange = () => { $("#autoPw").hidden = !$("#autoGeheim").checked; };
    const planSicht = () => { $("#wtag").hidden = $("#plan").value !== "woechentlich"; $("#uhr").hidden = $("#plan").value === "aus"; };
    $("#plan").onchange = planSicht; planSicht();
    const laden = async (name) => herunterladen("/api/sicherung/datei", { name }, `signagecast-${name}`, "application/zip");
    $("#erstellen").onclick = (e) => aktion(e.target, async () => {
      const geheim = $("#mitGeheim").checked;
      let pw = "";
      if (geheim) {
        pw = $("#pw1").value;
        if (pw !== $("#pw2").value) throw new Error(T.pwUngleich);
        if (!staerke()) throw new Error(T.pwSchwach);
      }
      const r = await senden("/api/sicherung/erstellen", { mit_geheimnissen: geheim, passwort: pw });
      await laden(r.name);
      await zeichnen();
    }, T.sichFertig);
    inhalt.querySelectorAll("[data-laden]").forEach((k) => { k.onclick = (e) => aktion(e.target, () => laden(k.dataset.laden), null); });
    inhalt.querySelectorAll("[data-weg]").forEach((k) => {
      k.onclick = (e) => { if (confirm(T.sichWegFrage)) aktion(e.target, async () => { await senden("/api/sicherung/loeschen", { name: k.dataset.weg }); await zeichnen(); }); };
    });
    $("#autoOk").onclick = (e) => aktion(e.target, async () => {
      const geheim = $("#autoGeheim").checked;
      if (geheim && $("#apw1").value !== $("#apw2").value) throw new Error(T.pwUngleich);
      await speichernE({ sicherung: { plan: $("#plan").value, wochentag: Number($("#wtag").value), uhrzeit: $("#uhr").value,
                                      behalten: Number($("#behalten").value) || 7, mit_geheimnissen: geheim, passwort: geheim ? $("#apw1").value : "",
                                      ziel: { ort: ziel.ort, pfad: ziel.ort ? ziel.pfad : "" } } }, null);
    });
    $("#ein").onclick = (e) => aktion(e.target, async () => {
      const f = $("#datei").files[0]; if (!f && !ortWahl) throw new Error("–");
      if (!confirm(T.wirklichEinspielen)) return;
      if (!f) {                                          // seit 0.48: aus einem Speicherort, der Server holt die Datei
        await senden("/api/sicherung/zip", { ort: ortWahl.ort, pfad: ortWahl.pfad, passwort: $("#pwEin").value, strikes: $("#mitStrikes").checked });
      } else if (/\.json$/i.test(f.name)) {             // alte Sicherung / Profil
        const d = JSON.parse(await f.text());
        if (!$("#mitStrikes").checked) delete d.strikes;
        await senden("/api/sicherung", d);
      } else {
        const b64 = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(f); });
        await senden("/api/sicherung/zip", { daten: b64, passwort: $("#pwEin").value, strikes: $("#mitStrikes").checked });
      }
      await einstellungenLaden(); reiterZeichnen(); hinweiseZeichnen();
    }, T.eingespielt);
  };
  await zeichnen();
}

