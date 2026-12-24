#!/usr/bin/env bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

usage() {
  cat >&2 <<'EOF'
Usage: make_matte.sh <take_900x1600.mp4> <cutout.mov> [--theme light|dark] [--sheet <matte_review.jpg>]
EOF
  exit 2
}

if [[ "$(uname -s)" != "Darwin" ]] || ! command -v swift >/dev/null 2>&1; then
  echo "Error: make_matte.sh requires macOS with Apple Vision (swift)." >&2
  echo "Use --mode raw-pip (rounded camera box fallback) in scaffold.py instead." >&2
  exit 1
fi

INPUT=""
OUTPUT=""
THEME="light"
SHEET=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --theme)
      [[ $# -ge 2 ]] || usage
      THEME="$2"
      shift 2
      ;;
    --sheet)
      [[ $# -ge 2 ]] || usage
      SHEET="$2"
      shift 2
      ;;
    -h|--help)
      usage
      ;;
    -*)
      echo "Unknown option: $1" >&2
      usage
      ;;
    *)
      if [[ -z "$INPUT" ]]; then
        INPUT="$1"
      elif [[ -z "$OUTPUT" ]]; then
        OUTPUT="$1"
      else
        usage
      fi
      shift
      ;;
  esac
done

[[ -n "$INPUT" && -n "$OUTPUT" ]] || usage
[[ -f "$INPUT" ]] || { echo "Input video not found: $INPUT" >&2; exit 1; }

case "$THEME" in
  light) BG_HEX="0xF5F5F5" ;;
  dark)  BG_HEX="0x0C1017" ;;
  *) echo "Invalid --theme '$THEME' (expected light or dark)" >&2; exit 2 ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
MATTE_SWIFT="$SKILL_DIR/templates/matte.swift"
[[ -f "$MATTE_SWIFT" ]] || { echo "Missing matte template: $MATTE_SWIFT" >&2; exit 1; }

command -v ffmpeg >/dev/null 2>&1 || { echo "ffmpeg not found in PATH" >&2; exit 1; }
command -v ffprobe >/dev/null 2>&1 || { echo "ffprobe not found in PATH" >&2; exit 1; }

OUT_DIR="$(dirname "$OUTPUT")"
mkdir -p "$OUT_DIR"
if [[ -z "$SHEET" ]]; then
  SHEET="$OUT_DIR/matte_review.jpg"
else
  mkdir -p "$(dirname "$SHEET")"
fi

# Probe input dimensions and duration
PROBE_LINE="$(ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height,avg_frame_rate -show_entries format=duration \
  -of default=noprint_wrappers=1:nokey=1 "$INPUT" | tr '\n' ' ')"
read -r WIDTH HEIGHT FPS_RAW DUR <<< "$PROBE_LINE"
WIDTH="${WIDTH:-900}"
HEIGHT="${HEIGHT:-1600}"
DUR="${DUR:-10}"
FPS="30"
if [[ -n "${FPS_RAW:-}" && "$FPS_RAW" != "0/0" ]]; then
  FPS="$(python3 -c "from fractions import Fraction; f=Fraction('$FPS_RAW'); print(int(round(float(f))) if f>0 else 30)")"
fi

echo "Generating Apple Vision ProRes 4444 matte (${WIDTH}x${HEIGHT} @ ${FPS}fps) -> $OUTPUT"
swift "$MATTE_SWIFT" "$INPUT" | \
  ffmpeg -y -v error -i "$INPUT" -f image2pipe -framerate "$FPS" -c:v pgm -i - \
    -filter_complex "[1:v]scale=${WIDTH}:${HEIGHT},format=gray[m];[0:v][m]alphamerge,format=yuva444p10le[v]" \
    -map "[v]" -an -c:v prores_ks -profile:v 4 -r "$FPS" "$OUTPUT"

test -s "$OUTPUT"

# Render 4x3 (12-frame) QA contact sheet composited over theme blueprint background
SAMPLE_FPS="$(python3 -c "d=max(0.4, float('$DUR')); print(f'{12.0/d:.6f}')")"
echo "Rendering 4x3 matte QA sheet over ${THEME} (${BG_HEX}) -> $SHEET"
ffmpeg -y -v error -i "$OUTPUT" \
  -filter_complex "color=c=${BG_HEX}:s=${WIDTH}x${HEIGHT}[bg];[bg][0:v]overlay=0:0:shortest=1:format=auto,fps=${SAMPLE_FPS},scale=300:-2,tile=4x3:padding=8:margin=8:color=0x0D99FF[sheet]" \
  -map "[sheet]" -frames:v 1 -q:v 2 "$SHEET"

test -s "$SHEET"
echo "Done: matte=$OUTPUT | QA sheet=$SHEET (inspect curls, glasses, hands, mic before rendering)"
