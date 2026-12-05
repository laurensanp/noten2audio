# iPhone: Kurzbefehl „Noten → Audio“

Foto in der Fotos-App teilen (oder Kurzbefehl direkt starten) → Takte und Tempo eingeben → MP3 spielt.

Vorher: Server läuft am PC, und `http://<PC-IP>:8000` öffnet sich in Safari am iPhone.

## Installieren

Am iPhone in Safari öffnen:
**https://github.com/laurensanp/noten2audio/releases/download/kurzbefehl/Noten2Audio.shortcut**

Beim Hinzufügen fragt iOS nach der Adresse deines PCs und dem Instrument. Später änderbar in den ersten
beiden Textfeldern des Kurzbefehls.

Die Datei baut [kurzbefehl.py](../kurzbefehl.py); GitHub Actions signiert sie auf macOS mit `shortcuts sign`
(Apple importiert nur signierte Kurzbefehle) und legt sie ins Release `kurzbefehl`.

## Von Hand bauen (falls der Download nicht klappt)

Kurzbefehle-App → **+** → oben auf den Namen tippen → „Noten → Audio“.
Unten ⓘ → **Im Share-Sheet anzeigen** an, Typen nur **Bilder**.
„Wenn keine Eingabe“: **Fotos auswählen** (oder „Foto aufnehmen“).

Dann diese Aktionen in dieser Reihenfolge:

1. **Text** → `http://192.168.178.20:8000` (deine PC-Adresse). Tippe drauf → *Variable festlegen* → Name `Server`.
2. **Text** → `horn-f`. Variable `Instrument`.
   Möglich: `c`, `horn-f`, `trompete-b`, `klarinette-b`, `altsax`, `tenorsax`, `posaune`, `tuba`.
3. **Bild konvertieren** → *Kurzbefehleingabe* in **JPEG** (macht aus HEIC ein JPEG; „Metadaten beibehalten“ an).
4. **Nach Eingabe fragen** → Zahl, Frage „Erster Takt auf dem Foto?“, Standard `1`. Variable `Erster`.
5. **Nach Eingabe fragen** → Text, Frage „Welche Takte? (z. B. 65-72, leer = alle)“. Variable `Takte`.
6. **Nach Eingabe fragen** → Zahl, Frage „Tempo?“, Standard `80`. Variable `Tempo`.
7. **Inhalte von URL abrufen**
   - URL: `Server` + `/api/umwandeln` (die Variable antippen, dann `/api/umwandeln` dahinter tippen)
   - Methode: **POST**, Hauptteil anfordern: **Formular**
   - Felder (Typ Datei bzw. Text):
     | Schlüssel | Typ | Wert |
     |---|---|---|
     | `foto` | Datei | *Konvertiertes Bild* |
     | `instrument` | Text | `Instrument` |
     | `erster` | Text | `Erster` |
     | `takte` | Text | `Takte` |
     | `tempo` | Text | `Tempo` |
     | `notiert` | Text | leer lassen (`1` = notierte statt klingende Tonhöhe) |
     | `einzaehlen` | Text | leer lassen (= ein Takt), `0` = keine Klicks |
8. **Übersicht** (Quick Look) → *Inhalte von URL*. Zeigt den Player, bei Fehlern den Fehlertext.
9. Optional: **Datei sichern** → *Inhalte von URL*, Ordner z. B. `iCloud Drive/Noten`.

Das Hochladen und Erkennen dauert ungefähr 20–60 Sekunden. Gleichzeitige Aufträge stehen am PC in einer Schlange.

## Wenn's hakt

| Meldung | Ursache |
|---|---|
| „Server konnte nicht gefunden werden“ / Zeitüberschreitung | PC aus, anderes WLAN, falsche IP, oder die Windows-Firewall blockt Python (Installer neu starten oder in der Firewall `pythonw.exe` für private Netzwerke erlauben) |
| „Fehler: Takte 65-72 gibt es nicht. Erkannt: Takt 1 bis 12“ | „Erster Takt“ stimmt nicht, oder homr hat Takte zusammengefasst (Mehrtaktpausen) |
| „Fehler: Keine Noten erkannt“ | Foto schief, unscharf, zu dunkel oder mehrere Systeme durcheinander |

Damit die IP nicht wechselt: im Router dem PC eine feste IP geben (FRITZ!Box: *Heimnetz → Netzwerk → Gerät → Immer die gleiche IPv4-Adresse zuweisen*).
Unterwegs ohne Heim-WLAN: [Tailscale](https://tailscale.com) auf PC und iPhone (kostenlos), dann die Tailscale-IP des PCs als `Server` nehmen.

## Ohne Kurzbefehl

Die Webseite `http://<PC-IP>:8000` in Safari → Teilen → **Zum Home-Bildschirm**. Läuft dann wie eine App,
merkt sich Instrument/Tempo und kann nach dem Ergebnis dieselbe Aufnahme mit anderen Takten oder anderem Tempo neu rendern,
ohne das Foto noch mal hochzuladen.
