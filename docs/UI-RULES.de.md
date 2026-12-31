# SignageCast – UI-Regel für die Verwaltung

[English](UI-RULES.md) · [Glossar](GLOSSARY.md) · [Mitmachen](../CONTRIBUTING.md) · [← README](../README.de.md)

Diese Regel gilt für jede neue Funktion in der Verwaltung (`cockpit/signagecast/` – läuft auf Port 19090 und, solange
es keinen Zugang gibt, in Cockpit; mit Zugängen zeigt Cockpit nur den Weg zu 19090). Wer etwas hinzufügt,
beantwortet vorher den Entscheidungsbaum in Punkt 5 und nennt die Antwort im Pull Request.

## 0. Vorbilder

Die Regel ist nicht neu erfunden, sie übernimmt bewährte Muster:

- **Shopify Polaris** – die Navigation besteht aus Dingen, die man verwaltet (Bestellungen, Produkte, Kunden), nicht
  aus Tätigkeiten. Dadurch findet man jede Funktion dort, wo das Ding steht, um das es geht.
- **Microsoft Azure Portal** – jede Ressource hat dasselbe Gerüst aus Liste, Übersicht, fachlichen Reitern und
  Protokoll. Wer ein Ding bedienen kann, kann deshalb alle bedienen.
- **Home Assistant** – die Einstellungen sind eine Kachelseite mit Symbol, einem Satz und Status. Auch ohne
  Fachwissen sieht man so auf einen Blick, was eingerichtet ist und was fehlt.
- **Apple Human Interface Guidelines** – die Tiefe kommt schrittweise (progressive disclosure): Zuerst steht das
  Häufige da, Seltenes erst auf Wunsch. Die Oberfläche bleibt dadurch ruhig, ohne dass etwas fehlt.

## 1. Das Menü besteht aus Dingen (Shopify-Prinzip)

- Hauptmenüpunkte sind Hauptwörter im Plural: Dinge, die man anlegt, ansieht und verwaltet (z. B. Kanäle, Geräte,
  Layouts, Medien, Datenquellen). Nie Tätigkeiten, nie Technikbegriffe.
- Höchstens 7 Hauptpunkte, höchstens 2 Ebenen.
- Oben steht die Übersicht (Startseite), unten getrennt die Einstellungen.
- Aktionen wie Durchsage und Notfall sind feste Schaltflächen in der Kopfzeile, keine Menüpunkte.

## 2. Jedes Ding hat dasselbe Gerüst (Azure-Prinzip, schlank)

- **Liste:** Tabelle mit Name, Status in Klartext, Verwendung und letzter Änderung. „+ Neu“ steht oben rechts,
  Filter und Suche über der Tabelle.
- **Detail:** Reiter in fester Reihenfolge:
  1. **Übersicht** – Status, wichtigste Werte, Schnellaktionen
  2. **1 bis 4 fachliche Reiter**
  3. **Verlauf** – Protokoll dieses Dings, falls vorhanden
- **Löschen** steht immer unten in der Detailseite, mit dem Hinweis, wo das Ding noch verwendet wird.
- **Unterobjekte** (z. B. Themen eines Live-Videos) erscheinen als Reiter oder Liste im Elternobjekt, nicht im
  Hauptmenü.
- **Bausteine (seit 0.72.2):** neue Seiten nutzen `cockpit/signagecast/bausteine.js` – `listenZeile()` für eine
  Listenzeile, `reiterLeiste()` / `reiterMarkieren()` / `reiterAnbinden()` für die Reiter einer Detailseite, `erweitert()`
  für einen eingeklappten Bereich „Erweitert“; eine Einstellungs-Kachel ist eine Zeile in `KACHELN` (`gemeinsam.js`). Die
  Verwaltung ist nach Dingen aufgeteilt (`kanaele.js`, `geraete.js`, `medien.js` …; Start in `tv.js`), der Datendienst
  ebenso (`app/api_*.py`).

## 3. Einstellungen wie in Home Assistant

- Die Einstellungen sind eine Kachelseite. Jede Kachel hat ein Symbol, einen Namen, einen Satz Beschreibung und einen
  Status (z. B. „verbunden“, „3 Konten“).
- Hierher gehört nur, was einmal global eingestellt wird: Allgemein, Home Assistant, Benachrichtigungen,
  Konten & Zugang, KI-Assistenten, Speicherorte, Durchsage-Pult und System (Zustand, Updates, Sicherung, Protokoll).
- Konten, Passwörter und Zugänge liegen an genau einer Stelle: **Konten & Zugang**.

## 4. Ruhe durch schrittweise Tiefe (Apple-Prinzip)

- Jede Seite zeigt oben das Häufige. Seltenes liegt unter einem einklappbaren „Erweitert“. Technische Felder
  (Kennung, Header, Ports) stehen immer dort.
- Zum Anlegen gibt es Assistenten mit wenigen Schritten, Erweitertes kommt zum Schluss.
- Hilfe gibt es als ⓘ mit einem Satz, keine Textwände.

## 5. Entscheidungsbaum für jede neue Funktion

Vor dem Bauen beantworten und im Pull Request nennen:

1. Legt man davon mehrere an und verwaltet sie? → **neues Ding.**
   Ist es Teil eines anderen Dings? → **Unterobjekt dort.**
   Nur wenn es eigenständig ist und häufig genutzt wird → **Hauptmenü.**
2. Ist es eine Eigenschaft oder ein Verhalten eines vorhandenen Dings? → **Abschnitt oder Reiter auf dessen
   Detailseite.**
3. Wird es einmal global eingestellt? → **Einstellungs-Kachel** (eine vorhandene erweitern, bevor eine neue entsteht).
4. Ist es eine einmalige Handlung? → **Schaltfläche am Ding oder in der Kopfzeile**, nie ein Menüpunkt.
5. Betrifft es Betrieb und Wartung? → **Einstellungen › System.**

Passt nichts davon: die Regel nicht biegen, sondern den Maintainer fragen (Issue oder Discussion).

## 6. Sprache

- Ein Begriff pro Sache, überall gleich. Maßgeblich ist das [Glossar](GLOSSARY.md) (Deutsch und Englisch).
- Status steht immer in Klartext („läuft“, „keine Verbindung seit 10 min“), nie nur als Farbe oder Code.
- Alte Adressen werden bei jeder Umstellung weitergeleitet (in `gemeinsam.js` die Tabelle `ALT`).

## 7. Doku

- UI-RULES ist Teil der offiziellen Doku und wird aus dem README (Abschnitt „Mitmachen“) und aus
  [CONTRIBUTING.md](../CONTRIBUTING.md) verlinkt.
- [MANUAL.md](MANUAL.md) erklärt vorne im Abschnitt „So ist die Verwaltung aufgebaut“ für Nutzer, ohne
  Entwicklerbegriffe: Dinge im Menü, Einstellungen als Kacheln, Aktionen in der Kopfzeile, Erweitert eingeklappt.
- Die Pull-Request-Vorlage hat das Pflichtfeld „Wo liegt die Funktion laut UI-RULES (Punkt 5)?“.
- Bei jeder Änderung am Menü werden UI-RULES, MANUAL und GLOSSARY im selben Commit nachgezogen.

## 8. Festgelegte Auslegung

Fälle, in denen die Regel nicht eindeutig war, und wie sie entschieden sind (seit 0.65):

1. **7 Hauptpunkte** zählen ohne Übersicht und Einstellungen; beide stehen getrennt am Anfang bzw. Ende.
2. **Konten & Zugang** enthält alles, womit man sich *bei SignageCast* anmeldet: Verwaltung, Durchsage-Pult,
   KI-Assistenten, Webhook. Zugangsdaten *zu fremden Diensten* (Home-Assistant-Token, Telegram, E-Mail, SMB/WebDAV,
   YouTube-API, Tailscale/Headscale) bleiben bei ihrer Verbindung; Konten & Zugang verlinkt sie.
3. **Automatik der Live-Videos** ist global und deshalb die Kachel „Live-Videos“; die Sammlung verlinkt sie.
4. **Themen** sind ein Unterobjekt der Sammlung (Live-Videos › Themen), je Kanal nur ausgewählt.
5. **Einspieler** gehören zu den Medien (eigene, geladene Videos mit Zeitplan).
6. **Fernstandorte** und **Live-Videos** sind zusätzliche Kacheln, weil keine vorhandene passt.
7. Der **Layout-Designer** ist ein Vollbild-Werkzeug; er gilt als fachlicher Reiter des Layouts.
8. **Verlauf je Ding** erscheint nur, wo das Protokoll den Eintrag einem Ding zuordnen kann.
9. **„Videostream ohne Zuschauer“** gehört zum Betrieb: Einstellungen › System › Zustand.
10. Ein **Detailfeld rechts** (Datenquellen, Live-Videos) ist erlaubt, wenn es dieselbe Reihenfolge hat; volle
    Detailseiten mit Reitern dort, wo mehrere Reiter nötig sind.
11. **Dinge mit Bild** (Layouts) behalten Kacheln mit Vorschau statt einer Tabelle; jede Kachel zeigt dieselben Angaben
    wie eine Tabellenzeile (Name, Status, Verwendung, letzte Änderung), darüber Suche und „+ Neu“ oben rechts.
12. **Kleine Dinge ohne eigene Detailseite:** einzelne Dateien (Bilder, Videos, PDFs) unter Medien › Dateien sowie
    einzelne Radiosender bleiben Listeneinträge mit Name, Verwendung und Löschen samt Hinweis, wo sie verwendet werden.
    Seit 0.72 klappt *Bearbeiten* die Zeile einer Datei auf (Name, Schlagwörter, Gültigkeit, Videofenster, in Playlist
    aufnehmen, löschen), statt eine eigene Seite zu öffnen.
13. **Medien › Dateien** (seit 0.72) ist die Mediathek: eine Tabelle für alle Bilder, Videos und PDFs; Playlists und das
    Videofenster nutzen diese Dateien.
14. **Medien › Playlists** (seit 0.73, vorher *Galerien*) ist ein Ding mit Liste und Detailseite (Übersicht mit
    *Wiedergabe*, Einträge, Zeitleiste, Verlauf). Dauer und Zeiten eines Eintrags sind Eigenschaften der Playlist, also im Reiter
    Einträge (Klick auf den Eintrag), nicht an der Datei. Gezeigt wird eine Playlist mit dem Layout-Baustein *Playlist*. Die globale Option *Videos umwandeln* steht unter Einstellungen › System › Zustand.
15. **Kanäle › Gruppen** (seit 0.82) – Kanalgruppen sind ein Ding mit Liste und Detailseite (Übersicht, Kanäle,
    Sammelaktionen, Verlauf; Löschen unten mit den Zugängen, die auf die Gruppe beschränkt sind). Entscheidungsbaum Punkt 1:
    man legt mehrere an und verwaltet sie, sie gehören zu den Kanälen → zweite Ebene unter *Kanäle*, kein Hauptpunkt. Eine
    Gruppe vererbt nichts; Sammelaktionen sind ein Reiter der Gruppe (einmalige Handlung am Ding). Gruppen als Ziel wählt
    man dort, wo Durchsage, Laufschrift oder Notfall-Vollbild gesendet werden; Gruppen als Beschränkung eines Zugangs unter
    *Konten & Zugang*.
16. **Aufruf** (seit 0.83) – kein neues Ding im Menü und keine neue Kachel: Die Warteschlange bedient man im
    **Durchsage-Pult** (eigene Seite für den Empfang), die Einstellungen (Anzeige-Art, Ziele, Vollbild) erweitern die
    vorhandene Kachel **Durchsage-Pult** (Punkt 3: erst eine Kachel erweitern), das Recht dafür ist ein Pult-Recht unter
    *Konten & Zugang*, der Teil am Bildschirm ist der Baustein *Aufruf*.
17. **Medien › Wiedergabe** (seit 0.84) – die Wiedergabeberichte werten Dateien über alle Kanäle aus: kein Ding, das man
    anlegt (keine eigenen Objekte), keine Eigenschaft einer einzelnen Datei (sie vergleicht viele) → eine Seite auf der
    zweiten Ebene von *Medien*, wo die Dateien sind. Die Zahl für eine Datei steht in ihrer aufgeklappten Zeile (Punkt 12).
    An/aus und Aufbewahrung sind globale Einstellungen des Betriebs → *Einstellungen › System › Protokoll* (erweitert
    einen vorhandenen Reiter, Punkt 5).
18. **Kompakt-Image** (seit 0.86) – Hostname und Streammodus stellt man einmal für den ganzen Server ein, sie gehören zum
    Betrieb → Karte *Kompakt-Image* unter *Einstellungen › System › Zustand* (Punkt 5, erweitert einen vorhandenen
    Reiter, keine neue Kachel, kein Menüpunkt). Sie erscheint nur auf dem Kompakt-Image. Das Gerät *Dieser Rechner (HDMI)*
    ist dasselbe wie beim Installations-ISO (kein zweiter Begriff). Uhrzeit- und Strom-Warnungen sind Einträge unter „Zu
    erledigen“ in der Übersicht, ihre Benachrichtigung ist ein Ereignis in den vorhandenen Benachrichtigungen.
19. **USB-Datenträger** (seit 0.87) – man trägt mehrere ein und verwaltet sie, sie sind aber nichts Eigenes: eine neue
    *Art* des vorhandenen Dings *Speicherort* unter *Einstellungen › Speicherorte* (Punkt 1 und 3, vorhandene Kachel
    erweitert, kein Menüpunkt). Gewählt wird nur aus den angeschlossenen Datenträgern, nie ein freier Pfad. Als Ziel der
    automatischen Sicherung erscheint er dort, wo Speicherorte schon wählbar sind (*Einstellungen › System › Sicherung*),
    „Abgezogen“ ist ein Eintrag unter „Zu erledigen“. In LXC und Docker gibt es die Art nicht – dort ist es ein *Ordner
    auf dem Server*.
20. **Fremde Schlüssel** (seit 0.88) – jedes Feld für einen Schlüssel eines fremden Dienstes hat:
    - einen direkten Link **genau** zu der Stelle beim Anbieter, wo man den Schlüssel anlegt bzw. die Schnittstelle
      aktiviert (keine Startseite), dazu **einen Satz** Anleitung. Links nur auf dauerhafte, offizielle Adressen des
      Anbieters und nur aus der zentralen Liste `cockpit/signagecast/anbieter.js` (`tests/test_anbieter.py` prüft das);
    - einen Knopf **„Testen“**, der genau die Daten abruft, die später angezeigt werden, und sie als Vorschau zeigt –
      kein bloßes Häkchen;
    - **konkrete Fehler** statt „Fehler“: was genau nicht stimmt und was zu tun ist.

    Beispiele: *Live-Videos › Automatik* – „YouTube Data API v3 aktivieren“ und „API-Schlüssel erstellen“ führen in die
    Google Cloud Console; „Testen“ zeigt drei echte Live-Videos zum ersten Suchbegriff; Fehler z. B. „Schlüssel gültig,
    aber die YouTube Data API v3 ist im Google-Projekt nicht aktiviert“ oder „Tageskontingent aufgebraucht“.
    *Einstellungen › Benachrichtigungen* – „BotFather öffnen“; „Testen“ zeigt Bot und Chat und schickt die
    Testnachricht; Fehler z. B. „Bot in Ordnung, aber er kennt diese Chat-ID nicht – zuerst dem Bot im Chat eine Nachricht schicken“. *Einstellungen ›
    Fernstandorte* – „OAuth-Client anlegen“ bzw. Anleitung von Headscale; „Testen“ zeigt, wie SignageCast im Tailnet
    heißt und wie viele Geräte darin sind. Home Assistant hat keinen Schlüssel (Anmeldung über vertrauenswürdige
    Netzwerke) und fällt deshalb nicht unter diese Regel.
21. **Verweise öffnen im Seitenpanel** (seit 0.88) – wo ein Ding auf ein anderes verweist, öffnet ein Klick dieses Ding
    als **Seitenpanel** rechts über der aktuellen Seite (Muster „Side Peek“). Das Panel zeigt die **normale
    Detailseite** mit allen Rechten der Rolle – keine zweite, abgespeckte Fassung (technisch: dieselbe Verwaltung in
    einem Rahmen, Adresse `#<seite>/<kennung>`). Schließen (✕, Esc, Klick daneben) führt genau dorthin zurück, wo man
    war; ungespeicherte Änderungen auf der Seite darunter bleiben erhalten, ungespeicherte im Panel fragen vorher nach.
    „Ganz öffnen“ wechselt auf die Seite selbst. Hat das verwiesene Ding ein Problem, steht am Verweis ein
    **Warnsymbol ⚠**; ein Klick darauf öffnet direkt die **Ursache** – auch in den Einstellungen (z. B. ein kaputter
    Speicherort statt der Datenquelle, die ihn nutzt, oder der ungültige YouTube-Schlüssel statt des Themas).
    Ein Verweis ist entweder der Name als Link (z. B. Kanäle einer Gruppe, Geräte eines Kanals, Kanäle eines Layouts,
    Playlists einer Datei) oder bei einer Auswahl ein Knopf **„Öffnen“** daneben (z. B. Layout eines Kanals, Kanal
    eines Geräts, Playlist eines Einspielers, im Layout-Editor die Quelle eines Bausteins). Strg/⌘-Klick öffnet den
    Verweis normal als Seite. „Zu erledigen“ in der Übersicht öffnet Einträge zu einem einzelnen Ding ebenso im Panel.
    Die Bausteine *Live-Video* und *Radio-Sender* zeigen, was der **Kanal** einstellt (Themen, eigene Medien,
    Einspieler, Sender) – ein Layout kann auf mehreren Kanälen laufen. Ihre Eigenschaften verweisen deshalb auf die
    Kanäle, die das Layout zeigen; dort hat jede Einstellung ihr eigenes „Öffnen“ (Entscheidung 2026-12-05).
22. **Google-Bewertungen** (seit 0.89) – man legt sie je Ort an und verwaltet sie, sie sind aber nichts Eigenes: eine
    neue *Art* des vorhandenen Dings *Datenquelle* (Punkt 1, kein Menüpunkt, wie USB beim Speicherort). Der Ort wird
    bei Google **gesucht und aus den Treffern gewählt**, nie eine Adresse oder Kennung eingetippt. Die **Freigabe je
    Bewertung** ist eine Eigenschaft dieser Quelle und steht als Abschnitt auf ihrer Detailseite (Punkt 2). Der
    **Google-Schlüssel** wird einmal global eingestellt; er steht als Karte „Google“ oben auf der Seite *Datenquellen*,
    weil nur Datenquellen ihn brauchen – wie der YouTube-Schlüssel bei *Live-Videos › Automatik* (Auslegung 3), mit
    allem aus Punkt 20 (Links zur Places API (New), zum Schlüssel und zu den Preisen; „Testen“ zeigt echte
    Bewertungen; konkrete Fehler), der Abschätzung der Abrufe im Monat und dem Schalter **Kostenlos bleiben** mit dem
    Stand des Monats (eine Eigenschaft des Schlüssels, deshalb auf derselben Karte). Den Baustein *Google-Bewertungen* gibt es
    im Layout-Editor unter *Daten*; nur er kann Google-Quellen wählen.
23. **Stimmung und Magisch** (seit 0.91) – nichts, was man anlegt oder verwaltet: der Baustein *Stimmung* ist eine neue
    Baustein-Art im Layout-Editor (Punkt 7) in der Elementleiste unter *Medien*; die Variante (Kamin, Lagerfeuer,
    Feuerschale, Kerzen) wird aus **Kacheln mit Bild** gewählt, *Funken* ist ein Schalter auf seinem Reiter *Inhalt*. Die
    Clips lädt der Server beim ersten Gebrauch selbst – keine Einstellung, keine Download-Seite; bis dahin steht das
    Standbild. Die vier Effekte von *Magisch* sind eine **Gruppe** in der vorhandenen Kachelauswahl des Reiters
    *Animation* (nur Verschwinden, unter den häufigen Effekten und in *Alle anzeigen*), kein neuer Reiter und keine neue Art.
24. **Stimmung: Gruppen und Qualität** (seit 0.93) – die Varianten stehen in **Gruppen** (Feuer, Wasser, Natur, Himmel)
    in derselben Kachelauswahl; *Qualität* (Standard/Hoch) ist eine Eigenschaft des Bausteins auf seinem Reiter *Inhalt*
    (Punkt 2). Ob ein Gerät 4K/H.265 abspielen kann, ist ein **Hinweis am Gerät** auf seiner Detailseite (Punkt 2) und
    als Warnsymbol am Baustein im Layout-Editor; *Auf Standard stellen* ist ein Knopf neben dem Hinweis (Punkt 4). Ein
    Clip, den ein Gerät nicht abspielen kann, erscheint unter „Zu erledigen“ in der Übersicht. Kein Menüpunkt, keine
    Kachel, keine neue Einstellung. Es gilt Regel 9.
25. **Saison-Deko und Schneefall** (seit 0.95) – nichts, was man anlegt oder verwaltet: *Saison-Deko* ist eine neue
    Baustein-Art im Layout-Editor (Punkt 7) in der Elementleiste unter *Text & Bild*; **Gruppe** (Weihnachten, Silvester)
    und **Objekt** werden aus **Kacheln mit Bild** gewählt, Farbe, Bewegung und Spiegeln stehen auf seinen Reitern
    *Inhalt* und *Aussehen*. Der Zeitraum ist der vorhandene auf dem Reiter *Wann*; neu ist dort nur der Schalter
    **jedes Jahr** (Punkt 2, eine Eigenschaft des Zeitraums). **Schneefall** ist eine Eigenschaft des Layouts und steht
    im Seitenreiter *Layout* (Punkt 2). Kein Menüpunkt, keine Kachel, keine neue Einstellung.
26. **Netzwerk des Kompakt-Images** (seit 0.98) – Heimnetz oder eigenes WLAN (*Inselbetrieb*) stellt man einmal für das
    ganze Gerät ein → eigene Kachel *Einstellungen › Netzwerk* (Punkt 3), kein Menüpunkt. Sie erscheint nur auf dem
    Kompakt-Image; anderswo gehört das Netzwerk dem Betriebssystem. Vor dem Umstellen nennt der Dialog den neuen Weg zur
    Verwaltung. Die Uhrzeit im Inselbetrieb ist ein Hinweis oben auf jeder Seite (mit Knopf, wenn sie abweicht), keine
    eigene Einstellung.

## 9. Der Nutzer entscheidet, SignageCast gibt Hinweise

Seit 0.93. Wahlmöglichkeiten werden **nicht** wegen fehlender oder vermuteter Hardware gesperrt und **nie heimlich
umgeschaltet**. Stattdessen steht ein klarer Hinweis dabei: was die Wahl braucht, welches Gerät sie vermutlich nicht
schafft, was sie kostet – und, wo es hilft, ein Knopf für die empfohlene Wahl, der erst **nach einem Klick** etwas ändert.
Gesperrt (ausgegraut, mit einem Satz warum) wird nur, was **technisch nicht existiert** oder **unsicher** wäre.

Beispiel Baustein *Stimmung*, Einstellung *Qualität*:

- „Hoch“ ist bei Lagerfeuer und Feuerschale ausgegraut: „Für diese Variante gibt es keine 4K-Aufnahme“ – die Fassung
  existiert nicht.
- Bei „Hoch“ steht immer, was es braucht (4K mit H.265, ein passendes Gerät, mehr Speicher auf den Playern) und wo es
  nicht läuft (Stream und eigene Player mit Debian-Chromium) – ehrlich statt geschönt.
- Meldet ein Gerät eines Kanals, dass es 4K/H.265 vermutlich nicht kann, erscheint ein Warnsymbol am Baustein und auf
  der Geräte-Detailseite mit „Auf Standard stellen“. Die Wahl bleibt „Hoch“, bis jemand klickt.
- Im Stream unter 4K: „Der Server rechnet 4K herunter – mehr Last, kein sichtbarer Gewinn“ – ein Hinweis, keine Sperre.
- Kann ein Gerät die Stufe trotzdem nicht abspielen, zeigt es das Standbild (nie ein schwarzes Bild) und meldet das; es
  spielt nicht stattdessen die andere Stufe.
