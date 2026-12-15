#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ "$(uname -s)" != Darwin ]; then
  echo "Run this launcher on the Mac that will collect your data."
  exit 1
fi
export CHROMIUM="${CHROMIUM:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
if [ ! -x "$CHROMIUM" ] && [ -x "$HOME/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ]; then
  export CHROMIUM="$HOME/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
fi
if [ ! -x "$CHROMIUM" ]; then
  echo "Google Chrome was not found. Set CHROMIUM to its executable before retrying."
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  interpreter="$(command -v python3 || true)"
  if [ -z "$interpreter" ] || ! "$interpreter" -c 'import sys; sys.exit(sys.version_info < (3,9))'; then
    echo "Python 3.9+ is required. If you use Homebrew, run brew install python, then retry."
    exit 1
  fi
  "$interpreter" -m venv .venv
fi
if ! .venv/bin/python -c 'import playwright.sync_api, matplotlib, numpy' 2>/dev/null; then
  .venv/bin/python -m pip install 'playwright>=1.50,<2' 'matplotlib>=3.7,<4' 'numpy>=1.23,<3'
fi
case "${1:-standard}" in
  standard)
    folder=results
    options=(--pairs 10)
    ;;
  --demo)
    folder="$(mktemp -d demo-XXXXXX)"
    options=(--pairs 1 --visible)
    ;;
  --watch)
    folder=results-visible
    options=(--pairs 10 --visible)
    ;;
  *) echo "Options: --demo or --watch"; exit 1 ;;
esac
echo "Output: $folder. Keep the lid open during playback."
caffeinate -i .venv/bin/python run.py "${options[@]}" --output "$folder"
open -R "$folder/Results-to-share.zip"
