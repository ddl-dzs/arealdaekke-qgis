# -*- coding: utf-8 -*-
"""Kopierer plugin'et til QGIS-profilen på denne computer (til udvikling på egen maskine).

    python scripts/installer_lokalt.py [--profil default]

Genstart QGIS bagefter (eller brug plugin'et "Plugin Reloader"), og slå Arealdække til
under Plugins -> Administrér og installér plugins -> Installerede.
"""

import argparse
import os
import shutil
import sys

ROD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def plugin_mappe(profil):
    if sys.platform.startswith("win"):
        base = os.path.join(os.environ["APPDATA"], "QGIS", "QGIS3")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support/QGIS/QGIS3")
    else:
        base = os.path.expanduser("~/.local/share/QGIS/QGIS3")
    return os.path.join(base, "profiles", profil, "python", "plugins")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profil", default="default")
    a = ap.parse_args()
    maal = os.path.join(plugin_mappe(a.profil), "arealdaekke")
    if os.path.exists(maal):
        shutil.rmtree(maal)
    shutil.copytree(os.path.join(ROD, "arealdaekke"), maal,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    print(f"Installeret i {maal}")


if __name__ == "__main__":
    main()
