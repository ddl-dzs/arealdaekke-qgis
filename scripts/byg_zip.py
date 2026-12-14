# -*- coding: utf-8 -*-
"""Bygger dist/arealdaekke_v<version>.zip til QGIS: Plugins -> Administrér og installér
plugins -> Installér fra ZIP.   Kør:  python scripts/byg_zip.py"""

import os
import re
import sys
import zipfile

ROD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAKKE = os.path.join(ROD, "arealdaekke")


def version():
    tekst = open(os.path.join(PAKKE, "parametre.py"), encoding="utf-8").read()
    v = re.search(r'^PLUGIN_VERSION = "([\d.]+)"', tekst, re.M).group(1)
    meta = open(os.path.join(PAKKE, "metadata.txt"), encoding="utf-8").read()
    mv = re.search(r"^version=([\d.]+)", meta, re.M).group(1)
    if v != mv:
        sys.exit(f"Versionen i parametre.py ({v}) og metadata.txt ({mv}) er forskellige.")
    return v


def main():
    v = version()
    os.makedirs(os.path.join(ROD, "dist"), exist_ok=True)
    ud = os.path.join(ROD, "dist", f"arealdaekke_v{v.replace('.', '_')}.zip")
    with zipfile.ZipFile(ud, "w", zipfile.ZIP_DEFLATED) as z:
        for mappe, undermapper, filer in os.walk(PAKKE):
            undermapper[:] = [d for d in undermapper if d != "__pycache__"]
            for f in sorted(filer):
                if f.endswith((".pyc", ".pyo")):
                    continue
                sti = os.path.join(mappe, f)
                z.write(sti, os.path.relpath(sti, ROD))
    print(ud)


if __name__ == "__main__":
    main()
