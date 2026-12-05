#!/usr/bin/env python3
"""noten2audio – Notenfoto -> Hörbeispiel. 100 % lokal & Open Source.

Pipeline:
  Foto --homr (OMR, ONNX, CPU)--> MusicXML --music21--> Auswahl/Transposition
       --> MIDI --FluidSynth + Soundfont--> WAV/MP3   (Fallback: eingebauter Synth)

Beispiele:
  python noten2audio.py foto.jpg --liste                       # erkannte Takte anzeigen
  python noten2audio.py foto.jpg --instrument horn-f --takte 1-8 --tempo 112
  python noten2audio.py foto.musicxml --takte 1-8               # korrigiertes MusicXML (z. B. aus MuseScore)
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from music21 import (articulations, converter, dynamics, instrument, meter, note,
                     spanner, stream, tempo)

INSTRUMENTE = {  # notiert -> klingend (Halbtöne), MIDI-Instrument
    "c": (0, instrument.Flute),
    "horn-f": (-7, instrument.Horn),
    "trompete-b": (-2, instrument.Trumpet),
    "klarinette-b": (-2, instrument.Clarinet),
    "altsax": (-9, instrument.AltoSaxophone),
    "tenorsax": (-14, instrument.TenorSaxophone),
    "posaune": (0, instrument.Trombone),
    "tuba": (0, instrument.Tuba),
}
DYN = {"ppp": .2, "pp": .3, "p": .4, "mp": .5, "mf": .6, "f": .8, "ff": .9, "fff": 1}


# ------------------------------------------------------------------ 1. OMR
def erkenne(foto: Path) -> Path:
    """Startet homr; liefert Pfad zur MusicXML (gecacht: wird nur einmal erkannt)."""
    xml = foto.with_suffix(".musicxml")
    if xml.exists() and xml.stat().st_mtime > foto.stat().st_mtime:
        print(f"Nutze vorhandene Erkennung {xml.name}")
        return xml
    # venv-Python ohne aktiviertes venv: homr liegt dann nicht im PATH, aber neben python.exe
    homr = shutil.which("homr", path=str(Path(sys.executable).parent)) or shutil.which("homr")
    if not homr:
        sys.exit("homr nicht gefunden: pip install 'homr[cpu]'")
    print("Erkenne Noten mit homr (erster Lauf lädt die Modelle, ~1 Min.) …", flush=True)
    r = subprocess.run([homr, str(foto)])
    if r.returncode or not xml.exists():
        sys.exit("Keine Noten erkannt. Foto gerade, scharf und hell aufnehmen, nur eine Stimme im Bild.")
    return xml


# -------------------------------------------------------- 2. Auswahl
def lade(xml: Path, erster: int) -> stream.Part:
    parts = converter.parse(xml).parts
    if not parts or not parts[0].getElementsByClass(stream.Measure):
        sys.exit("In der Erkennung stehen keine Takte.")
    part = parts[0]
    if erster != 1:  # Taktnummern ans Notenblatt anpassen
        for m in part.getElementsByClass(stream.Measure):
            m.number += erster - 1
    return part


def liste(part):
    for m in part.getElementsByClass(stream.Measure):
        txt = " ".join(n.nameWithOctave if n.isNote else "‧" for n in m.notesAndRests)
        print(f"Takt {m.number:>3}: {txt}")


def auswahl(part, takte: str | None):
    if not takte:
        return part
    try:
        von, bis = map(int, takte.split("-")) if "-" in takte else (int(takte),) * 2
    except ValueError:
        sys.exit(f"Takte '{takte}' verstehe ich nicht. Beispiel: 65-72 oder 65")
    nummern = [m.number for m in part.getElementsByClass(stream.Measure)]
    teil = part.measures(von, bis)
    if von > bis or not teil.recurse().notesAndRests:
        sys.exit(f"Takte {takte} gibt es nicht. Erkannt: Takt {min(nummern)} bis {max(nummern)}")
    return teil


# --------------------------------------------------------- 3. Audio
def ereignisse(part):
    """-> [(midi|None, Viertel, Lautstärke, Akzent, gebunden)]"""
    vol, out = .55, []
    noten = [el for el in part.recurse().notes]
    pos = {id(n): i for i, n in enumerate(noten)}
    gebunden_idx = set()  # homr/MusicXML speichert nur Anfang+Ende eines Bogens
    for sl in part.recurse().getElementsByClass(spanner.Slur):
        el = sl.getSpannedElements()
        if len(el) >= 2 and id(el[0]) in pos and id(el[-1]) in pos:
            gebunden_idx.update(range(pos[id(el[0])], pos[id(el[-1])]))
    for el in part.recurse():
        if isinstance(el, dynamics.Dynamic):
            vol = DYN.get(el.value, vol)
        elif isinstance(el, note.Rest):
            out.append((None, el.quarterLength, 0, False, False))
        elif isinstance(el, note.Note):
            akz = any(isinstance(a, (articulations.Accent, articulations.StrongAccent)) for a in el.articulations)
            stac = any(isinstance(a, articulations.Staccato) for a in el.articulations)
            gebunden = pos.get(id(el)) in gebunden_idx and not stac
            out.append((el.pitch.midi, el.quarterLength, vol, akz, gebunden))
    return out


def synth(ev, bpm, klicks, sr=44100):
    spb, teile = 60 / bpm, []
    teile.append(klicks_audio(bpm, klicks, sr))
    for midi, ql, vol, akz, geb in ev:
        n = int(sr * spb * ql); t = np.arange(n) / sr
        if n < 2:  # Vorschlagsnoten haben Länge 0
            continue
        if midi is None:
            teile.append(np.zeros(n)); continue
        f, hell = 440 * 2 ** ((midi - 69) / 12), .5 + .5 * vol
        sig = sum(a * hell ** (k - 1) * np.sin(2 * np.pi * k * f * t)
                  for k, a in [(1, 1), (2, .6), (3, .35), (4, .2), (5, .12), (6, .07)])
        klang = n if geb else int(n * .85)
        env = np.zeros(n); tt = t[:klang]
        env[:klang] = np.minimum(1, tt / .03) * np.clip((tt[-1] - tt) / .03, 0, 1)
        if akz:
            env[:klang] *= 1 + .6 * np.exp(-tt * 15)
        teile.append(sig * env * vol * .25)
    y = np.concatenate(teile + [np.zeros(sr)])
    y = np.convolve(y, np.ones(4) / 4, "same"); hall = np.zeros_like(y)
    for d, g in [(.031, .3), (.047, .25), (.073, .2), (.11, .15)]:
        i = int(d * sr); hall[i:] += y[:-i] * g
    y += hall
    return y / (max(np.abs(y).max(), 1e-9) * 1.1), sr


def klicks_audio(bpm, n, sr=44100):
    spb, teile = 60 / bpm, []
    for i in range(n):
        t = np.arange(int(sr * spb)) / sr
        teile.append(np.sin(2 * np.pi * (1500 if i == 0 else 1000) * t) * np.exp(-t * 60) * .3)
    return np.concatenate(teile) if teile else np.zeros(0)


def lies_wav(pfad):
    with wave.open(str(pfad)) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        y = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32767
    return (y.reshape(-1, ch).mean(axis=1) if ch > 1 else y), sr


def taktlaenge(part):
    ts = part.recurse().getElementsByClass(meter.TimeSignature).first()
    if ts:
        return ts.numerator, ts.barDuration.quarterLength / ts.numerator
    m = part.getElementsByClass(stream.Measure).first()  # keine Taktart erkannt -> schätzen
    ql = m.duration.quarterLength if m else 4
    return int(round(ql)), 1.0


# --------------------------------------------------------------- main
def main():
    for s in (sys.stdout, sys.stderr):  # Windows-Konsole (cp1252) kann "‧" und Umlaute sonst nicht
        if s and hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Notenfoto -> Hörbeispiel (lokal, Open Source)")
    ap.add_argument("eingabe", type=Path, help="Foto/PDF-Seite (jpg/png) oder MusicXML")
    ap.add_argument("--instrument", default="c", choices=INSTRUMENTE)
    ap.add_argument("--notiert", action="store_true", help="notierte statt klingende Tonhöhe")
    ap.add_argument("--takte", help="Bereich, z. B. 65-72 (bezogen auf --erster-takt)")
    ap.add_argument("--erster-takt", type=int, default=1, help="Nummer des ersten Takts auf dem Foto")
    ap.add_argument("--tempo", type=float, default=80, help="Viertel pro Minute")
    ap.add_argument("--einzaehlen", type=int, help="Klicks vorweg (Standard: ein Takt, 0 = aus)")
    ap.add_argument("--soundfont", type=Path, help=".sf2 -> echter Klang über FluidSynth")
    ap.add_argument("--liste", action="store_true", help="erkannte Takte anzeigen und beenden")
    ap.add_argument("-o", "--ausgabe", type=Path, help="Ausgabe-Basisname")
    a = ap.parse_args()
    if not 20 <= a.tempo <= 400:
        sys.exit("Tempo muss zwischen 20 und 400 liegen.")
    if not a.eingabe.exists():
        sys.exit(f"Datei nicht gefunden: {a.eingabe}")

    xml = a.eingabe if a.eingabe.suffix.lower() in (".musicxml", ".xml", ".mxl") else erkenne(a.eingabe)
    part = lade(xml, a.erster_takt)
    if a.liste:
        liste(part); return

    teil = auswahl(part, a.takte)
    halbtoene, instr = INSTRUMENTE[a.instrument]
    if not a.notiert and halbtoene:
        teil = teil.transpose(halbtoene)
    teil.insert(0, instr())
    teil.insert(0, tempo.MetronomeMark(number=a.tempo))

    zaehler, schlag = taktlaenge(teil)
    klicks = zaehler if a.einzaehlen is None else a.einzaehlen
    basis = a.ausgabe or a.eingabe.with_name(a.eingabe.stem + (f"_T{a.takte}" if a.takte else ""))
    wav, mid = Path(f"{basis}.wav"), Path(f"{basis}.mid")

    teil.write("midi", fp=mid)
    sf, y = a.soundfont, None
    if sf and shutil.which("fluidsynth") and sf.exists():
        roh = Path(f"{basis}_roh.wav")
        r = subprocess.run(["fluidsynth", "-ni", "-g", "0.8", "-T", "wav", "-O", "s16", "-r", "44100",
                            "-F", str(roh), str(sf), str(mid)], capture_output=True)
        if r.returncode == 0 and roh.exists():
            y, sr = lies_wav(roh)
            y = np.concatenate([klicks_audio(a.tempo / schlag, klicks, sr), y])
            y /= max(np.abs(y).max(), 1e-9) * 1.1
        roh.unlink(missing_ok=True)
    if y is None:
        if sf:
            print("FluidSynth/Soundfont nicht nutzbar -> eingebauter Synth")
        y, sr = synth(ereignisse(teil), a.tempo / schlag, klicks)
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((y * 32767).astype(np.int16).tobytes())

    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-b:a", "160k", f"{basis}.mp3"], check=True)
        print(f"-> {basis}.mp3")
    print(f"-> {wav}, {mid}   (Noten: {xml})")


if __name__ == "__main__":
    main()
