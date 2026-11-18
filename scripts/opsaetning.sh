#!/usr/bin/env bash
# Opsætning af udviklingsmiljø på Ubuntu 24.04 (fx en Claude Code-cloudsession):
# QGIS 3.34 med Python-bindinger + afhængigheder, og et reference-venv til v5.9-testen.
set -euo pipefail
cd "$(dirname "$0")/.."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends qgis python3-qgis qgis-providers python3-gdal \
  python3-numpy python3-scipy python3-shapely python3-openpyxl python3-requests python3-pytest \
  python3-rasterio python3-pandas python3-pil python3-venv
if [ ! -x .venv-ref/bin/python ]; then
  /usr/bin/python3.12 -m venv --system-site-packages .venv-ref
  .venv-ref/bin/pip install -q "numpy<2" "geopandas>=1.0,<1.1" "pyogrio<0.11" pytest
fi
echo "Klar. Kør scripts/test.sh"
