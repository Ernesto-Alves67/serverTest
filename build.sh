#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

build_python=build/venv-linux/bin/python
if ! "$build_python" -m pip --version >/dev/null 2>&1; then
    python3 -m venv build/venv-linux
fi

"$build_python" -m pip install . 'PyInstaller>=6.12,<7'
"$build_python" -m PyInstaller \
    --noconfirm --onefile --name http-tester \
    --distpath dist --workpath build/linux --specpath build/linux \
    src/http_tester/__main__.py

cp assets/http-tester.png assets/http-tester.desktop dist/

printf 'Executavel gerado: %s/dist/http-tester\n' "$PWD"
