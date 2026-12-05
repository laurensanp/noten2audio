#!/usr/bin/env python3
"""Mini-Weboberfläche fürs Handy: Foto im selben WLAN hochladen -> MP3 anhören.

Start am PC:   python web.py        dann am Handy  http://<PC-IP>:8000  öffnen
"""
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from noten2audio import INSTRUMENTE

app = FastAPI()
ORDNER = Path(tempfile.gettempdir()) / "noten2audio"
ORDNER.mkdir(exist_ok=True)
SKRIPT = Path(__file__).with_name("noten2audio.py")

SEITE = """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Noten → Audio</title>
<style>body{font-family:system-ui;max-width:28rem;margin:2rem auto;padding:0 1rem}
label{display:block;margin:.8rem 0}input,select,button{font-size:1.1rem;width:100%}</style>
<h1>🎵 Noten → Audio</h1>
<form action=/umwandeln method=post enctype=multipart/form-data>
<label>Foto <input type=file name=foto accept="image/*" capture=environment required></label>
<label>Instrument <select name=instrument>{opts}</select></label>
<label>Erster Takt auf dem Foto <input name=erster type=number value=1></label>
<label>Takte (z. B. 65-72, leer = alle) <input name=takte></label>
<label>Tempo (♩/min) <input name=tempo type=number value=80></label>
<button>Umwandeln</button></form>"""


@app.get("/", response_class=HTMLResponse)
def start():
    return SEITE.replace("{opts}", "".join(f"<option>{i}</option>" for i in INSTRUMENTE))


@app.post("/umwandeln", response_class=HTMLResponse)
async def umwandeln(foto: UploadFile = File(...), instrument: str = Form("c"),
                    erster: int = Form(1), takte: str = Form(""), tempo: float = Form(80)):
    job = ORDNER / uuid.uuid4().hex
    job.mkdir()
    bild = job / ("foto" + Path(foto.filename or "x.jpg").suffix.lower())
    with bild.open("wb") as f:
        shutil.copyfileobj(foto.file, f)
    cmd = [sys.executable, str(SKRIPT), str(bild), "--instrument", instrument,
           "--erster-takt", str(erster), "--tempo", str(tempo), "-o", str(job / "audio")]
    if takte.strip():
        cmd += ["--takte", takte.strip()]
    sf = Path(__file__).with_name("soundfont.sf2")
    if sf.exists():
        cmd += ["--soundfont", str(sf)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    liste = subprocess.run([sys.executable, str(SKRIPT), str(bild), "--liste", "--erster-takt", str(erster)],
                           capture_output=True, text=True).stdout
    if r.returncode:
        return f"<pre>Fehler:\n{r.stderr[-2000:]}</pre><a href=/>zurück</a>"
    datei = "audio.mp3" if (job / "audio.mp3").exists() else "audio.wav"
    return (f"<meta name=viewport content='width=device-width'><h2>Fertig</h2>"
            f"<audio controls autoplay src='/datei/{job.name}/{datei}' style='width:100%'></audio>"
            f"<p><a href='/datei/{job.name}/{datei}' download>Herunterladen</a> · <a href=/>Neues Foto</a></p>"
            f"<h3>Erkannte Takte</h3><pre>{liste}</pre>")


@app.get("/datei/{job}/{name}")
def datei(job: str, name: str):
    pfad = (ORDNER / job / name).resolve()
    if ORDNER.resolve() not in pfad.parents:
        return HTMLResponse("nein", 404)
    return FileResponse(pfad)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
