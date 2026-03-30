#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────
#  Oracle AWR Analyzer - Standalone Executable Build Script
#  Requires: pip install pyinstaller oracledb PyYAML
#
#  Usage:
#    chmod +x build.sh
#    ./build.sh             # build for current OS
#    ./build.sh --onedir    # build as directory (faster startup)
#
#  Output:
#    dist/oracle_awr        (Linux/macOS single file)
#    dist/oracle_awr.exe    (Windows single file)
# ──────────────────────────────────────────────────────────────────

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

NAME="oracle_awr"
ENTRY="main.py"
MODE="${1:---onefile}"   # --onefile (default) or --onedir

echo "==> Installing/upgrading build dependencies ..."
pip install --quiet --upgrade pyinstaller oracledb PyYAML

echo "==> Cleaning previous build ..."
rm -rf build dist "${NAME}.spec"

echo "==> Building executable (mode: ${MODE}) ..."
pyinstaller \
    ${MODE} \
    --name "${NAME}" \
    --noconfirm \
    --clean \
    --hidden-import oracledb \
    --hidden-import yaml \
    --hidden-import getpass \
    --collect-all oracledb \
    "${ENTRY}"

echo ""
echo "==> Build complete."
ls -lh dist/

echo ""
echo "Usage examples:"
echo "  ./dist/${NAME} --help"
echo "  ./dist/${NAME} -H <host> -s <service> -u <user>"
echo "  ./dist/${NAME} --config config.yaml"
