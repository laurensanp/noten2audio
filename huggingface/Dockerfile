# Hugging Face Space (SDK: Docker). Holt den aktuellen Stand von GitHub.
# Secret N2A_CODE im Space setzen: Zugangscode und zugleich ntfy-Kanal für den Kurzbefehl.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
        git ffmpeg fluidsynth fluid-soundfont-gm libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
USER user
ENV VENV=/home/user/venv PORT=7860 PYTHONUNBUFFERED=1
ENV PATH=$VENV/bin:$PATH
WORKDIR /home/user
# ändert sich mit jedem Commit auf main -> Neubau holt den neuen Stand statt des Caches
ADD https://api.github.com/repos/laurensanp/noten2audio/git/refs/heads/main /tmp/stand.json
RUN git clone --depth 1 https://github.com/laurensanp/noten2audio app
WORKDIR /home/user/app
RUN python -m venv $VENV && pip install --no-cache-dir -r requirements.txt && homr --init \
    && ln -s /usr/share/sounds/sf2/FluidR3_GM.sf2 soundfont.sf2
EXPOSE 7860
CMD ["python", "web.py"]
