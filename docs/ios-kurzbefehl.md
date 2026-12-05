# iPhone: Kurzbefehl „Noten → Audio“

Notenfoto in der Fotos-App teilen → „Noten → Audio“ → Safari öffnet die Seite mit den erkannten Takten →
Takte, Tempo, Instrument wählen → anhören. Klappt im WLAN und unterwegs.

## Installieren

1. Am PC den Installer laufen lassen. Am Ende zeigt er die **Kurzbefehl-Adresse**
   (`https://ntfy.sh/n2a-…/raw?poll=1&since=latest`). Steht auch auf der Startseite im WLAN unter
   „iPhone-Kurzbefehl einrichten“, dort am iPhone kopieren.
2. Am iPhone in Safari öffnen:
   **https://github.com/laurensanp/noten2audio/raw/main/Noten2Audio.shortcut**
3. „Kurzbefehl hinzufügen“, dabei die Adresse einfügen.

## So funktioniert es

Der PC öffnet beim Start einen kostenlosen Cloudflare-Quick-Tunnel (ohne Account). Dessen Adresse ist zufällig
und ändert sich bei jedem Neustart. Deshalb meldet der Server die aktuelle Adresse an
`https://ntfy.sh/<zugangscode>`, und zwar gleich als fertige Upload-Adresse
`<tunnel>/api/hochladen?k=<zugangscode>` (stündlich neu, ntfy behält sie 12 Stunden).

Der Kurzbefehl kennt keine Server-Adresse. Er macht nur:

1. die Upload-Adresse bei ntfy abholen
2. das Foto als JPEG dorthin schicken
3. die Seite öffnen, die der Server zurückgibt

Er setzt keine Adressen aus Text zusammen: Das scheitert auf neuem iOS mit
„keine Konvertierung von formatierter Text in URL“.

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
| „Zugangscode fehlt oder ist falsch“ | Adresse in der ersten Aktion des Kurzbefehls passt nicht zu `einstellungen.json` |
| Seite „Fehler: Keine Noten erkannt“ | Foto schief, unscharf, zu dunkel oder mehrere Systeme durcheinander |
| „Takte 65-72 gibt es nicht“ | „Erster Takt“ stimmt nicht, oder homr hat Takte zusammengefasst (Mehrtaktpausen) |

## Kurzbefehl neu bauen

`python kurzbefehl.py` erzeugt `Noten2Audio-unsigniert.shortcut`. iOS importiert nur signierte Kurzbefehle.
Signieren ohne Mac: die Datei bei [sign.shortcuty.app](https://sign.shortcuty.app/) hochladen und das Ergebnis
als `Noten2Audio.shortcut` ins Repo legen. Die Datei enthält keine Adresse und keinen Code, deshalb ist das
Hochladen dort unbedenklich.

## Ohne PC: Hugging Face Space

Läuft kostenlos auf Hugging Face (CPU basic), der PC kann dann aus sein.

1. Auf huggingface.co anmelden, **New Space**: SDK **Docker**, Vorlage **Blank**, Hardware **CPU basic (free)**,
   Sichtbarkeit **Public** (der Kurzbefehl kann sich nicht anmelden; geschützt ist der Space über den Zugangscode).
2. Im Space unter **Settings → Variables and secrets → New secret**: Name `N2A_CODE`, Wert ein neuer langer Code,
   z. B. `n2a-` plus 24 zufällige Zeichen. Ohne dieses Secret lässt der Space niemanden rein.
3. Unter **Files → Add file → Upload files** die Datei [`huggingface/Dockerfile`](../huggingface/Dockerfile) hochladen.
   Der Bau dauert ein paar Minuten.
4. Im Kurzbefehl die Adresse in der ersten Aktion auf `https://ntfy.sh/<N2A_CODE>/raw?poll=1&since=latest` ändern.

Der Space meldet seine feste Adresse genauso an ntfy wie der PC. Neuer Stand von GitHub: im Space
**Settings → Factory rebuild**. Läuft der PC mit demselben Code weiter, melden sich beide auf denselben Kanal:
deshalb für den Space einen eigenen Code nehmen. Die ersten Erkennungen sind langsamer als am PC
(homr lädt die Modelle, die CPU ist kleiner).
