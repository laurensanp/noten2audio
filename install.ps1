# noten2audio – Installieren, Aktualisieren, Einstellungen, Deinstallieren
#   irm https://raw.githubusercontent.com/laurensanp/noten2audio/main/install.ps1 | iex
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Name    = 'noten2audio'
$Repo    = 'laurensanp/noten2audio'
$Dir     = Join-Path $env:LOCALAPPDATA $Name
$Startup = Join-Path ([Environment]::GetFolderPath('Startup')) "$Name.lnk"
$Menu    = Join-Path ([Environment]::GetFolderPath('Programs')) "$Name.lnk"
$Py      = Join-Path $Dir '.venv\Scripts\python.exe'
$PyW     = Join-Path $Dir '.venv\Scripts\pythonw.exe'
$Uv      = Join-Path $Dir 'uv\uv.exe'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $Dir 'python'   # Python bleibt im Installordner
$env:UV_CACHE_DIR          = Join-Path $Dir 'uv\cache'

function Stop-Server {
    Get-CimInstance Win32_Process -Filter "Name like 'python%' or Name = 'cloudflared.exe'" |
        Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($Dir, 'OrdinalIgnoreCase') } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

function New-Link($Pfad, $Ziel, $Argumente) {
    $l = (New-Object -ComObject WScript.Shell).CreateShortcut($Pfad)
    $l.TargetPath = $Ziel; $l.Arguments = $Argumente; $l.WorkingDirectory = $Dir; $l.Save()
}

function Install-App([switch]$OhneStart) {
    New-Item -ItemType Directory -Force $Dir | Out-Null
    $tmp = Join-Path $env:TEMP "$Name-setup"
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $tmp | Out-Null

    if (-not (Test-Path $Uv)) {
        Write-Host 'Lade uv (Python-Verwaltung) ...'
        Invoke-WebRequest 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' -OutFile "$tmp\uv.zip"
        Expand-Archive "$tmp\uv.zip" (Join-Path $Dir 'uv') -Force
    }

    Write-Host 'Lade noten2audio ...'
    Invoke-WebRequest "https://github.com/$Repo/archive/refs/heads/main.zip" -OutFile "$tmp\src.zip"
    Expand-Archive "$tmp\src.zip" $tmp -Force
    Copy-Item -Recurse -Force (Join-Path $tmp "$Name-main\*") $Dir   # einstellungen.json ist nicht im Repo, bleibt also
    Remove-Item -Recurse -Force $tmp

    Write-Host 'Richte Python 3.12 ein und installiere Pakete (beim ersten Mal ein paar Minuten) ...'
    if (-not (Test-Path $Py)) { & $Uv venv --python 3.12 (Join-Path $Dir '.venv') | Out-Null }
    & $Uv pip install --python $Py -r (Join-Path $Dir 'requirements.txt')
    if ($LASTEXITCODE) { throw 'Paketinstallation fehlgeschlagen.' }
    Write-Host 'Lade Erkennungsmodelle ...'
    & (Join-Path $Dir '.venv\Scripts\homr.exe') --init
    if ($LASTEXITCODE) { throw 'homr --init fehlgeschlagen.' }

    $cf = Join-Path $Dir 'cloudflared.exe'
    if (-not (Test-Path $cf)) {
        Write-Host 'Lade cloudflared (Zugang von unterwegs) ...'
        Invoke-WebRequest 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile $cf
    }

    if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Host 'Installiere ffmpeg (für MP3, sonst gibt es WAV) ...'
        winget install --id Gyan.FFmpeg -e --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Null
    }

    New-Link $Startup $PyW "`"$Dir\web.py`""
    New-Link $Menu 'http://localhost:8000' ''
    if (-not $OhneStart) { Start-Process $PyW "`"$Dir\web.py`"" -WorkingDirectory $Dir -WindowStyle Hidden }
}

function Show-Adressen {
    $port = 8000
    $cfg = Join-Path $Dir 'einstellungen.json'
    if (Test-Path $cfg) { try { $port = (Get-Content $cfg -Raw | ConvertFrom-Json).port } catch {} }
    Write-Host ''
    Write-Host "Fertig. Der Server startet ab jetzt mit Windows. Am Handy (gleiches WLAN) öffnen:" -ForegroundColor Green
    Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' -and $_.PrefixOrigin -ne 'WellKnown' } |
        ForEach-Object { Write-Host "  http://$($_.IPAddress):$port" }
    Write-Host "Fragt Windows nach der Firewall: 'Private Netzwerke' erlauben, sonst kommt das Handy im WLAN nicht durch."
    for ($i = 0; $i -lt 20 -and -not (Test-Path $cfg); $i++) { Start-Sleep 1 }   # legt der Server beim ersten Start an
    if (Test-Path $cfg) {
        $code = (Get-Content $cfg -Raw | ConvertFrom-Json).zugangscode
        Write-Host ''
        Write-Host 'iPhone-Kurzbefehl (geht auch unterwegs):' -ForegroundColor Green
        Write-Host "  1. Am iPhone in Safari öffnen: https://github.com/$Repo/raw/main/Noten2Audio.shortcut"
        Write-Host "  2. Beim Hinzufügen diese Adresse einfügen (geheim halten):"
        Write-Host "     https://ntfy.sh/$code/raw?poll=1&since=latest"
        Write-Host '     Steht auch auf der Startseite im WLAN unter "iPhone-Kurzbefehl einrichten".' 
    }
}

if (Test-Path (Join-Path $Dir 'web.py')) {
    Write-Host "$Name ist installiert."
    Write-Host '[1] Update  [2] Settings  [3] Uninstall  [0] Cancel'
    switch (Read-Host 'Auswahl') {
        '1' { Stop-Server; Install-App -OhneStart; Write-Host 'Aktualisiert. Der Server bleibt aus, starten mit dem Autostart-Link oder im Leitstand.'; Show-Adressen }
        '2' {
            $cfg = Join-Path $Dir 'einstellungen.json'
            if (-not (Test-Path $cfg)) { '{ "port": 8000, "soundfont": "soundfont.sf2", "jobs_behalten_tage": 7 }' | Set-Content $cfg -Encoding utf8 }
            Start-Process notepad $cfg -Wait
            Stop-Server
            Start-Process $PyW "`"$Dir\web.py`"" -WorkingDirectory $Dir -WindowStyle Hidden
            Write-Host 'Server mit neuen Einstellungen neu gestartet.'
        }
        '3' {
            Stop-Server
            Remove-Item -Force $Startup, $Menu -ErrorAction SilentlyContinue
            Remove-Item -Recurse -Force $Dir
            Write-Host "$Name wurde entfernt."
        }
        default { Write-Host 'Abgebrochen.' }
    }
} else {
    Install-App
    Show-Adressen
}
