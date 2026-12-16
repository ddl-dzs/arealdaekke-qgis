#!/usr/bin/env bash
# Alle tests: enheds- og QGIS-tests med QGIS' Python, regression mod v5.9 i reference-venv'et.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${QGIS_PYTHON:-/usr/bin/python3.12}
export QT_QPA_PLATFORM=offscreen
echo "== Enhedstests og QGIS (headless) =="
"$PY" -m pytest -q tests/test_kerne.py tests/test_kontekst.py tests/test_terraen.py tests/test_qgis.py
if [ -x .venv-ref/bin/python ]; then
  echo "== Regression mod arealdaekke_v5_9.py =="
  .venv-ref/bin/python -m pytest -q tests/test_mod_v5_9.py
else
  echo "(Springer regressionstesten over: kør scripts/opsaetning.sh for at lave .venv-ref)"
fi
