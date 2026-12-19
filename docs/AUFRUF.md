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
Bildschirm und wird sofort vergessen) und **Entfernen**. Beim Aufrufen gilt das Ziel des Eintrags; das oben gewählte Ziel
gilt für neue Einträge und für Einträge ohne Ziel.

- **Tastatur:** `Alt+N` springt in das Nummernfeld, `Enter` legt den Eintrag an, `Umschalt+Enter` ruft sofort auf, mit
  `Tab` erreicht man jeden Knopf der Liste.
- **Tablet:** große Knöpfe, schmal einspaltig.
- Ein Pult-Zugang, der nur bestimmte Fernseher darf, sieht nur die Ziele, deren Kanäle alle bei ihm liegen (Ziele ohne
  Kanal gar nicht) – und nur deren Einträge; Einträge ohne Ziel sehen nur unbeschränkte Pult-Zugänge. Ein beschränkter
  Zugang legt Einträge nur mit einem seiner Ziele an.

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
ohne Cloud) entsteht im Speicher und wird von dort abgespielt – auch sie wird nicht als Datei abgelegt. Bildschirmfotos
der Geräte (die einen Aufruf zeigen können) hält SignageCast seit 0.83 ebenfalls nur im Speicher. Das prüfen automatische
Tests bei jeder Version (Testname nach Aufrufen in keiner Datei, Datenbank, Protokoll und Sicherung; Bildschirmfoto ohne
Datei). Der Dienst schreibt bei einem Absturz kein Speicherabbild (`LimitCORE=0`; im Docker-Container legt das die
Container-Umgebung fest). Wie jeder Arbeitsspeicher kann auch dieser vom Betriebssystem in eine Auslagerungsdatei (Swap)
geschrieben werden – wer das ausschließen will, betreibt den Server ohne Swap oder mit verschlüsseltem Swap.

**Wie lange?** **Erledigt** oder **Entfernen** löscht einen Eintrag sofort (auch aus dem Speicher). Sonst leert sich die
Warteschlange **spätestens um Mitternacht** und **bei jedem Neustart** des Dienstes. Der Ton eines Aufrufs bleibt bis
*Erledigt* oder *Entfernen* im Speicher (seit 0.93.1, vorher bis zu 5 Minuten länger), höchstens 5 Minuten.

**Wer sieht die Namen?**
- Am Pult nur Zugänge mit dem Recht „Aufrufe bedienen“ (Passwort, Sitzung, nur im Heimnetz; Zugänge für bestimmte
  Fernseher sehen nur ihre Ziele und deren Einträge).
- Am Bildschirm nur in der Anzeige-Art *Nachname* oder *voller Name*. Mit **„nur die Nummer“ (Standard)** gelangt kein Name
  zu den Bildschirmen, in die Ansage oder ins Netz außerhalb des Pults.
- Über die API: Namen können übergeben, aber nicht gelesen werden. KI-Assistenten (MCP): weder noch.
- Zugänge der Verwaltung sehen in der Live-Vorschau die Bildschirme – bei *Nachname* oder *voller Name* also auch Namen.

**Übertragung:** Pult (Port 8890) und Bildschirme sind im lokalen Netz. Das Pult versteht http und https – für Namen
**https** verwenden (`https://<IP>:8890/pult`). Die API gibt es nur über https. Player im Direktmodus speichern Aufrufe
nicht (auch nicht in ihrer Offline-Kopie). Wer Bildschirme per **Videostream** (Port 8888, ohne Anmeldung im Heimnetz)
betreibt, sollte bei Namen bedenken, dass jeder im Netz den Stream ansehen kann – dafür ist „nur die Nummer“ gedacht.

**Grenzen, die der Betreiber kennen sollte:**
- Was am Bildschirm steht, ist für Anwesende sichtbar – die Anzeige-Art bestimmt, ob das ein Name ist.
- Ein **Bildschirmfoto** eines Geräts (Verwaltung › Geräte › Bild) zeigt, was gerade läuft – also auch einen Aufruf. Es
  liegt nur im Speicher (um Mitternacht und nach einem Neustart weg), kann aber bis dahin von jedem Zugang der Verwaltung
  (jede Rolle, auch *Nur lesen*) angesehen und heruntergeladen werden. Vorschaubilder von Layouts zeigen nie Aufrufe;
  das Live-Bild eines Stream-Kanals in der Verwaltung zeigt, was der Stream zeigt – also auch einen Aufruf.
- Freie **Durchsagen** (Textfeld des Pults) sind kein Teil des Aufrufsystems: ihr Text wird zwar nicht protokolliert, die
  Sprachdatei einer Durchsage liegt aber bis zu ihrem Ende im Datenverzeichnis. Für Namen das Aufrufsystem nutzen.

**Für Arztpraxen:** **Nummern statt Namen** anzeigen. Ein Name am Bildschirm im Wartezimmer macht für alle Anwesenden
sichtbar, wer bei welchem Arzt oder in welchem Raum an der Reihe ist. Im **Stream-Modus** ist der Stream eines Kanals im
Netz ohne Anmeldung abrufbar (Port 8888) – Bildschirme im **Direktmodus** betreiben oder Bildschirme und Server in ein
eigenes Netz legen (siehe [SECURITY.md](../SECURITY.md) und [GO-LIVE.md](GO-LIVE.md#deutsch)).

**Rechtsgrundlage, Informationspflicht und Einwilligung** legt der Betreiber fest (z. B. Aushang im Wartezimmer zur
Anzeige-Art). SignageCast überträgt nichts an Dritte.
