#!/usr/bin/env python3
"""Handy-Oberfläche und API: Foto im WLAN hochladen -> MP3 anhören.

Start am PC:   python web.py        dann am Handy  http://<PC-IP>:8000  öffnen
Von unterwegs: cloudflared-Quick-Tunnel; die wechselnde Adresse steht immer unter ntfy.sh/<zugangscode>.
Ohne PC: als Hugging Face Space (huggingface/Dockerfile), Zugangscode als Secret N2A_CODE.
API: POST /api/umwandeln  -> liefert direkt die Audiodatei (Fehler als Text, Status 400)
     POST /api/hochladen  -> erkennt das Foto, liefert die Adresse der Job-Seite (für den iOS-Kurzbefehl)
"""
__version__ = "1.0.0"
import html
import io
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from fastapi.concurrency import run_in_threadpool
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse

from noten2audio import INSTRUMENTE

HIER = Path(__file__).parent
SKRIPT = HIER / "noten2audio.py"
ORDNER = Path(tempfile.gettempdir()) / "noten2audio"
ORDNER.mkdir(exist_ok=True)
EINSTELLUNGEN = HIER / "einstellungen.json"
STANDARD = {"port": 8000, "soundfont": "soundfont.sf2", "jobs_behalten_tage": 7, "tunnel": True}
TUNNEL = {"adresse": None, "prozess": None}
SPACE = os.environ.get("SPACE_HOST")  # gesetzt auf Hugging Face Spaces: feste Adresse, kein Tunnel, kein WLAN
SPERRE = threading.Lock()  # homr braucht viel CPU/RAM: immer nur ein Auftrag gleichzeitig
JOB_RE = re.compile(r"^[0-9a-f]{32}$")


def einstellungen() -> dict:
    if SPACE:  # Dateisystem dort ist flüchtig: Code kommt als Secret, ohne ihn ist alles gesperrt
        return {**STANDARD, "tunnel": False, "zugangscode": os.environ.get("N2A_CODE", "")}
    try:
        cfg = json.loads(EINSTELLUNGEN.read_text(encoding="utf-8")) if EINSTELLUNGEN.exists() else {}
    except (ValueError, OSError):
        print(f"{EINSTELLUNGEN.name} ist kaputt, nutze Standardwerte (Tunnel gesperrt)")
        return {**STANDARD, "zugangscode": ""}  # kaputte Datei nicht überschreiben
    if not cfg.get("zugangscode"):  # zugleich ntfy-Kanal: wer ihn kennt, findet und benutzt den Server
        cfg = {**STANDARD, **cfg, "zugangscode": "n2a-" + secrets.token_hex(12)}
        EINSTELLUNGEN.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return {**STANDARD, **cfg}


def ueber_tunnel(request: Request) -> bool:
    return bool(SPACE) or "cf-connecting-ip" in request.headers or "cf-ray" in request.headers


# ------------------------------------------------------------ Tunnel
def tunnel(port: int):
    """Hält einen cloudflared-Quick-Tunnel am Leben und merkt sich seine (zufällige) Adresse."""
    exe = shutil.which("cloudflared", path=str(HIER)) or shutil.which("cloudflared")
    if not exe:
        print("cloudflared nicht gefunden -> nur im WLAN erreichbar")
        return
    threading.Thread(target=melden, daemon=True).start()
    while True:
        p = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                             errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        TUNNEL["prozess"] = p
        for zeile in p.stderr:
            m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", zeile)
            if m and m.group(0) != TUNNEL["adresse"]:
                TUNNEL["adresse"] = m.group(0)
                print(f"Tunnel: {m.group(0)}", flush=True)
        p.wait()
        TUNNEL["adresse"] = None
        print("Tunnel beendet, starte neu …", flush=True)
        time.sleep(10)


def melden():
    """Veröffentlicht die Adresse auf ntfy (stündlich, ntfy hält sie 12 h) und startet tote Tunnel neu."""
    gemeldet, zuletzt, fehler, geprueft = None, 0.0, 0, time.time()
    while True:
        time.sleep(30)
        code, adresse = einstellungen()["zugangscode"], TUNNEL["adresse"]
        if not adresse or not code:
            continue
        if adresse != gemeldet or time.time() - zuletzt > 3600:
            try:
                # fertige Upload-Adresse: der Kurzbefehl setzt selbst nichts zusammen (iOS mag Text in URLs nicht)
                ziel = f"{adresse}/api/hochladen?k={urllib.parse.quote(code)}"
                urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{code}", data=ziel.encode()),
                                       timeout=20).close()
                gemeldet, zuletzt = adresse, time.time()
            except OSError as e:
                print(f"ntfy nicht erreichbar: {e}", flush=True)
        if time.time() - geprueft > 600:  # Quick Tunnel sterben manchmal still: alle 10 Min. von außen prüfen
            geprueft = time.time()
            try:
                urllib.request.urlopen(f"{adresse}/api/status?k={code}", timeout=20).close()
                fehler = 0
            except OSError:
                fehler += 1
                if fehler >= 3 and TUNNEL["prozess"]:
                    print("Tunnel antwortet nicht, starte neu", flush=True)
                    TUNNEL["prozess"].kill()
                    fehler = 0


def aufraeumen(tage: float):
    grenze = time.time() - tage * 86400
    for d in ORDNER.iterdir():
        if d.is_dir() and d.stat().st_mtime < grenze:
            shutil.rmtree(d, ignore_errors=True)


def foto_speichern(upload: UploadFile, job: Path) -> Path:
    """Speichert das Foto als JPEG, richtig gedreht (EXIF) und HEIC-tauglich."""
    roh = job / "upload"
    with roh.open("wb") as f:
        shutil.copyfileobj(upload.file, f)
    if roh.stat().st_size == 0:
        raise HTTPException(400, "Das Foto ist leer.")
    from PIL import Image, ImageOps
    try:
        from pillow_heif import register_heif_opener
        register_heif_opener()
    except ImportError:
        pass
    try:
        with Image.open(roh) as bild:
            bild = ImageOps.exif_transpose(bild).convert("RGB")
            if max(bild.size) > 4000:  # riesige Fotos bremsen homr nur
                bild.thumbnail((4000, 4000))
            ziel = job / "foto.jpg"
            bild.save(ziel, quality=92)
    except Exception:
        raise HTTPException(400, "Das Bild kann ich nicht lesen (JPEG, PNG oder HEIC schicken).")
    roh.unlink()
    return ziel


def zahl(wert: str, name: str, typ=int) -> str:
    try:
        return str(typ(str(wert).strip().replace(",", ".")))
    except ValueError:
        raise HTTPException(400, f"{name} muss eine Zahl sein, nicht '{wert}'.")


def job_holen(foto: UploadFile | None, job_id: str) -> Path:
    if foto is not None and foto.filename:
        job = ORDNER / uuid.uuid4().hex
        job.mkdir()
        try:
            foto_speichern(foto, job)
        except BaseException:
            shutil.rmtree(job, ignore_errors=True)  # kaputte Uploads nicht liegen lassen
            raise
        return job
    if JOB_RE.match(job_id or "") and (ORDNER / job_id / "foto.jpg").exists():
        return ORDNER / job_id  # gleiches Foto, neue Einstellungen: Erkennung kommt aus dem Cache
    raise HTTPException(400, "Kein Foto dabei (oder das alte ist schon gelöscht).")


def takte_liste(job: Path, erster: str = "1") -> str:
    """Erkennt das Foto (falls noch nicht geschehen) und listet die Takte."""
    with SPERRE:
        try:
            r = subprocess.run([sys.executable, str(SKRIPT), str(job / "foto.jpg"), "--liste", "--erster-takt", erster],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        except subprocess.TimeoutExpired:
            raise HTTPException(500, "Erkennung hat zu lange gedauert. Kleineres Foto versuchen.")
    if r.returncode:
        letzte = [z for z in r.stderr.strip().splitlines() if z.strip()]
        raise HTTPException(400, letzte[-1] if letzte else "Unbekannter Fehler")
    return r.stdout


def umwandeln(foto: UploadFile | None, job_id: str, instrument: str, erster: str, takte: str,
              tempo: str, notiert: str, einzaehlen: str) -> tuple[Path, str]:
    """Gemeinsamer Kern für Webseite und API. Liefert (Audiodatei, erkannte Takte)."""
    cfg = einstellungen()
    aufraeumen(cfg["jobs_behalten_tage"])
    if instrument not in INSTRUMENTE:
        raise HTTPException(400, f"Instrument '{instrument}' gibt es nicht. Möglich: {', '.join(INSTRUMENTE)}")
    takte = takte.strip().replace(" ", "").replace("–", "-")
    if takte and not re.fullmatch(r"\d+(-\d+)?", takte):
        raise HTTPException(400, f"Takte '{takte}' verstehe ich nicht. Beispiel: 65-72")

    job = job_holen(foto, job_id)
    bild = job / "foto.jpg"

    erster = zahl(erster or "1", "Erster Takt")
    tempo = zahl(tempo or "80", "Tempo", float)
    name = f"{instrument}_T{takte or 'alle'}_tempo{float(tempo):g}"
    cmd = [sys.executable, str(SKRIPT), str(bild), "--instrument", instrument, "--erster-takt", erster,
           "--tempo", tempo, "-o", str(job / name)]
    if takte:
        cmd += ["--takte", takte]
    if str(notiert).lower() in ("1", "true", "on", "ja"):
        cmd.append("--notiert")
    if str(einzaehlen).strip():
        cmd += ["--einzaehlen", zahl(einzaehlen, "Einzählen")]
    sf = HIER / cfg["soundfont"] if cfg["soundfont"] else None
    if sf and sf.exists():
        cmd += ["--soundfont", str(sf)]

    with SPERRE:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=900)
            liste = subprocess.run([sys.executable, str(SKRIPT), str(bild), "--liste", "--erster-takt", erster],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   timeout=300).stdout
        except subprocess.TimeoutExpired:
            raise HTTPException(500, "Hat zu lange gedauert (über 15 Minuten). Kleineres Foto versuchen.")
    if r.returncode:
        letzte = [z for z in r.stderr.strip().splitlines() if z.strip()]
        raise HTTPException(400, letzte[-1] if letzte else "Unbekannter Fehler")
    for endung in (".mp3", ".wav"):
        if (job / (name + endung)).exists():
            return job / (name + endung), liste
    raise HTTPException(500, "Es wurde keine Audiodatei erzeugt.")


app = FastAPI(title="noten2audio")


@app.middleware("http")
async def zugang(request: Request, call_next):
    """Über den Tunnel nur mit Zugangscode (?k=… einmal, danach Cookie). Im WLAN ohne."""
    if not ueber_tunnel(request):
        return await call_next(request)
    code = einstellungen()["zugangscode"]
    k = request.query_params.get("k") or request.cookies.get("k") or ""
    if not code or not secrets.compare_digest(k.encode(), code.encode()):
        return PlainTextResponse("Zugangscode fehlt oder ist falsch.", 403)
    antwort = await call_next(request)
    if request.query_params.get("k"):
        antwort.set_cookie("k", code, max_age=365 * 86400, httponly=True, secure=True, samesite="lax")
    return antwort


@app.exception_handler(HTTPException)
def fehler(request, exc: HTTPException):
    if request.url.path.startswith("/api/"):
        return PlainTextResponse("Fehler: " + exc.detail, exc.status_code)
    return HTMLResponse(KOPF + f"<h2>Fehler</h2><p>{html.escape(exc.detail)}</p><a href=/>Zurück</a>",
                        exc.status_code)


# --------------------------------------------------------------- API
@app.get("/api/status")
def status():
    return {"ok": True, "instrumente": list(INSTRUMENTE), "beschaeftigt": SPERRE.locked()}


@app.post("/api/umwandeln")
def api_umwandeln(foto: UploadFile | None = File(None), job: str = Form(""), instrument: str = Form("horn-f"),
                  erster: str = Form("1"), takte: str = Form(""), tempo: str = Form("80"),
                  notiert: str = Form(""), einzaehlen: str = Form("")):
    audio, liste = umwandeln(foto, job, instrument, erster, takte, tempo, notiert, einzaehlen)
    return FileResponse(audio, filename=audio.name,
                        headers={"X-Job": audio.parent.name, "X-Takte": str(len(liste.splitlines()))})


@app.post("/api/hochladen", response_class=PlainTextResponse)
async def api_hochladen(request: Request):
    """Für den iOS-Kurzbefehl: Foto rein, Adresse der Job-Seite raus (auch bei Fehlern eine Seite).
    Nimmt das Foto als Formularfeld `foto` oder als ganzen Request-Body (Kurzbefehl: Body-Typ „Datei“)."""
    basis = TUNNEL["adresse"] if ueber_tunnel(request) and TUNNEL["adresse"] else str(request.base_url).rstrip("/")
    k = urllib.parse.quote(einstellungen()["zugangscode"])
    if request.headers.get("content-type", "").startswith("multipart/form-data"):
        foto = (await request.form()).get("foto")
    else:
        roh = await request.body()
        foto = UploadFile(io.BytesIO(roh), filename="roh") if roh else None

    def verarbeiten():
        job = job_holen(foto if isinstance(foto, UploadFile) else None, "")
        takte_liste(job)
        return job

    try:
        job = await run_in_threadpool(verarbeiten)
        return f"{basis}/job/{job.name}?k={k}"
    except HTTPException as e:
        return f"{basis}/fehler?k={k}&t={urllib.parse.quote(e.detail)}"


# ----------------------------------------------------------- Webseite
KOPF = """<!doctype html><html lang=de><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<meta name=apple-mobile-web-app-capable content=yes><meta name=mobile-web-app-capable content=yes>
<meta name=apple-mobile-web-app-title content="Noten→Audio"><title>Noten → Audio</title>
<style>body{font-family:system-ui;max-width:30rem;margin:1rem auto;padding:0 1rem;line-height:1.4}
label{display:block;margin:.7rem 0}input,select,button{font-size:1.1rem;width:100%;box-sizing:border-box;padding:.45rem}
.zeile{display:flex;gap:.6rem}.zeile label{flex:1}.haken{display:flex;gap:.5rem;align-items:center}
.haken input{width:auto}button{margin-top:.8rem;padding:.7rem}pre{overflow-x:auto;font-size:.8rem}
@media(prefers-color-scheme:dark){body{background:#111;color:#eee}a{color:#8af}}</style>"""

FELDER = """<label>Instrument <select name=instrument>{opts}</select></label>
<div class=zeile><label>Erster Takt auf dem Foto <input name=erster type=number inputmode=numeric value=1></label>
<label>Tempo ♩/min <input name=tempo type=number inputmode=decimal value=80></label></div>
<div class=zeile><label>Takte (z. B. 65-72, leer = alle) <input name=takte inputmode=numeric></label>
<label>Einzählen (leer = 1 Takt) <input name=einzaehlen type=number inputmode=numeric></label></div>
<label class=haken><input type=checkbox name=notiert value=1> notierte statt klingende Tonhöhe</label>
<button>Umwandeln</button>"""

MERKEN = """<script>/* Einstellungen auf dem Handy merken */
const f=document.querySelector('form'),k='noten2audio';const s=JSON.parse(localStorage[k]||'{}');
for(const e of f.elements){if(!e.name||e.type=='file'||e.type=='hidden')continue;
 if(s[e.name]!==undefined){e.type=='checkbox'?e.checked=s[e.name]:e.value=s[e.name]}}
f.addEventListener('submit',()=>{const o={};for(const e of f.elements)if(e.name&&e.type!='file'&&e.type!='hidden')
 o[e.name]=e.type=='checkbox'?e.checked:e.value;localStorage[k]=JSON.stringify(o);
 f.querySelector('button').disabled=true;f.querySelector('button').textContent='Läuft … (bis ~1 Min.)'});</script>"""


def optionen():
    return "".join(f"<option{' selected' * (i == 'horn-f')}>{i}</option>" for i in INSTRUMENTE)


@app.get("/", response_class=HTMLResponse)
def start(request: Request):
    kanal = ""
    if not ueber_tunnel(request):  # nur im WLAN: Adresse für den iPhone-Kurzbefehl zum Kopieren
        url = f"https://ntfy.sh/{einstellungen()['zugangscode']}/raw?poll=1&since=latest"
        kanal = (f"<details><summary>iPhone-Kurzbefehl einrichten</summary><p>Beim Hinzufügen diese Adresse einfügen "
                 f"(geheim halten):</p><input readonly value='{html.escape(url)}' onclick='this.select()'>"
                 "<p><a href='https://github.com/laurensanp/noten2audio/raw/main/Noten2Audio.shortcut'>"
                 "Kurzbefehl laden</a></p></details>")
    return (KOPF + "<h1>🎵 Noten → Audio</h1><form action=/umwandeln method=post enctype=multipart/form-data>"
            "<label>Foto <input type=file name=foto accept='image/*' required></label>"
            + FELDER.replace("{opts}", optionen()) + "</form>" + MERKEN + kanal)


@app.post("/umwandeln", response_class=HTMLResponse)
def web_umwandeln(foto: UploadFile | None = File(None), job: str = Form(""), instrument: str = Form("horn-f"),
                  erster: str = Form("1"), takte: str = Form(""), tempo: str = Form("80"),
                  notiert: str = Form(""), einzaehlen: str = Form("")):
    audio, liste = umwandeln(foto, job, instrument, erster, takte, tempo, notiert, einzaehlen)
    url = f"/datei/{audio.parent.name}/{audio.name}"
    return (KOPF + f"<h2>Fertig</h2><audio controls autoplay loop src='{url}' style='width:100%'></audio>"
            f"<p><a href='{url}' download>Herunterladen</a> · <a href=/>Neues Foto</a></p>"
            "<h3>Andere Takte oder anderes Tempo</h3><form action=/umwandeln method=post enctype=multipart/form-data>"
            f"<input type=hidden name=job value={audio.parent.name}>" + FELDER.replace("{opts}", optionen())
            + "</form>" + MERKEN + f"<h3>Erkannte Takte</h3><pre>{html.escape(liste)}</pre>")


@app.get("/job/{job}", response_class=HTMLResponse)
def job_seite(job: str):
    liste = takte_liste(job_holen(None, job))
    return (KOPF + "<h2>Noten erkannt</h2><p>Takte wählen und umwandeln. Steht „Erster Takt“ richtig, stimmen die "
            "Nummern unten erst nach dem Umwandeln.</p><form action=/umwandeln method=post enctype=multipart/form-data>"
            f"<input type=hidden name=job value={job}>" + FELDER.replace("{opts}", optionen()) + "</form>" + MERKEN
            + f"<h3>Erkannte Takte (ab 1 gezählt)</h3><pre>{html.escape(liste)}</pre>")


@app.get("/fehler", response_class=HTMLResponse)
def fehler_seite(t: str = ""):
    return KOPF + f"<h2>Fehler</h2><p>{html.escape(t)}</p><a href=/>Foto auf der Webseite hochladen</a>"


@app.get("/datei/{job}/{name}")
def datei(job: str, name: str):
    pfad = (ORDNER / job / name).resolve()
    if not JOB_RE.match(job) or ORDNER.resolve() not in pfad.parents or not pfad.is_file():
        raise HTTPException(404, "Datei nicht gefunden (Aufträge werden nach ein paar Tagen gelöscht).")
    return FileResponse(pfad)


def lan_ips():
    try:
        return sorted({a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
                       if not a[4][0].startswith(("127.", "169.254."))})
    except OSError:
        return []


if __name__ == "__main__":
    import uvicorn
    if sys.stdout is None:  # pythonw (Autostart) hat keine Konsole
        sys.stdout = sys.stderr = open(HIER / "web.log", "a", encoding="utf-8", buffering=1)
    else:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cfg = einstellungen()
    port = int(os.environ.get("PORT", cfg["port"]))
    if SPACE:
        TUNNEL["adresse"] = f"https://{SPACE}"
        threading.Thread(target=melden, daemon=True).start()
        if not cfg["zugangscode"]:
            print("Secret N2A_CODE fehlt -> alle Anfragen gesperrt", flush=True)
    elif cfg["tunnel"]:
        threading.Thread(target=tunnel, args=(port,), daemon=True).start()
        print(f"Für den iPhone-Kurzbefehl: https://ntfy.sh/{cfg['zugangscode']}/raw?poll=1&since=latest")
    print("noten2audio läuft. Im WLAN am Handy öffnen:")
    for ip in lan_ips():
        print(f"  http://{ip}:{port}")
    print(f"  http://{socket.gethostname()}.local:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
