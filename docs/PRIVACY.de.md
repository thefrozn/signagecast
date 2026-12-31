# SignageCast – Datenschutz

[README](../README.de.md) · [Dokumentation](README.md#deutsch) · [English](PRIVACY.md)

Diese Seite beschreibt, welche Daten SignageCast speichert und welche Verbindungen es nach außen aufbaut. Sie richtet sich
an Betreiber und ihre Datenschutzbeauftragten. Keine Rechtsberatung.

## Kurzfassung

- SignageCast läuft **auf deinem eigenen Server**. Es gibt keine Cloud von SignageCast, kein Konto beim Hersteller und
  **keine Telemetrie**: Es werden keine Nutzungsdaten an den Hersteller geschickt.
- **Verantwortlich** im Sinne der DSGVO ist, wer SignageCast betreibt (die Praxis, der Laden). Der Hersteller sieht die
  Daten nicht und verarbeitet sie nicht.
- Einige Funktionen holen Daten aus dem Internet (Wetter, YouTube, Update-Hinweis). Dabei sieht der jeweilige Anbieter die
  **IP-Adresse** des Standorts. Was in der Grundeinstellung **von selbst** passiert, steht unten in der ersten Tabelle;
  alles lässt sich abschalten.
- Das **Aufrufsystem** speichert keine Namen und keine Nummern – siehe [AUFRUF.md](AUFRUF.md#datenschutz-zum-weitergeben-an-den-datenschutzbeauftragten).

## Gespeicherte Daten

Alles liegt auf dem Server unter `/var/lib/signagecast/` (Docker: `/data/`), Dateirechte nur für den Dienst-Benutzer
`signagecast`. Datenbank: `signagecast.db` (SQLite).

| Daten | Wo | Inhalt | Wie lange |
|---|---|---|---|
| Konten (`konto`) | Datenbank | Name, Rolle, Kanal-Rechte, Anlegezeit, Passwort nur als PBKDF2-Hash | bis zum Löschen des Kontos |
| Änderungsprotokoll (`protokoll`) | Datenbank | wer (Konto/Zugang) wann welchen Bereich geändert hat – **nie Werte**, keine Passwörter, keine Durchsagetexte | höchstens 500 Einträge, ältere fallen weg |
| Layouts und Versionen (`layout`, `layout_version`) | Datenbank | Inhalte der Layouts (Texte, Preise, Bilder) | je Layout 10 alte Fassungen, 10 gelöschte Layouts |
| Wiedergabeberichte (`wiedergabe`) | Datenbank | welche Datei wann auf welchem Kanal/Gerät lief | einstellbar, Standard 90 Tage, nachts gelöscht; abschaltbar |
| Mediathek und Playlists (`mediathek_datei`, `playlist`, `playlist_eintrag`) | Datenbank + Ordner | hochgeladene Bilder, Videos, PDFs | bis zum Löschen |
| Kanalgruppen (`kanalgruppe`) | Datenbank | Namen und Zuordnung von Kanälen | bis zum Löschen |
| Schlüssel für KI-Computer und API (`ki_zugang`, `api_token`) | Datenbank | Name, Rechte, Schlüssel nur als SHA-256-Prüfwert | bis zum Entfernen |
| Technische Daten (`meta`) | Datenbank | Stand der Datenbank (Version, Umzüge) | dauerhaft |
| Einstellungen | `einstellungen.json` | Standort (Koordinaten), Fernseher, Kanäle, Zugangsdaten zu Diensten (Telegram, E-Mail, API-Schlüssel, Speicherorte) | bis zum Ändern |
| Geräte | Ordner `player/` | Name, Modell, Geräteschlüssel; Protokoll, das das Gerät schickt (höchstens 300 KB) | bis zum Löschen des Geräts |
| Fernwartung | `fernwartung.json` | Gerät, Konto, Beginn, Ende, Grund jeder Sitzung – keine Eingaben | höchstens 200 Sitzungen |
| Webseiten-Fotos | Ordner | letztes Bildschirmfoto je eingetragener Webseite | wird bei jedem Foto überschrieben |
| Netzwerk des Kompakt-Images (seit 0.98) | Ordner `.system/` (nur root), `browser-zone` | im Inselbetrieb: Name und Passwort des eigenen WLANs, Zahl der kurzen Starts, Zeitzone des Browsers, der die Uhr gestellt hat | bis zum Ändern oder Wechsel ins Heimnetz (die Zeitzone bleibt ungenutzt liegen) |
| Sicherung | ZIP (lokal oder Speicherort) | Einstellungen und Medien; Zugangsdaten und Konten **nur** im passwortgeschützten ZIP (AES-256) | nach deiner Aufbewahrung |

**Nur im Arbeitsspeicher** (weg nach Neustart): IP-Adressen, letzter Zustand und Bildschirmfoto der Geräte (Fotos zusätzlich um Mitternacht vergessen), laufende Kopplungen,
Warteschlange des Aufrufsystems (Namen, Nummern), Anmeldesitzungen und seit 0.96 der Zeitpunkt, zu dem ein Webhook-Schlüssel zuletzt in der Adresse kam (`?token=`) – nur die Uhrzeit, nie der Schlüssel oder der Absender, für einen Hinweis in der Verwaltung.

**Nicht gespeichert:** Zugriffsprotokolle der Webserver (keine Liste von IP-Adressen und Seitenaufrufen), Inhalte von
Durchsagen und Aufrufen, Zuschauer oder Personen vor dem Bildschirm (SignageCast hat keine Kamera-Auswertung).

**Auf den Playern** (Raspberry Pi, PC-Player): Geräteschlüssel und Adresse des Servers; mit Offline-Kopie zusätzlich die
Inhalte der Seite (Medien, Texte) für den Betrieb ohne Netz – ohne Aufrufe und Durchsagen.

**Systemprotokoll** (journald): Start, Fehler, Updates, Ende von Fernwartungs-Sitzungen. Aufbewahrung nach der
Einstellung des Betriebssystems.

## Verbindungen nach außen

### Von selbst, in der Grundeinstellung

Im **Inselbetrieb** (Kompakt-Image ohne Router, seit 0.98) gibt es kein Internet; die Versuche unten laufen dann ins Leere.

| Was | Ziel | Übertragen | Abschalten |
|---|---|---|---|
| Update-Hinweis | GitHub (`api.github.com`) | IP-Adresse; einmal am Tag | derzeit nicht abschaltbar (Firewall: `api.github.com` sperren) |
| Wetter | MET Norway (`api.met.no`) | IP, Koordinaten des Standorts (4 Nachkommastellen) | nur durch *Wetterquelle* → Home Assistant |
| Live-Videos und nächtliche Suche | YouTube (`youtube.com`, `youtube-nocookie.com`, mit eigenem Schlüssel `googleapis.com`) | IP; im Direktmodus von jedem Gerät aus | Suche: „täglich nach neuen Live-Videos suchen“ aus; Live-Videos je Fernseher aus bzw. Videofenster „nur eigene Medien“ |

Die Geschäftsvorlagen zeigen nur eigene Medien; die nächtliche Suche ist trotzdem an, bis sie ausgeschaltet wird.

### Nur, wenn du die Funktion einrichtest

| Funktion | Ziel | Übertragen |
|---|---|---|
| Unwetter-Baustein | Deutscher Wetterdienst (`maps.dwd.de`) | IP, Koordinaten |
| Ortssuche (Verbindung) | OpenStreetMap Nominatim (`nominatim.openstreetmap.org`) | IP, Suchtext |
| Radio | Senderverzeichnis radio-browser.info, der Radiosender selbst | IP, Standort-Region bei Vorschlägen |
| Einspieler „100 Sekunden“ | Tagesschau (`tagesschau.de`) | IP |
| Google-Bewertungen | Google Places (`places.googleapis.com`) | IP, eigener API-Schlüssel, Ort-ID |
| Datenquellen (Vorlagen: Pegel, Pollen, Kurs, Feiertage) | die eingetragene Adresse, z. B. `pegelonline.wsv.de`, `opendata.dwd.de`, `coingecko.com`, `calendar.google.com` | IP, ggf. Schlüssel |
| Webseite als Baustein | die eingetragene Seite | IP (Aufruf durch den Server oder das Gerät) |
| Benachrichtigungen | Telegram (`api.telegram.org`) oder dein E-Mail-Server | Text der Meldung (Störungen, keine Personendaten) |
| Durchsagen (Sprachausgabe) | GitHub und Hugging Face (`huggingface.co`), einmalig | IP; lädt Piper und die Stimme, danach offline |
| Fernstandorte | Tailscale (`tailscale.com`) oder dein Headscale | IP, Gerätenamen im eigenen Netz des Anbieters |
| Player-Image herunterladen | GitHub | IP |
| Home Assistant, Speicherorte (SMB/WebDAV), Kameras | deine eigenen Geräte | Zugangsdaten nur dorthin |

**Installation und Systemupdates** laden Pakete von GitHub (`github.com`, `githubusercontent.com`), Debian (`debian.org`), Raspberry Pi (`raspberrypi.com`)
und – für Fernstandorte – Tailscale (`tailscale.com`). PC-Player stellen ihre Uhr über die Zeitserver von Debian.

**KI-Assistenten** (MCP) verbinden sich von deinem Computer zu SignageCast, nicht umgekehrt. Was der Assistent dabei liest,
geht an den Anbieter des Assistenten – das ist eine Entscheidung des Betreibers.

**Fernseher-Browser** (Samsung, Fire TV …) und Handys haben eigene Verbindungen ihrer Hersteller; darauf hat SignageCast
keinen Einfluss.

Reine Links in der Verwaltung (z. B. zu Anleitungen bei `developers.google.com`, `core.telegram.org`, `t.me`,
`headscale.net`, `console.cloud.google.com`) öffnet nur dein Browser, wenn du darauf klickst.

## Technische und organisatorische Maßnahmen (Vorlage)

Zum Übernehmen in das Verzeichnis von Verarbeitungstätigkeiten des Betreibers – an die eigene Umgebung anpassen.

- **Zugang:** benannte Konten mit Rollen (*Verwalten*, *Inhalte*, *Nur lesen*) und Kanal-Rechten; das Startpasswort gilt nur,
  bis es geändert wird; Passwörter nur gehasht (PBKDF2).
- **Übertragung:** Verwaltung über HTTPS (Docker: HTTP, dann hinter einen eigenen HTTPS-Proxy stellen); Geräte signieren
  jede Anfrage (HMAC-SHA256); Kopplung mit Bestätigungscode.
- **Speicherung:** Daten nur auf dem eigenen Server, Dateien nur für den Dienst-Benutzer lesbar; Schlüssel nur als
  Prüfwerte.
- **Protokollierung:** Änderungsprotokoll ohne Werte, Fernwartungs-Protokoll; keine Zugriffsprotokolle.
- **Löschen:** Wiedergabeberichte nach Frist; Aufrufe nur im Arbeitsspeicher; Geräte, Konten und Medien in der
  Verwaltung löschbar.
- **Verfügbarkeit:** Sicherung als ZIP (mit Zugangsdaten nur verschlüsselt), Offline-Kopie auf den Playern, Updates
  im Wartungsfenster.
- **Fernwartung:** nur mit Rolle *Verwalten* (oder über Cockpit mit dem Systemkonto), jede Sitzung protokolliert.

## Hinweise für Betreiber

1. **Wartezimmer:** im Aufrufsystem Nummern statt Namen anzeigen, wo andere mitlesen.
2. **Bilder mit Personen** (Team-Fotos, Galerie) nur mit Einwilligung zeigen.
3. **Internet-Funktionen** abschalten, die du nicht brauchst (Tabellen oben). Update-Hinweis und Wetter (ohne Home
   Assistant) lassen sich derzeit nur per Firewall sperren.
4. **Fernwartung durch Dritte** (Dienstleister, die nicht zu deinem Betrieb gehören) braucht in der Regel einen Vertrag
   zur Auftragsverarbeitung (Art. 28 DSGVO); bei Berufsgeheimnisträgern zusätzlich eine Verschwiegenheitsverpflichtung.
5. **Sicherungen** enthalten Medien und Einstellungen – so aufbewahren wie andere Betriebsdaten.

Siehe auch: [Echtbetrieb](GO-LIVE.md#deutsch) · [Sicherheit](../SECURITY.md#sicherheit-deutsch) · [Rechtliches](LEGAL.de.md)
