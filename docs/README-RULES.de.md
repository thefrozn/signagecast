# SignageCast README-Regel

[English](README-RULES.md) · [Dokumentation](README.md#deutsch) · Gilt für `README.md` und `README.de.md`; geprüft von `tests/test_readme.py`.

## 0. Vorbild
Das README folgt dem Aufbau erfolgreicher Selfhosting-Projekte (Uptime Kuma,
Immich, Homepage): ein Versprechen, ein Bild, sofort ausprobieren, kurze Liste,
alles andere in der Doku. Das README ist das Schaufenster, nicht das Handbuch.

## 1. Feste Reihenfolge (nichts dazwischen, nichts davor)
1. Logo (Wortmarke, hell/dunkel wie heute; seit 0.94 die polierte Fassung `docs/logo/signagecast-wortmarke-poliert-*`:
   animiertes WebP, Standbild-PNG bei „weniger Bewegung“, die Original-SVGs bleiben).
2. Ein Satz, höchstens 15 Wörter, als Nutzen für den Leser formuliert.
   Er nennt: selbst gehostet, ohne Cloud, ohne Abo. Kein Technikbegriff.
3. Höchstens drei Badges: Release, Tests, Lizenz.
4. Genau vier Links: Live-Demo · Installieren · Doku · Deutsch.
5. Das Hauptbild (Abschnitt 8), darunter eine Zeile
   "Neu in vX.Y: <ein Satz>" mit Link zum Changelog. Diese Zeile wird bei
   jedem Release ersetzt, nie verlängert. Die Demo-Videos werden ebenfalls
   aus dieser Bildunterschrift verlinkt, nicht als eigener Block.
6. "Ausprobieren": Live-Demo-Link und GENAU EIN Installationsbefehl (Docker).
   Darunter eine Zeile: "Proxmox, Raspberry Pi, ISO, NAS: siehe Installation".
7. "Was es kann": höchstens 8 Punkte, je eine Zeile, Nutzen zuerst
   ("Dein Wartezimmer zeigt …", nicht "Unterstützt …").
8. Galerie: höchstens 4 Bilder in einem 2x2-Raster, alle im gleichen Format.
9. "Mehr erfahren": Linkliste in die Doku, gruppiert wie in Abschnitt 4.
10. Mitmachen, Unterstützen, Lizenz: je eine Zeile mit Link.

## 2. Grenzen
- Höchstens 800 Wörter je Sprache (ohne Code und Bild-Alternativtexte).
- Höchstens 10 Überschriften, höchstens 2 Ebenen.
- Keine Tabellen außer der Galerie. Keine Rechtstexte, keine Testberichte,
  keine Versionshinweise außer der Zeile "Neu in", keine Messwerte.
- Was nicht in Abschnitt 1 passt, gehört in die Doku.

## 3. Bildregeln (alle Bilder)
- Alle Bilder 16:9, gleiche Farbwelt, helle Vorlagen bevorzugt.
- Höchstens ein Verwaltungsbild in der Galerie (der Layout-Editor).
- Jedes Bild mit Alternativtext in der jeweiligen Sprache.
- Kurze Schleifen höchstens 10 Sekunden, unter 5 MB, mit Standbild als Ersatz.

## 4. Doku nach vier Arten (Diátaxis)
docs/README.md wird die Startseite der Doku mit genau vier Gruppen:
- Loslegen: Installation, erster Bildschirm, Pi-Server, Tour.
- Aufgaben lösen: Handbuch/FAQ, Aufrufsystem, Player, Fernstandorte.
- Nachschlagen: API, MCP, Layout-Format, Glossar, Hardware.
- Verstehen: Wie es funktioniert, UI-Regel, README-Regel, Tests,
  Sicherheit, Rechtliches.
Neue Seiten: zuerst ins Glossar, Benennung wie bestehende Dateien.
Die heutigen README-Abschnitte zu YouTube/gewerblicher Nutzung und Haftung
ziehen um nach docs/LEGAL.md (EN) und docs/LEGAL.de.md (DE), die ausführliche
Funktionsliste nach docs/FEATURES.md (EN) und docs/FEATURES.de.md (DE).

## 5. Neue Funktionen
Eine neue Funktion kommt nur dann in "Was es kann", wenn ein Erstbesucher ohne
sie das Projekt anders einschätzen würde. Dann ersetzt sie einen der 8 Punkte,
die Liste wird nicht länger. Alles andere: Doku und CHANGELOG.

## 6. Durchsetzung
- Test in tests/: prüft für README.md und README.de.md Wortzahl, Zahl der
  Überschriften, Zahl der Badges, Reihenfolge der Abschnitte aus 1., die
  Zeile "Neu in" mit der aktuellen Version, und dass alle Links und Bilder
  existieren. Bricht bei Verstoß ab.
- Die Beschreibung des Repos auf GitHub (About) nutzt denselben Satz wie
  Abschnitt 1, Punkt 2.

## 7. Sprache
Englisch und Deutsch inhaltlich gleich, gleiche Reihenfolge, gleiche Bilder.
Kurze Sätze, kein Werbeton, keine Superlative.

## 8. Hauptbild je Release (Mockup)
Bei jedem Release entsteht ein neues Hauptbild, damit Besucher sofort sehen,
dass sich etwas getan hat. Der Aufbau des README ändert sich dabei nicht.

Inhalt
- Der Bildschirm zeigt die echte TV-Seite des neuen Release, aufgenommen auf
  einer Testinstanz. Keine erfundenen Funktionen, keine nachträglich
  bearbeiteten Inhalte auf dem Bildschirm.
- Bringt das Release etwas Sichtbares auf dem Bildschirm, zeigt das
  Hauptbild genau das (z. B. einen neuen Baustein).
- Der Screenshot wird perspektivisch korrekt in ein Foto eines echten Raums
  mit Fernseher eingesetzt. Räume wechseln je Release: Wartezimmer, Empfang,
  Theke/Imbiss, Wohnzimmer, Hotel-Lobby, Büro.
- Vorlage und Raum passen zusammen (Praxis-Vorlage im Wartezimmer usw.).
- Ein Raum kommt erst wieder dran, wenn alle sechs Räume einmal dran waren (Nachtrag 2026-12-09).

Animation (Nachtrag 2026-12-09)
- Das Hauptbild ist animiert: Auf dem Bildschirm läuft mindestens ein Effekt aus dem Layout-Designer. Das Werkzeug lost
  je Art (Erscheinen, Betonung, Verschwinden) einen Effekt aus – fest je Version, ohne die Effekte der letzten drei
  Hauptbilder. Bringt ein Release selbst neue Effekte oder Bausteine, wird einer davon genommen statt ausgelost.
- Die Effekte sind normale Einstellungen am Baustein (Beispieldaten: `animation_element`). Aufgenommen wird Bild für
  Bild: Alle anderen Bewegungen der Seite stehen still, je Bild wird der Effekt mit denselben Keyframes wie in der
  TV-Seite an genau diesen Zeitpunkt gesetzt. So geht kein Bild verloren und nichts ruckelt.
- Ablauf als nahtlose Schleife von 6–8 Sekunden: unsichtbar – Erscheinen – stehen – Betonung – stehen – Verschwinden –
  unsichtbar. Außerhalb des Fernsehers bewegt sich nichts.
- Im README steht ein animiertes WebP in einem `<picture>`; bei „weniger Bewegung“ (`prefers-reduced-motion`) zeigt der
  Browser stattdessen das Standbild-JPG. Das Standbild ist ein Moment, in dem der Baustein ganz zu sehen ist.

Was auf dem Bildschirm zu sehen ist
- Gepflegte Beispieldaten, die nach echtem Betrieb aussehen: sinnvolle,
  freundliche Texte (z. B. Öffnungszeiten, Willkommensgruß, Tagesangebot),
  realistische Werte, schönes oder zur Jahreszeit passendes Wetter.
- Echte, frei lizenzierte Bilder in Galerien und Playlists, keine Platzhalter,
  kein "Lorem ipsum", keine Testnamen, keine Fehlermeldungen oder leeren
  Bausteine, kein Hinweis wie "keine Verbindung".
- Kein Live-Video von YouTube und kein fremdes Logo auf dem Bildschirm.
- Lege diese Beispieldaten einmal als festen Satz unter werkzeug/ an
  (je Vorlage), damit jedes Hauptbild denselben Qualitätsstand hat.

Jahreszeit (nach Release-Datum)
- Winter Dez–Feb: warmes Licht innen, Winterstimmung draußen oder im
  Hintergrund der Vorlage. Frühling Mär–Mai: hell, frisches Grün.
  Sommer Jun–Aug: sonnig, kräftige Farben. Herbst Sep–Nov: warme Töne.
- Die Jahreszeit zeigt sich über Raumfoto, Licht und Hintergrund der Vorlage.
  Keine Feiertagsmotive, keine Kitsch-Deko.

Größe und Lesbarkeit (Nachtrag 2026-12-04)
- Der Bildschirm des Fernsehers füllt mindestens 40 % der Breite des fertigen Hauptbilds. Die Qualitätsprüfung misst
  das aus den Ecken in der JSON-Datei und bricht darunter ab.
- Das Raumfoto darf beim Zuschneiden höchstens um den Faktor 1,25 vergrößert werden. Daraus folgt für die Auswahl: Im
  Original ist der Fernseher breit genug, dass 40 % ohne stärkere Vergrößerung erreichbar sind (mindestens 512 px
  Bildfläche). Fotos, die das nicht schaffen, werden nicht verwendet.
- Der Screenshot der TV-Seite wird erst nach dem Zuschneiden in voller Zielauflösung eingesetzt, damit er scharf bleibt.
- Der Raumtyp ist auf den ersten Blick erkennbar (ein Wartezimmer sieht aus wie ein Wartezimmer, nicht wie eine
  Hotellobby). Nichts im Bild zieht den Blick stärker an als der Bildschirm, z. B. keine auffällige Technik an der Decke,
  keine großen Bilder an der Wand daneben.
- Alle Texte auf dem Bildschirm sind bei 800 px Anzeigebreite lesbar. Die Prüfung nimmt dafür die kleinste sichtbare
  Schrift: mindestens 1,5 % der Bildhöhe.

Raumfotos
- Nur echte Fotos mit freier Lizenz (CC0, Unsplash- oder Pexels-Lizenz).
  Einmal gesammelt unter docs/img/raeume/ mit Quelle und Lizenz je Foto in
  docs/img/raeume/LIZENZEN.md. Keine KI-generierten Fotos.
- Keine erkennbaren Personen, keine fremden Marken oder Logos im Bild.
- Gibt es kein freies Foto des Raums mit passendem Fernseher, ist ein Mockup erlaubt: echtes Raumfoto, der Fernseher
  (markenlos, in der Perspektive der Wand) eingezeichnet. In `LIZENZEN.md` als Mockup gekennzeichnet.

Qualitätsprüfung (automatisch, alle müssen bestehen)
- Helligkeit: mittlere Luminanz über einem festen Mindestwert, kein Bild
  überwiegend dunkel; Sättigung über einem Mindestwert.
- Text auf dem Bildschirm bei halber Bildgröße noch lesbar (größte Schrift
  der Vorlage mindestens 2 % der Bildhöhe).
- Bildschirm füllt den Fernseher exakt aus, keine Ränder, keine Verzerrung
  über 2 % an den Ecken.
- 16:9, 1600 px breit, Alternativtext DE/EN. Standbild JPG unter 400 KB, Animation WebP höchstens 3 MB.
- Animation (seit 2026-12-09): Schleife 6–8 Sekunden und endlos; im Fernseher bewegt sich sichtbar etwas, außerhalb
  nichts; erstes und letztes Bild gleich (nahtlos); jedes Bild hell genug. Die Werte stehen in
  `<version>-pruefung.json` neben dem Bild.
- Das Werkzeug liegt unter werkzeug/ und gehört nicht zum Produkt; dort ist
  eine Bildbibliothek erlaubt, im Produkt nicht.

Ablauf
- Pro Release drei Varianten erzeugen, Prüfung laufen lassen, die beste
  nehmen. Neues Bild und neue Zeile "Neu in" gehören zum Release-Ablauf und
  werden im standardisierten Release-Test geprüft.
- Beim ersten Mal: HALTEPUNKT. Raumfotos, Beispieldaten, alle drei Varianten
  und die Prüfwerte zeigen und auf mein OK warten. Danach ohne Rückfrage.
- Im Repo bleiben nur die letzten vier Hauptbilder, ältere werden entfernt
  (sie bleiben in der Git-Geschichte).
- Im Abschlussbericht jedes Release: Link zum neuen Bild.
- Social Preview (Nachtrag 2026-12-10): fest und ohne Versionsbezug, `docs/logo/signagecast-vorschau.jpg` (JPG seit 0.94, unter 300 KB),
  1280 × 640 px (GitHub-Empfehlung). Logo, Nutzensatz und Fernseher mit echter TV-Seite; Logo und Satz links, damit
  sie auch in der kleinen Messenger-Vorschau lesbar sind. Kein „Open Source“, keine fremden Logos. Wird nicht je
  Release neu hochgeladen, nur wenn sich Logo oder Nutzensatz ändern.
- Nach dem Nachtrag 2026-12-09 (Animation) gilt der Haltepunkt einmal neu: drei
  Varianten, Prüfwerte und ausgeloste Effekte zeigen, auf OK warten.
