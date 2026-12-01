# SignageCast – Aufrufsystem für Praxen (seit 0.83)

[English](CALLING.md) · [Handbuch](MANUAL.md) · [API](API.md) · [← README](../README.de.md)

Patienten oder Kunden warten im Wartezimmer und werden aufgerufen: am Bildschirm erscheint die Nummer (oder der Name) mit
dem Raum, dazu ein Gong und eine Ansage. Bedient wird das am **Durchsage-Pult** (Empfang, Tablet) – oder von der
Praxissoftware über die API.

## Einrichten

1. **Einstellungen › Durchsage-Pult › Aufruf (Wartezimmer):** *Aufrufsystem an*, die **Anzeige-Art** wählen und die
   **Ziele** anlegen – Räume oder Schalter, z. B. „Behandlungsraum 2“, je Ziel die Kanäle oder Kanalgruppen, die den Aufruf
   zeigen. Optional **Vollbild** (Sekunden), **Gong** und **Sprachausgabe** (die Stimme des Pults).
2. **Konten & Zugang › Durchsage-Pult:** beim Pult-Zugang des Empfangs das Recht **„darf Aufrufe bedienen“** anhaken. Ohne
   dieses Recht sieht ein Pult die Warteschlange gar nicht (sie kann Namen enthalten).
3. **Layout des Wartezimmers:** den Baustein **„Aufruf (Wartezimmer)“** einfügen – er zeigt die letzten Aufrufe mit Ziel.

| Anzeige-Art | Am Bildschirm und in der Ansage | Hinweis |
|---|---|---|
| **nur die Nummer** (Standard) | „Nummer 17 → Behandlungsraum 2“ | Kein Name verlässt das Pult. Ein Name im Pult dient nur dem Personal. Eine Nummer ist Pflicht. |
| Nachname mit Anrede | „Frau Mustermann → Behandlungsraum 2“ | Anrede Frau/Herr/keine, Nachname = letztes Wort des Namens |
| voller Name | „Frau Erika Mustermann → Behandlungsraum 2“ | |

## Bedienen (Pult)

Oben im Pult steht die Karte **Aufruf**: Nummer, Ziel, optional Anrede und Name eingeben, dann **In die Warteschlange**
oder **Sofort aufrufen**. In der Liste je Eintrag **Aufrufen** (danach **Erneut aufrufen**), **Erledigt** (verschwindet vom
Bildschirm) und **Entfernen**. Ein Ziel, das oben gewählt ist, gilt beim Aufrufen.

- **Tastatur:** `Alt+N` springt in das Nummernfeld, `Enter` legt den Eintrag an, `Umschalt+Enter` ruft sofort auf, mit
  `Tab` erreicht man jeden Knopf der Liste.
- **Tablet:** große Knöpfe, schmal einspaltig.
- Ein Pult-Zugang, der nur bestimmte Fernseher darf, sieht nur die Ziele, deren Kanäle alle bei ihm liegen – und nur
  deren Einträge.

**Ohne Server keine Aufrufe.** Die Bildschirme holen Aufrufe live vom Server. Ist die Verbindung weg, erscheint kein
Aufruf – auch nicht auf einem Player, der sonst offline weiterspielt. (Das Pult läuft selbst auf dem Server.)

## Praxissoftware (API)

Über die [REST-API](API.md) (`https://<IP>:19090/api/v1`, Token mit *lesen und schreiben*):

```sh
SC=https://192.168.1.50:19090/api/v1
TOKEN=sct_...
# anlegen und gleich aufrufen – Name nur im Arbeitsspeicher von SignageCast
curl -sk -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
     -d '{"number": "17", "salutation": "ms", "name": "Erika Mustermann", "target": "raum2", "call_now": true}' "$SC/aufrufe"
# Warteschlange (ohne Namen), erneut aufrufen, erledigt
curl -sk -H "Authorization: Bearer $TOKEN" "$SC/aufrufe"
curl -sk -X POST -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"again": true}' "$SC/aufrufe/<id>/aufruf"
curl -sk -X POST -H "Authorization: Bearer $TOKEN" "$SC/aufrufe/<id>/erledigt"
```

`target` ist die Kennung eines Ziels (`GET /aufrufe` nennt sie unter `targets`). Die Liste der Warteschlange enthält
**nie** Namen (`has_name` sagt nur, ob einer da ist). KI-Assistenten (MCP) können Einträge nur mit Nummer anlegen und Namen
weder lesen noch übergeben.

## Datenschutz (zum Weitergeben an den Datenschutzbeauftragten)

**Was wird verarbeitet?** Je Eintrag der Warteschlange: eine Nummer, optional Anrede und Name einer Person, das Ziel
(Raum/Schalter), Uhrzeiten von Anlegen und Aufruf, Status. Keine weiteren Angaben (kein Geburtsdatum, keine Diagnose).

**Wo liegen die Daten?** Ausschließlich im **Arbeitsspeicher** des SignageCast-Dienstes auf dem eigenen Server im eigenen
Netz. Sie werden **nie** geschrieben in: Datenbank, Dateien, Änderungsprotokoll, Verlauf, Sicherungen, Benachrichtigungen,
Wiedergabeberichte oder Server-Logs (der Dienst protokolliert keine Anfragen). Die Ansage (Sprachausgabe mit Piper, lokal,
ohne Cloud) entsteht im Speicher und wird von dort abgespielt – auch sie wird nicht als Datei abgelegt. Das prüft ein
automatischer Test bei jeder Version (Testname nach Aufrufen in keiner Datei, Datenbank, Protokoll und Sicherung).

**Wie lange?** Die Warteschlange leert sich **spätestens um Mitternacht** und **bei jedem Neustart** des Dienstes.
Erledigte Einträge verschwinden nach 30 Minuten aus der Liste; ein Aufruf bleibt höchstens bis „Erledigt“ am Bildschirm.
Der Ton eines Aufrufs bleibt höchstens 5 Minuten im Speicher.

**Wer sieht die Namen?**
- Am Pult nur Zugänge mit dem Recht „Aufrufe bedienen“ (Passwort, Sitzung, nur im Heimnetz; Zugänge für bestimmte
  Fernseher sehen nur ihre Ziele).
- Am Bildschirm nur in der Anzeige-Art *Nachname* oder *voller Name*. Mit **„nur die Nummer“ (Standard)** gelangt kein Name
  zu den Bildschirmen, in die Ansage oder ins Netz außerhalb des Pults.
- Über die API: Namen können übergeben, aber nicht gelesen werden. KI-Assistenten (MCP): weder noch.

**Übertragung:** Pult (Port 8890) und Bildschirme sind im lokalen Netz. Das Pult versteht http und https – für Namen
**https** verwenden (`https://<IP>:8890/pult`). Die API gibt es nur über https. Player im Direktmodus speichern Aufrufe
nicht (auch nicht in ihrer Offline-Kopie). Wer Bildschirme per **Videostream** (Port 8888, ohne Anmeldung im Heimnetz)
betreibt, sollte bei Namen bedenken, dass jeder im Netz den Stream ansehen kann – dafür ist „nur die Nummer“ gedacht.

**Grenzen, die der Betreiber kennen sollte:**
- Was am Bildschirm steht, ist für Anwesende sichtbar – die Anzeige-Art bestimmt, ob das ein Name ist.
- Ein **Bildschirmfoto** eines Geräts (Verwaltung › Geräte › Bild) zeigt, was gerade läuft – also auch einen Aufruf.
  Vorschaubilder der Verwaltung zeigen nie Aufrufe.
- Freie **Durchsagen** (Textfeld des Pults) sind kein Teil des Aufrufsystems: ihr Text wird zwar nicht protokolliert, die
  Sprachdatei einer Durchsage liegt aber bis zu ihrem Ende im Datenverzeichnis. Für Namen das Aufrufsystem nutzen.

**Rechtsgrundlage, Informationspflicht und Einwilligung** legt der Betreiber fest (z. B. Aushang im Wartezimmer zur
Anzeige-Art). SignageCast überträgt nichts an Dritte.
