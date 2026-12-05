"""Schneller Selbsttest ohne homr: python selbsttest.py"""
import subprocess
import sys
import tempfile
from pathlib import Path

HIER = Path(__file__).parent
XML = HIER / "beispiele" / "foto.musicxml"


def lauf(*args):
    return subprocess.run([sys.executable, str(HIER / "noten2audio.py"), str(XML), *args],
                          capture_output=True, text=True, encoding="utf-8")


r = lauf("--liste", "--erster-takt", "65")
assert "Takt  65: C4 B3 A3 B3 C4" in r.stdout, r.stdout
assert "Takt  69: G4 ‧ A-3 B-3 C4 D4" in r.stdout, r.stdout

with tempfile.TemporaryDirectory() as d:
    r = lauf("--erster-takt", "65", "--takte", "65-72", "--instrument", "horn-f", "--tempo", "112", "-o", f"{d}/t")
    assert r.returncode == 0, r.stderr
    assert Path(f"{d}/t.wav").stat().st_size > 100_000

assert "gibt es nicht" in lauf("--takte", "500-510").stderr
assert "verstehe ich nicht" in lauf("--takte", "abc").stderr
assert "Tempo" in lauf("--tempo", "0").stderr
with tempfile.TemporaryDirectory() as d:  # Kurzbefehl baut und enthält keinen Zugangscode
    r = subprocess.run([sys.executable, str(HIER / "kurzbefehl.py"), f"{d}/k.shortcut"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
sys.path.insert(0, str(HIER))
from noten2audio import synth  # noqa: E402
assert synth([(60, 0, .7, False, False), (60, 1, .7, False, False)], 120, 0)[0].size  # Vorschlagsnote (Länge 0)
print("Selbsttest ok")
