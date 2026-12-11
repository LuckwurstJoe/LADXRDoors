#!/usr/bin/env python3
"""Baut die Web-Oberfläche als statischen Ordner zum Hochladen auf einen Webserver.

    python build_web.py [Zielordner]     (Standard: work/web)

Inhalt des Zielordners:
  - alles aus www/ (index.html, js/, ...)
  - js/ladxr.tar.gz: der Python-Code, den der Browser ausführt (ohne work/, ROMs, Spielstände, Git-Daten)
  - LADXR/gfx/: die Sprite-Grafiken, die die Seite unter diesem Pfad lädt

Den Inhalt des Zielordners in das Web-Verzeichnis des Servers kopieren. Nach jeder Code-Änderung neu bauen.
"""
import os
import shutil
import sys
import json
import tarfile

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Nie mit einpacken: lokale Arbeitsdateien, ROMs, Spielstände, Git und Python-Zwischendateien
EXCLUDE_DIRS = {"work", ".git", ".github", ".tinyci", "__pycache__", ".vscode", "www", "docs"}
EXCLUDE_SUFFIXES = (".gbc", ".gb", ".sav", ".pyc", ".tar.gz", ".zip")


def _filter(info):
    parts = [p for p in info.name.replace("\\", "/").split("/") if p not in ("", ".")]
    if any(p in EXCLUDE_DIRS for p in parts):
        return None
    name = parts[-1].lower() if parts else ""
    if name.endswith(EXCLUDE_SUFFIXES):
        return None
    if name.startswith("ladxr_") and name.endswith((".txt", ".json")):   # Spoiler-Logs
        return None
    return info


# Optionen, die mit Door Shuffle nicht gehen: nur im Webpaket ausblenden (www/js/options.js bleibt unverändert)
REMOVE_OPTION_VALUES = {"overworld": {"nodungeons", "dungeonchain", "random", "alttp"}}
REMOVE_SETTINGS = {"dungeonchainlength"}


def filter_options(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    head, body = text.split("=", 1)
    options = json.loads(body)
    out = []
    for opt in options:
        if opt["key"] in REMOVE_SETTINGS:
            continue
        drop = REMOVE_OPTION_VALUES.get(opt["key"])
        if drop and "options" in opt:
            opt["options"] = [o for o in opt["options"] if o["key"] not in drop]
        out.append(opt)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(head + "=\n" + json.dumps(out, indent=1) + "\n")


def make_tar(dest):
    """Python-Code als ladxr.tar.gz (so wie ihn js/worker.js entpackt)."""
    with tarfile.open(dest, "w:gz") as tar:
        tar.add(BASE_DIR, arcname="", filter=_filter)


def build(target):
    # Vorhandenen Zielordner überschreiben (Dateien ersetzen, ohne zu löschen)
    shutil.copytree(os.path.join(BASE_DIR, "www"), target, dirs_exist_ok=True)
    filter_options(os.path.join(target, "js", "options.js"))
    make_tar(os.path.join(target, "js", "ladxr.tar.gz"))
    shutil.copytree(os.path.join(BASE_DIR, "gfx"), os.path.join(target, "LADXR", "gfx"), dirs_exist_ok=True)
    # Kontrolle: keine ROM im Archiv
    with tarfile.open(os.path.join(target, "js", "ladxr.tar.gz")) as tar:
        bad = [n for n in tar.getnames() if n.lower().endswith(EXCLUDE_SUFFIXES) or "work" in n.split("/")]
    assert not bad, f"Unerwünschte Dateien im Archiv: {bad}"


if __name__ == "__main__":
    target = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE_DIR, "work", "web"))
    build(target)
    print("Fertig:", target)
