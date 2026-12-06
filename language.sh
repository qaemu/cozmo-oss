#!/bin/sh
# Sets the language Cozmo hears and speaks: ./language.sh es (Spanish) or ./language.sh en (English).
# He reads it on every question, so it applies from the next one, with no restart.
case "$1" in
    es) echo es > "$HOME/.cozmo_language" && echo "Cozmo now hears and speaks Spanish." ;;
    en) echo en > "$HOME/.cozmo_language" && echo "Cozmo now hears and speaks English." ;;
    *) echo "Usage: $0 es|en  (now: $(cat "$HOME/.cozmo_language" 2>/dev/null || echo es))"; exit 1 ;;
esac
