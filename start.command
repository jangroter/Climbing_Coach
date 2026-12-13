#!/bin/bash
# Double-click to start the dashboard. Close this window to stop it.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  echo "The program 'uv' is not installed yet. See 'Install' in README.md."
  read -r -p "Press Enter to close."
  exit 1
fi
uv run --no-dev streamlit run app/main.py || read -r -p "Something went wrong. Press Enter to close."
