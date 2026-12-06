# SignageCast – Funktionen

[README](../README.de.md) · [Dokumentation](README.md#deutsch) · [English](FEATURES.md)

SignageCast zeigt Uhr, Wetter und auf Wunsch Werte aus **Home Assistant** neben einem großen Fenster mit
**Live-Kameras von Tieren und Natur** – immer von einem Ort, an dem gerade Tag ist. Das Bild gestaltest du im
**Layout-Editor** per Ziehen und Ablegen, verwaltet wird alles im Browser, auch vom Handy. Ein kleiner Linux-Container
zeichnet die Seite und schickt sie als Video an den Fernseher – oder ein Raspberry Pi bzw. PC am Fernseher zeigt sie
direkt.

Gemacht für Wohnzimmer, Wartezimmer und Firmenempfang. Selbst betrieben, ohne Cloud und ohne Konto – kostenlos, Quelltext offen.

## Überblick

<table>
<tr>
<td valign="top" width="50%">

**Der Bildschirm**
- Fenster zur Welt: YouTube-Live-Kameras, die wechseln und schlechte Streams selbst überspringen
- Uhr, Wetter und Vorhersage weltweit (MET Norway), amtliche Unwetterwarnungen für Deutschland (DWD)
- Hintergründe, die dem echten Sonnenstand an deinem Ort folgen
- [Vorlagen für viele Orte](TEMPLATES.de.md): Wohnzimmer, Wartezimmer, Empfang, Menütafel, Einkaufszentrum,
  Krankenhaus, Hotel, Fitnessstudio, Kantine, Bilderrahmen und Nacht

</td>
<td valign="top" width="50%">

**Inhalte**
- Layout-Editor mit Live-Vorschau: Bausteine aus einer Leiste ziehen, mehrere wählen, ausrichten, zoomen; Hinweise
  bei zu kleiner Schrift oder zu wenig Kontrast – oder das Layout von einer KI bauen lassen
- Aufrufsystem für Praxen: Warteschlange am Pult, Aufruf mit Gong und Ansage, Namen nur im Arbeitsspeicher ([AUFRUF.md](AUFRUF.md))
- Inhalte direkt von Claude & Co. verwalten lassen – Computer per Klick verbinden und wieder entfernen ([MCP-Schnittstelle](MCP.md#deutsch-kurz))
- Werte aus Home Assistant, eigene JSON-/RSS-Quellen (Assistent: Werte anklicken), Diagramme, Kalender
- IP-Kameras, Webseiten, PDFs, Internetradio, Einspieler zu festen Zeiten
- Meldungen, Durchsagen und ein rotes Notfall-Vollbild auf allen Fernsehern

</td>
</tr>
<tr>
<td valign="top">

**Geräte**
- Jeder Fernseher-Browser, der H.265 abspielt – nur eine Adresse öffnen
- Raspberry Pi oder PC aus einem fertigen Image, zentral verwaltet
- Direktmodus: das Gerät zeigt die Seite selbst, der Server muss nichts kodieren
- Offline-Kopie: fällt der Server oder das Netz aus, zeigt der Player sein letztes Layout weiter – auch nach einem Kaltstart ([Details](PLAYER.md#offline-kopie-seit-051))
- Browser-Gerät: ein geheimer Link für Smart-TV oder Kiosk-Browser
- Samsung-Signage-Displays und Fernseher-Browser: `…:8890/samsung` öffnen, das Gerät zeigt einen Code – in der Verwaltung annehmen ([Details](PLAYER.md#samsung-displays-und-fernseher-browser--koppeln-per-code-seit-070))
- Geräte an anderen Standorten über Tailscale oder Headscale ([REMOTE.md](REMOTE.md#deutsch-kurz))

</td>
<td valign="top">

**Betrieb**
- **Läuft offline:** keine Cloud, kein Konto; ohne Internet zeigt der Bildschirm eigene Medien oder ein ruhiges Bild
- **Installations-ISO** für einen eigenen Rechner, auf Wunsch mit Bild per HDMI
- Verwaltung in Cockpit, Deutsch und Englisch, mit Liste „Zu erledigen“
- Signierte Updates, die sich bei Problemen selbst zurückrollen
- Sicherung und Wiederherstellung, Benachrichtigung per Telegram, E-Mail oder Home Assistant
- Gezeichnet wird nur, während jemand zuschaut
- Bildprüfung, ruhiges Ersatzbild ohne Internet, Änderungsprotokoll und Layout-Versionen

</td>
</tr>
</table>

<details>
<summary><b>Alle Funktionen im Detail</b></summary>

- **Fenster zur Welt** – feste und automatisch gefundene YouTube-Livestreams (Safari, Meer, Vögel, Bären; auch Städte,
  Strände, Berge, Häfen, Flughäfen, Züge, Weltraum und Naturwunder – einschalten, was dir gefällt), wechseln alle paar
  Minuten, nur wo gerade Tag ist. Schlechte Streams (startet nicht, puffert, steht, niedrige Auflösung) werden
  übersprungen; Favoriten lassen sich schützen, unerwünschte ablehnen. Für den privaten Gebrauch – siehe
  [YouTube und gewerbliche Nutzung](LEGAL.de.md#youtube-und-gewerbliche-nutzung).
- **Live-Videos** – ein eigener Bereich für die Sammlung (Liste mit Seitenfeld), Themen mit Suchbegriffen,
  automatische Live-Video-Suche mit Regeln, Einspieler.
- **Layout-Editor** – Uhr, Datum, Wetter, Vorhersage, Räume, Kacheln mit beliebigen Home-Assistant-Werten, Live-Video,
  Radio, freier Text und Laufband, Logo, Kamera, Kalender/Müllabfuhr, Meldungen aus Home Assistant. Bedingungen („nur
  zeigen, wenn …“), Schriften, Farben, 9 Textpositionen. Die Leinwand zeigt die **echte TV-Seite als Live-Vorschau**
  schon vor dem Speichern; Bausteine kommen aus einer Leiste (anklicken oder ziehen), mehrere lassen sich zusammen
  verschieben, ausrichten und verteilen, mit Rückgängig/Wiederholen und Tastenkürzeln. Die Einstellungen eines
  Bausteins sind in *Inhalt*, *Aussehen* und *Wann* geteilt, mit kurzer Hilfe je Feld; Zoom bis 200 %. **Hinweise (⚠)**
  markieren Schrift, die aus 3 m zu klein ist, wenig Kontrast oder Inhalt, der nicht passt.
- **Eigene Datenquellen** – beliebige JSON-API, RSS-/Atom-Feed oder Bildadresse, abgeholt in deinem Takt (`curl`-Befehl
  einfügen, Werte in der Antwort anklicken). Bausteine: Wert, Liste/Feed (auch als Laufband), Bild, Anzeige, Countdown,
  QR-Code, Platzhalter wie `{quelle:pfad}` in jedem Text.
- **Kameras, Diagramme, Kalender, Webseiten** – IP-Kameras (RTSP, HLS, MJPEG; z. B. die Türklingel nur, wenn es
  klingelt), Verlaufsdiagramme, Kalender aus iCal-Adressen oder hochgeladenen .ics/.csv-Dateien, Webseiten live oder
  als regelmäßiges Bildschirmfoto.
- **Vorlagen für viele Orte** – 16 fertige Layouts: Standard, Video groß, Nur Video, Info ohne Video, *Fenster zur
  Welt*, *Galerie Vollbild*, Nacht, *Praxis – ruhig*, *Praxis – Info*, *Firma – Corporate Design*, *Imbiss –
  Menütafel*, *Einkaufszentrum – Info*, *Krankenhaus – Foyer*, *Hotel / Pension – Lobby*, *Fitnessstudio / Verein* und
  *Kantine – Speiseplan*; jede ein Startpunkt, den du im Editor anpasst ([Bilder](TEMPLATES.de.md)).
- **Listen** – Speisekarten mit Preisen, Öffnungszeiten, Wegweiser mit Etagen: im Editor getippt oder aus einer CSV-Datei.
- **Hintergründe nach Tageszeit** – Bildersets für Sonnenaufgang, Tag, Sonnenuntergang und Nacht, Wetterbilder,
  Diashow oder eigene Bilder.
- **Internetradio** – eigene Streams oder Vorschläge für deinen Ort; oder der Originalton der Kameras. An öffentlichen
  oder gewerblichen Orten braucht es eine Musiklizenz (z. B. GEMA) – siehe [YouTube und gewerbliche Nutzung](LEGAL.de.md#youtube-und-gewerbliche-nutzung).
- **Einspieler zu festen Zeiten** – z. B. *tagesschau in 100 Sekunden* zur vollen Stunde.
- **Mehrere Fernseher** – jeder mit eigener Adresse, eigenem Layout, Zeitplan, Ton und eigenen Themen.
- **Raspberry Pi als Gerät** (experimentell) – ein fertiges SD-Karten-Image je Bildschirm (mit WLAN, Hotspot mit
  QR-Code als Rückfall) oder ein Image für viele Pis mit Kopplungscode; Zustand, Bildschirmfoto, Fernseher ein/aus per
  HDMI-CEC, Drehung, Updates; auf Wunsch ein Terminal im Browser. [PLAYER.md](PLAYER.md)
- **PC als Gerät** (experimentell) – ein PC oder Thin Client (x86-64, UEFI, Secure Boot darf an bleiben) startet vom
  USB-Stick und zeigt die Seite selbst. [PLAYER.md](PLAYER.md#pc-as-player-since-036-experimental)
- **Offline-Betrieb** – keine Cloud und kein Konto; alles läuft auf deinem eigenen Server. Ohne Internet zeigt das
  Videofenster eigene Medien oder ein ruhiges Bild zur Tageszeit (keine Fehlermeldung am Fernseher), Werte behalten
  ihren letzten Stand. **Offline-Kopie** (seit 0.51): Geräte im Direktmodus zeigen ihr letztes Layout weiter, wenn
  Server oder Netz ausfallen – auch nach einem Neustart – und markieren das mit einer kleinen durchgestrichenen
  Weltkugel ([Details](PLAYER.md#offline-kopie-seit-051)).
- **Installations-ISO** (seit 0.52) – für einen Mini-PC oder ein altes Notebook ohne Proxmox: der offizielle
  Debian-13-Installer mit vorbereiteten Antworten auf einem USB-Stick (UEFI, Secure Boot darf an bleiben); auf Wunsch
  zeigt der Rechner einen Kanal selbst per HDMI ([Details](INSTALL.md#own-computer-installation-iso)). Noch nicht
  auf vielen echten Rechnern getestet.
- **Meldungen und Benachrichtigungen** – DWD-Warnungen als Baustein (nur Deutschland; das Wetter selbst weltweit über MET Norway); Banner aus anderen Systemen per Webhook;
  Benachrichtigungen, wenn ein Fernseher ausfällt, ein Update oder eine Sicherung scheitert oder Home Assistant getrennt ist.
- **Bausteine mit Zeitraum** – z. B. „Vom 23.12. bis 2.1. geschlossen“ erscheint und verschwindet von selbst.
- **Notfall-Vollbild und Durchsage-Pult** – eine rote Vollbild-Meldung auf allen Fernsehern; eine eigene Empfangsseite,
  die Aufrufe wie „Frau Becker bitte in Raum 2“ schickt, offline vorgelesen (Piper) – und, wenn erlaubt,
  Laufband-Meldungen, ein Layout für eine Weile und Fernseher ein/aus.
- **Strom sparen** – Zeitpläne schalten einen Fernseher in den Nachtmodus oder auf Schwarz, über Home Assistant auch
  wirklich aus und an.
- **Läuft unbeaufsichtigt** – eine Bildprüfung bemerkt einen schwarzen oder stehenden Fernseher und repariert ihn
  (neu laden, neu starten, melden).
- **Seitenpanel** (seit 0.88) – ein Klick auf ein verwiesenes Ding (Kanal, Layout, Playlist, Datenquelle …) öffnet
  seine normale Detailseite rechts über der aktuellen Seite; Schließen behält ungespeicherte Arbeit. Ein ⚠ daneben
  führt direkt zur Ursache eines Problems. Schlüssel fremder Dienste (YouTube, Telegram, Tailscale/Headscale)
  verlinken genau die Stelle, wo man sie anlegt, und lassen sich mit echter Vorschau testen.
- **Google-Bewertungen** (seit 0.89) – Bewertungen deines Orts bei Google Maps über die offizielle Places API (New) mit
  eigenem Schlüssel: Ort suchen, Bewertung für Bewertung freigeben, nacheinander zeigen mit Sternen, Autor, „Google Maps“
  und QR-Code. Nur live und nur im Arbeitsspeicher (Google erlaubt nur die Place ID), geholt nur, solange ein Bildschirm
  sie zeigt; die Verwaltung zeigt, wie viele Abrufe im Monat das kosten kann (1.000 frei).
- **Änderungsprotokoll und Layout-Versionen** – wer wann was geändert hat (Verwaltung, Pult, Webhook, System – nie
  Werte); die letzten 10 Fassungen jedes Layouts, auch gelöschter.
- **KI-Assistenten per MCP** – Claude, Cursor, VS Code und andere Assistenten verwalten Layouts, Fernseher, Laufbänder,
  Bilder und Streams und schauen sich Vorschaubilder an; Computer per Klick in der Verwaltung verbinden (Claude
  Desktop: eine Datei zum Doppelklicken) und jederzeit wieder entfernen; jede Änderung landet im Protokoll
  ([MCP.md](MCP.md#deutsch-kurz)). Seit 0.60 auch Vorlagen, Datenquellen, Dateien (PDF, Medien, Playlists), Themen,
  Live-Video-Suche, Einspieler und Radio – und `preview` liefert dieselben Lesbarkeits-Hinweise wie der Layout-Editor
  (Schriftgröße, Kontrast, Überlauf).
- **Layouts von einer KI** – die Anleitung mit dem vollständigen [Layout-Format](LAYOUT-FORMAT.md) in ChatGPT,
  Claude oder Gemini kopieren und die Antwort einfügen; der Import repariert, was geht, und sagt was.

</details>

Rundgang mit Bildern aller Bereiche: [Tour](TOUR.de.md).

## Vorlagen für viele Orte

<table>
<tr>
<td width="33%" align="center"><a href="templates/praxis.de.md"><img src="vorlagen/praxis-de.jpg" alt="Vorlage Praxis"></a><br><sub>Wartezimmer</sub></td>
<td width="33%" align="center"><a href="templates/firma.de.md"><img src="vorlagen/firma-de.jpg" alt="Vorlage Firma"></a><br><sub>Empfang</sub></td>
<td width="33%" align="center"><a href="templates/imbiss.de.md"><img src="vorlagen/imbiss-de.jpg" alt="Vorlage Menütafel"></a><br><sub>Menütafel</sub></td>
</tr>
<tr>
<td align="center"><a href="templates/klinik.de.md"><img src="vorlagen/klinik-de.jpg" alt="Vorlage Krankenhaus"></a><br><sub>Krankenhaus</sub></td>
<td align="center"><a href="templates/hotel.de.md"><img src="vorlagen/hotel-de.jpg" alt="Vorlage Hotel"></a><br><sub>Hotel-Lobby</sub></td>
<td align="center"><a href="templates/kantine.de.md"><img src="vorlagen/kantine-de.jpg" alt="Vorlage Kantine"></a><br><sub>Kantine</sub></td>
</tr>
</table>
<p align="center"><a href="TEMPLATES.de.md">Alle 16 Vorlagen – jede mit bewegtem Bild und den verwendeten Bausteinen</a></p>

## Verwaltung, Offline und Installation

<table>
<tr>
<td width="50%" align="center"><img src="tour/de/06d-editor-multi.jpg" alt="Layout-Editor mit Live-Vorschau, Bausteine-Leiste und drei gewählten Bausteinen"><br><sub>Layout-Editor mit Live-Vorschau</sub></td>
<td width="50%" align="center"><img src="tour/de/04-overview.jpg" alt="Übersicht in der Verwaltung"><br><sub>Übersicht aller Bildschirme</sub></td>
</tr>
<tr>
<td align="center"><img src="tour/de/01c-tv-offline.jpg" alt="TV-Seite am Gerät ohne Server: letztes Layout, ruhiges Bild statt Live-Kamera, durchgestrichene Weltkugel oben rechts"><br><sub>Offline: das Gerät zeigt sein letztes Layout weiter</sub></td>
<td align="center"><img src="tour/de/05g-server-hdmi.jpg" alt="Dialog Neues Gerät mit der Wahl Dieser Rechner per HDMI"><br><sub>Mit der ISO installiert: Bild per HDMI</sub></td>
</tr>
</table>

## Grundsätze

Drei Ziele sind gleich wichtig – keins wird für ein anderes geopfert:

- **Stabil** – ein Bildschirm läuft monatelang ohne Betreuung; jeder Teil startet sich selbst neu, Updates rollen bei Fehlern zurück.
- **Sicher** – signierte Versionen, Geheimnisse bleiben auf dem Server, nichts lauscht ohne Grund, keine Cloud nötig.
- **Sparsam** – läuft auf einem kleinen Mini-PC; jede Version wird vor dem Veröffentlichen gemessen (CPU, Speicher, verlorene Bilder).
