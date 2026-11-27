#!/bin/bash

cd "$(dirname "$0")" || exit 1

export PYTHONPATH="$PWD/src"

.venv/bin/python -m http_tester

##!/bin/bash

# cd "$(dirname "$0")" || exit 1

# .venv/bin/python -m http_tester