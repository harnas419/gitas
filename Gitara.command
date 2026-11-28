#!/bin/zsh
# Dwuklik w Finderze uruchamia aplikację w Terminalu.
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"
uv run gitara "$@"
echo
echo "Program zakończony. Możesz zamknąć to okno."
