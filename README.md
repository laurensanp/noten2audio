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

## Setup (Windows)

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
homr --init                       :: lädt die Modelle einmalig herunter
```
Optional:
- **ffmpeg** für MP3: `winget install ffmpeg`
- **FluidSynth** für echten Hornklang: `winget install FluidSynth.FluidSynth`, dazu ein freier
  GM-Soundfont, z. B. *FluidR3_GM.sf2* (MIT-Lizenz) oder *GeneralUser GS*. Als `soundfont.sf2`
  neben das Skript legen, dann nimmt die Weboberfläche ihn automatisch.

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

```bash
python web.py
```
Dann am Handy im selben WLAN `http://<IP-deines-PCs>:8000` öffnen, Foto machen, Takte und Tempo eingeben
und anhören. Die IP findest du mit `ipconfig`.

## Ideen zum Ausbauen

- [ ] Übe-Modus: Tempo-Rampe (z. B. 60 % → 100 %), Takte in Schleife
- [ ] Mehrtaktpausen erkennen und überspringen (homr liest „8 Takte Pause“ als einen Takt)
- [ ] Stücke an Doppelstrichen automatisch trennen (z. B. Satz I / Satz II)
- [ ] Taktnummern auf dem Foto per OCR lesen (homr bringt rapidocr schon mit), statt `--erster-takt`
- [ ] Mehrere Seiten / PDF in einem Rutsch
- [ ] Audiveris als zweite Erkennung für saubere Scans/PDFs
