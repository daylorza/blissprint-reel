#!/usr/bin/env bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

usage() {
  echo "Usage: render.sh [--fast-preview] <project-dir>" >&2
  exit 2
}

FAST_PREVIEW=0
PROJECT_DIR=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --fast-preview)
      FAST_PREVIEW=1
      shift
      ;;
    -h|--help)
      usage
      ;;
    -*)
      echo "Unknown option: $1" >&2
      usage
      ;;
    *)
      [[ -z "$PROJECT_DIR" ]] || usage
      PROJECT_DIR="$1"
      shift
      ;;
  esac
done

[[ -n "$PROJECT_DIR" ]] || usage
cd -- "$PROJECT_DIR"
[[ -s index.html ]] || { echo "Missing index.html in $PROJECT_DIR" >&2; exit 2; }

name="${PWD##*/}"
base="${name#hf-}"

if [[ "$FAST_PREVIEW" -eq 1 ]]; then
  file="../${base}-preview.mp4"
  logfile="render-preview.log"
  QUALITY="${QUALITY:-medium}"
else
  file="../${base}.mp4"
  logfile="render.log"
  QUALITY="${QUALITY:-high}"
  for target in "$file" "$logfile"; do
    [[ ! -e "$target" && ! -L "$target" ]] || {
      echo "Already exists: $target. Use a fresh versioned project folder." >&2; exit 2
    }
  done
fi

if [[ -z ${HF:-} ]]; then
  HF=$(command -v hyperframes || true)
  if [[ -z $HF ]]; then
    for bin in "$HOME"/.npm/_npx/*/node_modules/.bin/hyperframes; do
      if [[ -x "$bin" ]]; then HF="$bin"; break; fi
    done
  fi
fi
[[ -n ${HF:-} ]] || { echo "HyperFrames not found. Set HF or install via npx hyperframes." >&2; exit 2; }

# Determine WORKERS automatically if unset: default to 1 for >35s renders with ProRes 4444 cutout.mov to avoid OOM
if [[ -z "${WORKERS:-}" ]]; then
  WORKERS=2
  if [[ -f cutout.mov ]]; then
    DUR_SEC="$(python3 - <<'PY' 2>/dev/null || echo 0
import re
from pathlib import Path
html = Path("index.html").read_text(errors="ignore")
m = re.search(r'data-duration\s*=\s*["\']([0-9]+(?:\.[0-9]+)?)["\']', html)
print(m.group(1) if m else 0)
PY
)"
    if [[ "$DUR_SEC" == "0" ]] && command -v ffprobe >/dev/null 2>&1; then
      DUR_SEC="$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 cutout.mov 2>/dev/null || echo 0)"
    fi
    IS_LONG="$(python3 -c "print(1 if float('${DUR_SEC:-0}') > 35.0 else 0)" 2>/dev/null || echo 0)"
    if [[ "$IS_LONG" -eq 1 ]]; then
      WORKERS=1
    fi
  fi
fi

NODE_HEAP_MB="${NODE_HEAP_MB:-8192}"
export NODE_OPTIONS="${NODE_OPTIONS:+$NODE_OPTIONS }--max-old-space-size=${NODE_HEAP_MB}"

START_TS="$(date +%s)"
if [[ "$FAST_PREVIEW" -eq 1 ]]; then
  : > "$logfile"
else
  (set -C; : > "$logfile")
fi

echo "Rendering $file (quality=$QUALITY, workers=$WORKERS, heap=${NODE_HEAP_MB}MB, preview=$FAST_PREVIEW)" | tee -a "$logfile"
{
  "$HF" --version &&
  "$HF" lint &&
  "$HF" render --fps 30 --quality "$QUALITY" --workers "$WORKERS" --strict --no-best-effort --format mp4 -o "$file"
} 2>&1 | tee -a "$logfile"

test -s "$file"

END_TS="$(date +%s)"
ELAPSED=$((END_TS - START_TS))
MINS=$((ELAPSED / 60))
SECS=$((ELAPSED % 60))
echo "Render completed in ${MINS}m ${SECS}s (${ELAPSED}s) -> $file" | tee -a "$logfile"
