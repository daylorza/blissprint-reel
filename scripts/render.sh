#!/usr/bin/env bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

[[ $# -eq 1 ]] || { echo "Usage: render.sh <project-dir>" >&2; exit 2; }
cd -- "$1"
[[ -s index.html ]] || { echo "Missing index.html in $1" >&2; exit 2; }

name="${PWD##*/}"
file="../${name#hf-}.mp4"
for target in "$file" render.log; do
  [[ ! -e "$target" && ! -L "$target" ]] || {
    echo "Already exists: $target. Use a fresh versioned project folder." >&2; exit 2
  }
done

if [[ -z ${HF:-} ]]; then
  HF=$(command -v hyperframes || true)
  if [[ -z $HF ]]; then
    for bin in "$HOME"/.npm/_npx/*/node_modules/.bin/hyperframes; do
      if [[ -x "$bin" ]]; then HF="$bin"; break; fi
    done
  fi
fi
[[ -n ${HF:-} ]] || { echo "HyperFrames not found. Set HF or install via npx hyperframes." >&2; exit 2; }

export NODE_OPTIONS="${NODE_OPTIONS:+$NODE_OPTIONS }--max-old-space-size=8192"
(set -C; : > render.log)
{
  "$HF" --version &&
  "$HF" lint &&
  "$HF" render --fps 30 --quality high --workers 2 --strict --no-best-effort --format mp4 -o "$file"
} 2>&1 | tee -a render.log
test -s "$file"
