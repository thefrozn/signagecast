# SignageCast – Rechtliches

[README](../README.de.md) · [Dokumentation](README.md#deutsch) · [English](LEGAL.md)

## YouTube und gewerbliche Nutzung

Die Live-Kameras kommen über den offiziellen Einbett-Player von YouTube. Die YouTube-Bedingungen erlauben **nur die
private, nicht-gewerbliche Nutzung**. Wer SignageCast in Praxis, Laden, Gaststätte, Hotel, Verein oder an einem anderen
öffentlichen oder gewerblichen Ort betreibt, ist für das Zeigen von YouTube-Streams dort selbst verantwortlich: YouTube-
Bedingungen, Bedingungen des Kamera-Betreibers und – bei Ton – GEMA prüfen. Der einfache Weg: **nur eigene Medien**
zeigen. Die Geschäftsvorlagen tun das ab 0.61 (Videofenster → *Was zeigen* → „nur eigene Medien“); bei anderen Layouts
dort einstellen oder je Kanal (Kanäle → *Videofenster zeigt*). Im **Stream-Modus** nimmt der Server das Bild
auf und gibt es an die Fernseher weiter; für den privaten Gebrauch zu Hause ist das in Ordnung – gewerblich oder
öffentlich besser den **Direktmodus** nehmen, dann spielt jeder Fernseher den offiziellen Player selbst, oder beim Kanal
*YouTube auch im Stream-Modus zeigen* ausschalten (seit 0.63; der Stream zeigt dann eigene Medien, Fernseher und Geräte
im Direktmodus behalten YouTube).

**Suche und Prüfung:** Ohne weitere Einrichtung ruft SignageCast öffentliche YouTube-Seiten automatisch ab (nächtliche
Suche, Live-Prüfung) – sparsam und mit Pause, wenn YouTube „zu viele Anfragen“ meldet, aber die YouTube-Bedingungen
erlauben automatisierten Abruf eigentlich nicht. Seit 0.63 lässt sich ein eigener, kostenloser Schlüssel für die
**YouTube Data API v3** eintragen (Live-Videos → Automatik): Suche und Prüfung laufen dann über die offizielle
Schnittstelle (etwa 100 Einheiten je Suchbegriff und Nacht, 10 000 am Tag frei). Oder die Suche ausschalten und nur
selbst eingetragene Streams behalten.

**Musik und Ton in der Öffentlichkeit:** Sobald SignageCast an einem öffentlichen oder gewerblichen Ort Ton abspielt –
Internetradio, Originalton der Live-Kameras, Einspieler oder eigene Videos –, ist das eine öffentliche Wiedergabe. Dafür
braucht es fast überall eine Lizenz der zuständigen Verwertungsgesellschaft, z. B. GEMA (Deutschland), AKM (Österreich),
SUISA (Schweiz), PRS for Music/PPL (Großbritannien), ASCAP, BMI, SESAC oder GMR (USA), SACEM (Frankreich) oder SIAE
(Italien). Dass ein Sender frei im Internet zu hören ist, ersetzt diese Lizenz nicht. Wer SignageCast öffentlich nutzt,
muss sich selbst darum kümmern – ohne Lizenz am besten den Ton ausschalten oder nur selbst lizenzierte Musik verwenden.
Zu Hause gilt das nicht. Das ist keine Rechtsberatung.

## Google-Bewertungen (seit 0.89)

SignageCast liest Google-Bewertungen nur über Googles offizielle **Places API (New)** mit deinem eigenen Schlüssel, nie
durch Auslesen von Google-Maps-Seiten. Die [Nutzungsbedingungen der Google Maps Platform](https://cloud.google.com/maps-platform/terms)
(geprüft 2026-12-05, Abschnitt 3.2.3) verbieten, Bewertungen zu kopieren und zu speichern und Inhalte zwischenzuspeichern,
außer was die Service Specific Terms erlauben – für die Places API nur die **Place ID** (unbegrenzt) und Breite/Länge
(30 Tage). SignageCast speichert deshalb nur die Place ID und deine Freigabe je Bewertungs-Kennung; es holt Bewertungen
nur, solange ein Bildschirm den Baustein zeigt, höchstens einmal je Abstand (Standard 60 Minuten, höchstens einmal täglich), und hält sie bis zum
nächsten Abruf nur im Arbeitsspeicher – nie auf Platte, in Sicherungen, im Verlauf eines Diagramms oder auf der Karte eines Players; ohne
Internet blendet sich der Baustein aus.

**Restrisiko (Grauzone):** Die Antwort bis zum nächsten Abruf (bei „einmal täglich“ bis zu 24 Stunden) im Arbeitsspeicher zu halten und Bewertungs-Kennungen für
die Freigabe zu speichern, ist streng gelesen ebenfalls eine Art Zwischenspeichern, das die Bedingungen nicht ausdrücklich
erlauben. Bewertungen nur ausgewählt zu zeigen (nur freigegebene), ist nur mit dem Hinweis erlaubt, dass es eine Auswahl
ist – der Baustein zeigt immer „Ausgewählte Bewertungen“. Er zeigt außerdem die von Google verlangte Namensnennung (Name
und Bild des Autors, „Google Maps“ unverändert, Zeitpunkt) und wahlweise einen QR-Code zum Ort. Ob deine Nutzung zu den
Bedingungen (und Googles [Richtlinien](https://developers.google.com/maps/documentation/places/web-service/policies) zu
Namensnennung und Anzeige) passt, liegt in deiner Verantwortung; Kosten entstehen in deinem Google-Konto (1.000 Abrufe mit
Bewertungen im Monat frei, danach 25 $ je 1.000 – siehe [Preisseite](https://developers.google.com/maps/billing-and-pricing/pricing)).
*Kostenlos bleiben* zählt nur die Abrufe dieser Installation – andere Nutzung desselben Rechnungskontos nicht.
Keine Rechtsberatung.

## Haftung und Gewährleistung

SignageCast ist kostenlos und wird ohne Gegenleistung bereitgestellt; die Nutzung erfolgt auf eigene Gefahr. Gehaftet
wird nur für Vorsatz und grobe Fahrlässigkeit sowie für Schäden aus der Verletzung von Leben, Körper oder Gesundheit,
soweit das Gesetz dies zwingend vorschreibt (für Mängel nur bei arglistigem Verschweigen). Keine Gewähr für
Verfügbarkeit und Fehlerfreiheit, für Inhalte und Dienste Dritter (z. B. YouTube-Streams, Datenquellen, Wetter,
Tailscale) sowie für Schäden an Geräten, Daten oder Netzen. Vor Updates eine Sicherung anlegen; Fernzugriff,
Fernwartung und angebundene Dienste liegen in der Verantwortung des Betreibers. Die Haftungsregeln der
[PolyForm Internal Use License 1.0.0](../LICENSE) gelten daneben, soweit sie nach deutschem Recht wirksam sind.

## Danke

Besonderer Dank an **[RaspiSignage](https://github.com/boschkundendienst/raspisignage)** von boschkundendienst – das
Raspberry-Pi-Signage-Projekt war die Inspiration für einen selbst betriebenen Bildschirm, den „normale“ Menschen im
Browser verwalten. SignageCast enthält keinen Code daraus, der Ansatz (Zeichnen und Streamen auf dem Server) ist ein anderer.
