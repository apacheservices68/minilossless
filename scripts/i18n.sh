#!/bin/bash
# Author: Banh Vinh (@apacheservices68)
# 12052026 Collect new strings, merge them into the .po files, then compile the .mo files.
# 12052026 Run it, translate the empty msgstr entries, and run it again.
set -e
cd "$(dirname "$0")/.."
POT=assets/locales/app.pot
pybabel extract -k N_ --omit-header --sort-by-file -o "$POT" app
pybabel update -D app -d assets/locales -i "$POT" --no-fuzzy-matching --ignore-obsolete
pybabel compile -D app -d assets/locales
