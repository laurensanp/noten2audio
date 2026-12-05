# noten2audio

Notenfoto rein, Hörbeispiel raus. **Komplett lokal, kostenlos, nur Open Source.**

```
Foto ─homr─▶ MusicXML ─music21─▶ Takte wählen + transponieren ─▶ MIDI ─FluidSynth/eigener Synth─▶ MP3
```

| Baustein | Aufgabe | Lizenz |
|---|---|---|
| [homr](https://github.com/liebharc/homr) | Notenerkennung (OMR) aus Kamerafotos, läuft auf der CPU | AGPL-3.0 |
| [music21](https://github.com/cuthbertLab/music21) | MusicXML lesen, Takte, Transposition, MIDI | BSD |
| [FluidSynth](https://www.fluidsynth.org/) + Soundfont (optional) | echter Instrumentenklang | LGPL |
| FastAPI (optional) | Handy-Oberfläche | MIT |

Getestet mit deinem Foto: homr hat Takt 65–72 und den Anfang von „Harry in Winter“ fehlerfrei erkannt,
inklusive Vorzeichen, Bögen, Akzenten und Dynamik (ca. 20 s auf der CPU).

## Installieren (Windows)

```powershell
irm https://raw.githubusercontent.com/laurensanp/noten2audio/main/install.ps1 | iex
```

Installiert alles nach `%LOCALAPPDATA%
oten2audio` (Python, Pakete, Erkennungsmodelle, ffmpeg), ohne Adminrechte,
und startet den Server mit Windows. Nochmal ausführen: Update, Einstellungen (`einstellungen.json`: Port,
Soundfont, wie lange Aufträge aufgehoben werden) oder Deinstallieren.

Echter Hornklang statt eingebautem Synth: [FluidSynth](https://www.fluidsynth.org/) installieren und einen freien
GM-Soundfont (z. B. *FluidR3_GM.sf2*, MIT) als `soundfont.sf2` in den Installordner legen.

## Benutzung

```bash
# 1. Was wurde erkannt?  (die Erkennung wird als foto.musicxml gecacht)
python noten2audio.py foto.jpg --liste --erster-takt 65

# 2. Hörbeispiel: Horn in F klingend, Takt 65–72, Tempo 112
python noten2audio.py foto.jpg --erster-takt 65 --takte 65-72 --instrument horn-f --tempo 112

# mit echtem Klang
python noten2audio.py foto.jpg --takte 65-72 --erster-takt 65 --instrument horn-f --soundfont soundfont.sf2

# Fehler in der Erkennung? foto.musicxml in MuseScore öffnen, korrigieren, speichern, dann:
python noten2audio.py foto.musicxml --erster-takt 65 --takte 65-72 --instrument horn-f
```

`--notiert` spielt die notierte statt der klingenden Tonhöhe. `--einzaehlen 0` schaltet die Klicks ab.

## Handy

Am Handy im selben WLAN `http://<IP-deines-PCs>:8000` öffnen (der Installer zeigt die Adresse an).
Instrument, erster Takt, Takte, Tempo, Einzählen und notiert/klingend lassen sich einstellen und werden auf dem
Handy gemerkt. Nach dem Ergebnis kann dieselbe Aufnahme mit anderen Takten oder anderem Tempo neu gerendert werden,
ohne neuen Upload. iPhone-Fotos (HEIC, gedreht) werden automatisch umgewandelt.

**iPhone-Kurzbefehl** (Foto teilen → Takte/Tempo eingeben → MP3): am iPhone in Safari
[Noten2Audio.shortcut](https://github.com/laurensanp/noten2audio/releases/download/kurzbefehl/Noten2Audio.shortcut) öffnen. Details in [docs/ios-kurzbefehl.md](docs/ios-kurzbefehl.md).
Er nutzt `POST /api/umwandeln` (Formularfelder `foto`, `instrument`, `erster`, `takte`, `tempo`, `notiert`,
`einzaehlen`, oder `job` statt `foto` zum Neu-Rendern). Antwort ist direkt die Audiodatei, bei Fehlern Text mit Status 400.

## Ideen zum Ausbauen

- [ ] Übe-Modus: Tempo-Rampe (z. B. 60 % → 100 %), Takte in Schleife
- [ ] Mehrtaktpausen erkennen und überspringen (homr liest „8 Takte Pause“ als einen Takt)
- [ ] Stücke an Doppelstrichen automatisch trennen (z. B. Satz I / Satz II)
- [ ] Taktnummern auf dem Foto per OCR lesen (homr bringt rapidocr schon mit), statt `--erster-takt`
- [ ] Mehrere Seiten / PDF in einem Rutsch
- [ ] Audiveris als zweite Erkennung für saubere Scans/PDFs
