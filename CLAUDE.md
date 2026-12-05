# CLAUDE.md – noten2audio

## Worum es geht
Notenfoto (Handy) → Hörbeispiel zum Üben. Zielnutzer: Bläser, der Einzelstimmen übt (aktuell Horn in F).
Alles muss **lokal, kostenlos und Open Source** bleiben: keine Cloud-APIs und keine kostenpflichtigen Dienste.

## Architektur
```
Foto ─homr─▶ <foto>.musicxml (Cache) ─music21─▶ Takte wählen, transponieren ─▶ .mid
     ─▶ FluidSynth + .sf2  (wenn --soundfont und fluidsynth im PATH)
     └▶ sonst eigener additiver Synth (numpy)  ─▶ .wav ─ffmpeg─▶ .mp3
```
- `noten2audio.py`: CLI und die gesamte Pipeline. Funktionen: `erkenne` (homr-Aufruf, Cache über mtime),
  `lade` (Taktnummern über `--erster-takt` verschieben), `liste`, `auswahl`, `ereignisse`
  (Noten → (midi, Viertel, Lautstärke, Akzent, gebunden)), `synth`, `klicks_audio`, `taktlaenge`.
- `web.py`: FastAPI-Oberfläche fürs Handy im WLAN. Ruft `noten2audio.py` als Subprozess auf,
  Jobs liegen in `%TEMP%/noten2audio/<uuid>/`. Wenn ein `soundfont.sf2` neben dem Skript liegt, wird er genutzt.
- `beispiele/`: Testfoto (Hornstimme, Takt 65–72 + Anfang „Harry in Winter“), homr-Ergebnis, MP3s.

## Wichtige Details / Stolperfallen
- **Transposition**: `INSTRUMENTE` speichert Halbtöne von notiert → klingend (Horn in F = −7).
  Standard ist klingend, `--notiert` schaltet das ab.
- **Bögen**: homr/MusicXML liefert Slurs nur mit erstem und letztem Element. `ereignisse()` füllt deshalb
  den Bereich über Indizes in `part.recurse().notes` auf. Nicht auf `getSpannerSites()` umstellen.
- **Taktart fehlt oft** (homr hat beim 3/4-Satz keine erkannt) → `taktlaenge()` schätzt sie aus der Dauer des ersten Takts.
  Das bestimmt die Zahl der Einzähl-Klicks.
- **Mehrtaktpausen**: homr liest „8“ als einen Ganztakt-Pausentakt → Taktnummern danach stimmen nicht. Offenes Problem.
- Mehrere Stücke auf einem Foto landen in einer Stimme. Bei Satzwechseln ändern sich Tonart/Taktart mitten in der Stimme.
- music21 schreibt Bes als `B-3`, nicht als `Bb3`.
- homr braucht Python ≥ 3.11 (getestet mit 3.12). oemer wurde verworfen, weil es mit aktuellem numpy und onnxruntime abstürzt.

## Befehle
```bash
pip install -r requirements.txt && homr --init
python noten2audio.py beispiele/foto.jpg --liste --erster-takt 65
python noten2audio.py beispiele/foto.jpg --erster-takt 65 --takte 65-72 --instrument horn-f --tempo 112 -o test
python web.py   # http://localhost:8000
```
Erwartete Erkennung Takt 65–72 (notiert):
`C4 B3 A3 B3 C4 | D4 C4 B3 C4 D4 | E4 D4 C4 D4 E4 | F#4 E4 D4 E4 F#4 | G4 ‧ A-3 B-3 C4 D4 | E-4 D4 C4 B-3 C4 D4 | G4×5 | G4 ‧ ‧`
Nach Änderungen an Erkennung oder Auswahl mit `--liste` dagegen prüfen.

## Stil
- Code und Ausgaben auf Deutsch (Funktions- und Variablennamen deutsch, CLI-Optionen deutsch).
- Möglichst wenige Abhängigkeiten, alles in wenigen Dateien. Kein Framework-Overhead.
- Windows ist das Hauptsystem des Nutzers: Pfade über `pathlib`, keine Shell-Spezialitäten.

## Roadmap
1. Übe-Modus: Tempo-Rampe (60 % → 100 %), Takt-Schleife
2. Mehrtaktpausen erkennen und richtig zählen bzw. überspringen
3. Stücke an Doppelstrich / Tonart- und Taktartwechsel trennen
4. Taktnummern per OCR (rapidocr ist über homr schon installiert) statt `--erster-takt`
5. Mehrseitige PDFs (pypdfium2 ist schon da)
6. Audiveris als zweites Backend für saubere Scans
