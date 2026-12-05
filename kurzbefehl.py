"""Baut den iOS-Kurzbefehl „Noten → Audio“ als unsignierte .shortcut-Datei (binäre plist).

Der Kurzbefehl kennt keine Server-Adresse: Er holt die fertige Upload-Adresse bei ntfy.sh/<zugangscode>,
lädt das Foto dorthin hoch und öffnet die Seite, die der Server zurückgibt. Alles andere passiert auf dem Server.
Die ntfy-Adresse (mit Zugangscode) fragt iOS beim Import ab, er steht also nicht in der Datei. Deshalb darf sie zum Signieren
an einen fremden Dienst (sign.shortcuty.app), das Ergebnis liegt als Noten2Audio.shortcut im Repo.

  python kurzbefehl.py [ziel.shortcut]
"""
import plistlib
import sys
import uuid
from pathlib import Path

ERSATZ = "￼"  # Platzhalterzeichen für eine Variable mitten im Text


def ausgabe(uid, name):
    return {"Type": "ActionOutput", "OutputUUID": uid, "OutputName": name}


def variable(ref):
    return {"Value": ref, "WFSerializationType": "WFTextTokenAttachment"}


def text(*teile):
    """str und Variablen-Referenzen -> WFTextTokenString."""
    s, anh = "", {}
    for t in teile:
        if isinstance(t, str):
            s += t
        else:
            anh[f"{{{len(s)}, 1}}"] = t
            s += ERSATZ
    return {"Value": {"string": s, "attachmentsByRange": anh}, "WFSerializationType": "WFTextTokenString"}


def aktion(ident, uid=None, **params):
    if uid:
        params["UUID"] = uid
    return {"WFWorkflowActionIdentifier": f"is.workflow.actions.{ident}", "WFWorkflowActionParameters": params}


def bauen() -> dict:
    # Nur reine URL-Variablen in URL-Feldern: Text-Variablen dort scheitern auf neuem iOS
    # mit „keine Konvertierung von formatierter Text in URL“.
    KANAL, ANTWORT, ZIEL, BILD, SEITE = (str(uuid.uuid4()).upper() for _ in range(5))
    aktionen = [
        # URL-Felder sind Textfelder: immer als Token-String, auch wenn fest oder nur eine Variable
        aktion("url", KANAL, WFURLActionURL=text("https://ntfy.sh/DEIN-CODE/raw?poll=1&since=latest")),
        aktion("downloadurl", ANTWORT, WFURL=text(ausgabe(KANAL, "URL")), WFHTTPMethod="GET", ShowHeaders=False),
        # „URLs aus Eingabe“ hat ein Textfeld: nackte Variable bleibt grau/leer, Token-String verbindet
        aktion("detect.link", ZIEL, WFInput=text(ausgabe(ANTWORT, "Contents of URL"))),
        aktion("image.convert", BILD, WFImageFormat="JPEG", WFImagePreserveMetadata=True,
               WFInput=variable({"Type": "ExtensionInput"})),
        # Foto als ganzer Body (Typ „Datei“): ohne Advanced=True ignoriert iOS die Methode
        aktion("downloadurl", SEITE, WFURL=text(ausgabe(ZIEL, "URLs")), Advanced=True, WFHTTPMethod="POST",
               WFHTTPBodyType="File", WFRequestVariable=variable(ausgabe(BILD, "Converted Image")),
               ShowHeaders=False),
        aktion("openurl", WFInput=variable(ausgabe(SEITE, "Contents of URL"))),
    ]
    return {
        "WFWorkflowActions": aktionen,
        "WFWorkflowClientVersion": "2605.0.5",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {"WFWorkflowIconStartColor": 4282601983, "WFWorkflowIconGlyphNumber": 59511},
        "WFWorkflowTypes": ["ActionExtension"],  # im Teilen-Menü bei Fotos
        "WFWorkflowInputContentItemClasses": ["WFImageContentItem"],
        "WFWorkflowNoInputBehavior": {"Name": "WFWorkflowNoInputBehaviorAskForInput",
                                      "Parameters": {"ItemClass": "WFPhotoMediaContentItem"}},
        "WFWorkflowImportQuestions": [
            {"ActionIndex": 0, "Category": "Parameter", "ParameterKey": "WFURLActionURL",
             "Text": "Adresse aus dem Installer bzw. von der Startseite im WLAN (https://ntfy.sh/n2a-…)",
             "DefaultValue": "https://ntfy.sh/DEIN-CODE/raw?poll=1&since=latest"},
        ],
        "WFWorkflowHasShortcutInputVariables": True,
        "WFQuickActionSurfaces": [],
    }


if __name__ == "__main__":
    ziel = Path(sys.argv[1] if len(sys.argv) > 1 else "Noten2Audio-unsigniert.shortcut")
    daten = bauen()
    ziel.write_bytes(plistlib.dumps(daten, fmt=plistlib.FMT_BINARY))
    zurueck = plistlib.loads(ziel.read_bytes())
    assert [a["WFWorkflowActionIdentifier"].rsplit(".", 1)[-1] for a in zurueck["WFWorkflowActions"]] == \
        ["url", "downloadurl", "link", "convert", "downloadurl", "openurl"]
    assert "n2a-" not in ziel.read_bytes().decode("latin-1").replace("beginnt mit n2a-", "")  # kein Code in der Datei
    print(f"-> {ziel}")
