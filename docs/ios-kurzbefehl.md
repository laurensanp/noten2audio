# iPhone: Kurzbefehl „Noten → Audio“

Notenfoto in der Fotos-App teilen → „Noten → Audio“ → Safari öffnet die Seite mit den erkannten Takten →
Takte, Tempo, Instrument wählen → anhören. Klappt im WLAN und unterwegs.

## Installieren

1. Am PC den Installer laufen lassen. Am Ende zeigt er den **Zugangscode** (`n2a-…`).
   Steht auch in `%LOCALAPPDATA%\noten2audio\einstellungen.json`.
2. Am iPhone in Safari öffnen:
   **https://github.com/laurensanp/noten2audio/raw/main/Noten2Audio.shortcut**
3. „Kurzbefehl hinzufügen“, dabei den Zugangscode einfügen.

## So funktioniert es

Der PC öffnet beim Start einen kostenlosen Cloudflare-Quick-Tunnel (ohne Account). Dessen Adresse ist zufällig
und ändert sich bei jedem Neustart. Deshalb meldet der Server die aktuelle Adresse an
`https://ntfy.sh/<zugangscode>` (stündlich neu, ntfy behält sie 12 Stunden).

Der Kurzbefehl kennt keine Adresse. Er macht nur:

1. Adresse bei `ntfy.sh/<zugangscode>` abholen
2. Foto als JPEG an `<adresse>/api/hochladen?k=<zugangscode>` schicken
3. die Seite öffnen, die der Server zurückgibt

Alles andere (Erkennung, Einstellungen, Audio) passiert auf dem Server und der Seite. Neue Funktionen brauchen
also keinen neuen Kurzbefehl.

Über den Tunnel lässt der Server nur Anfragen mit Zugangscode durch (beim ersten Aufruf per `?k=`, danach Cookie).
Im WLAN unter `http://<PC-IP>:8000` geht es ohne Code.

**Wer den Zugangscode kennt, kann deinen Server benutzen.** Nicht weitergeben. Neuer Code: in
`einstellungen.json` die Zeile `zugangscode` löschen, Server neu starten (Installer → Settings), Kurzbefehl neu
hinzufügen.

## Wenn's hakt

| Problem | Ursache |
|---|---|
| Fehler bei „Inhalte von URL abrufen“ / keine Verbindung | PC aus oder schläft, oder der Tunnel startet gerade neu (1–2 Min. warten) |
| „Zugangscode fehlt oder ist falsch“ | Code im Kurzbefehl stimmt nicht mit `einstellungen.json` überein (erste Aktion im Kurzbefehl) |
| Seite „Fehler: Keine Noten erkannt“ | Foto schief, unscharf, zu dunkel oder mehrere Systeme durcheinander |
| „Takte 65-72 gibt es nicht“ | „Erster Takt“ stimmt nicht, oder homr hat Takte zusammengefasst (Mehrtaktpausen) |

## Kurzbefehl neu bauen

`python kurzbefehl.py` erzeugt `Noten2Audio-unsigniert.shortcut`. iOS importiert nur signierte Kurzbefehle.
Signieren ohne Mac: die Datei bei [sign.shortcuty.app](https://sign.shortcuty.app/) hochladen und das Ergebnis
als `Noten2Audio.shortcut` ins Repo legen. Die Datei enthält keine Adresse und keinen Code, deshalb ist das
Hochladen dort unbedenklich.
