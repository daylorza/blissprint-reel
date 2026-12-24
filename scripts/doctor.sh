#!/usr/bin/env bash
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ok=0

check_bin() {
  local name="$1" hint="$2"
  if command -v "$name" >/dev/null 2>&1; then
    printf "  [OK]   %-18s %s\n" "$name" "$(command -v "$name")"
  else
    printf "  [MISS] %-18s (%s)\n" "$name" "$hint"
    ok=1
  fi
}

echo "Blissprint Reel — Local Tool Check"
check_bin ffmpeg "brew install ffmpeg"
check_bin ffprobe "included with ffmpeg"
check_bin python3 "brew install python3"
check_bin node "brew install node"
check_bin whisper-cli "brew install whisper-cpp"

# Python version check (>= 3.9)
if command -v python3 >/dev/null 2>&1; then
  PY_VER="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")')"
  PY_OK="$(python3 -c 'import sys; print(1 if sys.version_info >= (3, 9) else 0)')"
  if [[ "$PY_OK" -eq 1 ]]; then
    printf "  [OK]   %-18s Python %s (>= 3.9)\n" "python version" "$PY_VER"
  else
    printf "  [MISS] %-18s Python %s (requires >= 3.9)\n" "python version" "$PY_VER"
    ok=1
  fi
fi

# FFmpeg encoders & filters
if command -v ffmpeg >/dev/null 2>&1; then
  if ffmpeg -hide_banner -encoders 2>/dev/null | grep -qE '[[:space:]]libx264[[:space:]]'; then
    printf "  [OK]   %-18s libx264 encoder available\n" "ffmpeg libx264"
  else
    printf "  [MISS] %-18s libx264 encoder missing (reinstall ffmpeg with x264)\n" "ffmpeg libx264"
    ok=1
  fi

  FF_FILTERS="$(ffmpeg -hide_banner -filters 2>/dev/null || true)"
  for flt in sidechaincompress loudnorm; do
    if printf "%s\n" "$FF_FILTERS" | grep -qE "[[:space:]]${flt}[[:space:]]"; then
      printf "  [OK]   %-18s %s filter available\n" "ffmpeg $flt" "$flt"
    else
      printf "  [MISS] %-18s %s filter missing\n" "ffmpeg $flt" "$flt"
      ok=1
    fi
  done
fi

# HyperFrames (env HF, PATH, or npx cache)
HF_BIN="${HF:-$(command -v hyperframes || true)}"
if [[ -z "$HF_BIN" ]]; then
  for bin in "$HOME"/.npm/_npx/*/node_modules/.bin/hyperframes; do
    if [[ -x "$bin" ]]; then HF_BIN="$bin"; break; fi
  done
fi
if [[ -n "$HF_BIN" ]]; then
  printf "  [OK]   %-18s %s\n" "hyperframes" "$HF_BIN"
else
  printf "  [MISS] %-18s (install via: npx hyperframes@latest --version)\n" "hyperframes"
  ok=1
fi

# Whisper medium.en model
MODEL="${WHISPER_MODEL:-$HOME/.cache/hyperframes/whisper/models/ggml-medium.en.bin}"
if [[ -f "$MODEL" ]]; then
  printf "  [OK]   %-18s %s\n" "whisper model" "$MODEL"
else
  printf "  [MISS] %-18s (set WHISPER_MODEL or download ggml-medium.en.bin)\n" "whisper model"
  ok=1
fi

# Optional macOS Vision matte support
if [[ "$(uname -s)" == "Darwin" ]] && command -v swift >/dev/null 2>&1; then
  printf "  [OK]   %-18s %s (macOS rotoscoped PIP enabled)\n" "swift" "$(command -v swift)"
else
  printf "  [INFO] %-18s not available (use --mode raw-pip rounded camera box fallback)\n" "swift matte"
fi

# Shell script executability check
NON_EXEC=()
for sh_file in "$SCRIPT_DIR"/*.sh; do
  [[ -e "$sh_file" ]] || continue
  if [[ ! -x "$sh_file" ]]; then
    NON_EXEC+=("$(basename "$sh_file")")
  fi
done
if [[ ${#NON_EXEC[@]} -eq 0 ]]; then
  printf "  [OK]   %-18s all scripts/*.sh executable\n" "script perms"
else
  printf "  [MISS] %-18s not executable: %s (run: chmod +x %s/*.sh)\n" "script perms" "${NON_EXEC[*]}" "$SCRIPT_DIR"
  ok=1
fi

exit "$ok"
