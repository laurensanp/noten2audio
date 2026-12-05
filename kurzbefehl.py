"""Baut den iOS-Kurzbefehl „Noten → Audio“ als unsignierte .shortcut-Datei (binäre plist).

Signiert wird er in GitHub Actions auf macOS (`shortcuts sign`), siehe .github/workflows/kurzbefehl.yml.
Beim Import fragt iOS nach der Server-Adresse und dem Instrument (WFWorkflowImportQuestions).
"""
import plistlib
import sys
import uuid
from pathlib import Path

ZIEL = Path(sys.argv[1] if len(sys.argv) > 1 else "noten2audio-unsigniert.shortcut")
ERSATZ = "￼"  # Platzhalterzeichen für eine Variable mitten im Text


def ausgabe(uid, name):
    return {"Type": "ActionOutput", "OutputUUID": uid, "OutputName": name}


def variable(ref):
    return {"Value": ref, "WFSerializationType": "WFTextTokenAttachment"}


def text(teile):
    """teile: Liste aus str und Variablen-Referenzen -> WFTextTokenString."""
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


def frage(uid, typ, prompt, standard=None):
    p = {"WFInputType": typ, "WFAskActionPrompt": prompt}
    if standard is not None:
        p["WFAskActionDefaultAnswerNumber" if typ == "Number" else "WFAskActionDefaultAnswer"] = standard
    return aktion("ask", uid, **p)


def feld(schluessel, wert, datei=False):
    if datei:
        return {"WFItemType": 5, "WFKey": text([schluessel]),
                "WFValue": {"Value": wert, "WFSerializationType": "WFTokenAttachmentParameterState"}}
    return {"WFItemType": 0, "WFKey": text([schluessel]), "WFValue": text([wert] if isinstance(wert, str) else [wert])}


SERVER, INSTR, BILD, ERSTER, TAKTE, TEMPO, ERGEBNIS = (str(uuid.uuid4()).upper() for _ in range(7))

aktionen = [
    aktion("gettext", SERVER, WFTextActionText="http://192.168.178.20:8000"),
    aktion("gettext", INSTR, WFTextActionText="horn-f"),
    aktion("image.convert", BILD, WFImageFormat="JPEG", WFImagePreserveMetadata=True,
           WFInput=variable({"Type": "ExtensionInput"})),
    frage(ERSTER, "Number", "Erster Takt auf dem Foto?", "1"),
    frage(TAKTE, "Text", "Welche Takte? (z. B. 65-72, leer = alle)", ""),
    frage(TEMPO, "Number", "Tempo (Viertel pro Minute)?", "80"),
    aktion("downloadurl", ERGEBNIS,
           WFURL=text([ausgabe(SERVER, "Text"), "/api/umwandeln"]),
           WFHTTPMethod="POST", WFHTTPBodyType="Form", ShowHeaders=False,
           WFFormValues={"Value": {"WFDictionaryFieldValueItems": [
               feld("foto", ausgabe(BILD, "Converted Image"), datei=True),
               feld("instrument", ausgabe(INSTR, "Text")),
               feld("erster", ausgabe(ERSTER, "Provided Input")),
               feld("takte", ausgabe(TAKTE, "Provided Input")),
               feld("tempo", ausgabe(TEMPO, "Provided Input")),
           ]}, "WFSerializationType": "WFDictionaryFieldValue"}),
    # Quick Look zeigt bei Erfolg den Player, bei Fehlern den Text vom Server
    aktion("previewdocument", WFInput=variable(ausgabe(ERGEBNIS, "Contents of URL"))),
]

kurzbefehl = {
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
        {"ActionIndex": 0, "Category": "Parameter", "ParameterKey": "WFTextActionText",
         "Text": "Adresse deines PCs, wie der Installer sie anzeigt (z. B. http://192.168.178.20:8000)",
         "DefaultValue": "http://192.168.178.20:8000"},
        {"ActionIndex": 1, "Category": "Parameter", "ParameterKey": "WFTextActionText",
         "Text": "Instrument: c, horn-f, trompete-b, klarinette-b, altsax, tenorsax, posaune oder tuba",
         "DefaultValue": "horn-f"},
    ],
    "WFWorkflowHasShortcutInputVariables": True,
    "WFQuickActionSurfaces": [],
}

ZIEL.write_bytes(plistlib.dumps(kurzbefehl, fmt=plistlib.FMT_BINARY))
assert plistlib.loads(ZIEL.read_bytes())["WFWorkflowActions"][6]["WFWorkflowActionParameters"]["WFHTTPMethod"] == "POST"
print(f"-> {ZIEL}")
