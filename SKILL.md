---
name: blissprint-reel
description: >-
  Create tight 20–30 second vertical (9:16) tech & AI explainer reels in the
  Blissprint Blueprint style: light technical blueprint grid (#F5F5F5),
  Figma-style accent blue (#0D99FF) selection boxes with corner handles,
  rotoscoped presenter PIP (or clean raw-camera fallback), spotlight-zoom proof
  cards, dark typing prompt windows, kinetic pill captions, warm non-hot vocal
  mixing with sidechain-ducked background music, and a universal 4-second end
  card for TikTok, X, Threads, and Reels. Use whenever the user asks to make,
  edit, revise, or style a short-form blueprint explainer video with
  blissprint-reel.
---

# Blissprint Reel (`blissprint-reel`)

Fast, tight, evidence-first **20–30 second vertical (1080×1920, 30 fps)** explainer reels built locally with **HTML/CSS + GSAP + HyperFrames + FFmpeg + Whisper**. Works across any LLM or coding agent with zero paid APIs and zero cloud uploads.

## Core Principles

1. **One tight story, 1.0x real voice:** Never speed up, pitch-shift, or synthesize the speaker's voice. Cut filler, false starts, doubled words, and dead pauses cleanly at measured quiet dips.
2. **Real evidence only:** Use the speaker's real screenshots, logos, and product assets. Never fabricate UI results or present an illustrative diagram as a screen recording. Dim or crop private details (emails, keys, handles) when showing real screenshots.
3. **Visual momentum every 2–3 seconds:** Alternate between split-screen (floating card top + kinetic captions middle + rotoscoped presenter PIP bottom) and full-canvas centered proof/feature cards, ending with a pattern-interrupt hard cut to full-frame presenter and a universal 4-second end card.
4. **Warm, balanced audio (never hot):** Check stereo channels first (many wireless mics record voice on the left channel only). Keep vocals warm and smooth (`~-20 LUFS`, peaks `<= -3.5 dBTP`) with sidechain-ducked background music (`+10–12 dB` vocal lead under speech, swelling cleanly into the 4s end card).
5. **Version every export, verify the actual MP4:** Never overwrite camera originals or prior renders. Inspect beat snapshots before rendering and verify the final MP4 with `scripts/verify.py`, Whisper re-transcription, sync check, and a visual contact sheet. Never publish or upload without explicit permission.

## Required Reading (In Order)

Before editing or rendering, read these three reference files bundled with this skill:
1. [Visual system](references/visual-system.md) — blueprint grid, `#0D99FF` palette, Figma handles, PIP geometry, caption safe zones, spotlight zoom math, universal end card.
2. [Story beats](references/story-beats.md) — 20–30s tight pacing and the 10 reusable shot archetypes.
3. [Audio & music mix](references/audio-mix.md) — wireless mic centering, RMS dip cutting, warm non-hot vocal chain, and sidechain-ducked music bed.

Resolve all skill assets, templates, and scripts relative to this skill directory — never assume the working directory contains them. Check the user's workspace `AGENTS.md` / `GEMINI.md` / `CLAUDE.md` for project-specific defaults (such as their preferred handle, accent color, or default music track).

## End-to-End Workflow

### Step 1: Check Tools & Inspect Source
Run `bash <SKILL>/scripts/doctor.sh` once per machine. Probe the source video with `ffprobe` and check L/R audio channels (`astats`) to detect left-only wireless mic recordings. Transcribe the source voice track with local Whisper `medium.en` (`-ng` on Apple Silicon if GPU init fails).

### Step 2: Build a Tight 1.0x Radio Cut (No Pauses, No Doubled Words)
Select only the sharpest spoken beats (typically **18–25s spoken** + **4.0s end card** = **22–29s total**, strictly `<= 30s`).
Measure 30fps frame-resolution RMS dips around every splice edge and remove internal dead pauses (`>= 200ms`) and doubled filler words without clipping consonants.
Use `python3 <SKILL>/scripts/cut_and_audit.py` with a JSON cut spec (half-open 30fps `[start_frame, end_frame)` ranges) to generate:
- `camera_cut_1080.mp4` (`-g 30 -keyint_min 30` keyframes, padded with 4s tail for end card)
- `take_900x1600.mp4` (prepared clip for optional macOS Vision matte)
- `voice_raw.wav` (centered 48 kHz stereo)
- `cuts.tsv` and word-level Whisper audit (`voice_words.json`)

Verify every splice in the Whisper audit before moving on.

### Step 3: Mix Warm Vocals + Sidechain-Ducked Music
Run `python3 <SKILL>/scripts/mix_audio.py`:
- Keeps vocals warm and relaxed (`~-20 LUFS`, `-4 dBTP` headroom — taming close-mic 3.5–7 kHz sharpness without upward `loudnorm` squashing).
- Ducks the optional background music track cleanly under speech (`+10–12 dB` vocal lead), lets it breathe in short dips, swells smoothly (`+12–14 dB`) into the 4.0s end card, and fades out over the final 1.1s.
- Supports optional subtle UI clicks on major scene transitions only (never on every caption).

### Step 4: Optional Rotoscoped Presenter Cutout (macOS)
On macOS, generate the transparent 900×1600 ProRes 4444 presenter cutout with Apple Vision (`templates/matte.swift`) and visually inspect a multi-frame contact sheet over `#F5F5F5` (checking curls, glasses, hands, mic, and clothing):

```bash
swift "<SKILL>/templates/matte.swift" take_900x1600.mp4 | \
  ffmpeg -y -v error -i take_900x1600.mp4 -f image2pipe -framerate 30 -c:v pgm -i - \
  -filter_complex '[1:v]scale=900:1600,format=gray[m];[0:v][m]alphamerge,format=yuva444p10le[v]' \
  -map '[v]' -an -c:v prores_ks -profile:v 4 -r 30 cutout.mov
```

On Linux/Windows, or if the matte has defects, fall back cleanly to the raw camera footage inside the rounded `#0D99FF` bordered PIP box (`--raw-pip` mode in `scaffold.py`).

### Step 5: Scaffold, Author Beats, Snapshot QA, Render
1. Run `python3 <SKILL>/scripts/scaffold.py <out>/hf-<slug>-v01 --presenter cutout.mov --camera camera_cut_1080.mp4 --voice mix.wav --cuts cuts.tsv`.
2. Replace placeholder media, copy, and frame cues in `index.html`, `window.css`, and `captions.js` using exact frame numbers from `voice_words.json`. Optimize large PNG screenshots to high-quality JPEG (`< 2 MB`) so HyperFrames inlines them cleanly.
3. Run `hyperframes lint` and `hyperframes snapshot --at ... --no-end --describe false` across every beat. Visually inspect every tile for spotlight alignment, hairline clearance, caption legibility, and zero overlap. Fix issues before rendering.
4. Warn the user that full renders typically take ~2–4 minutes, then run:
   ```bash
   bash "<SKILL>/scripts/render.sh" <out>/hf-<slug>-v01
   ```
   For audio-only revisions (`v02` → `v03`) when the picture is already approved, copy the project folder to a fresh version, update `mix.wav`, and remux losslessly (`-c:v copy -c:a aac -b:a 192k`) into `<slug>-v03.mp4`.

### Step 6: Delivery Gate (Always Verify the Final MP4)
Run `python3 <SKILL>/scripts/verify.py <out>/<slug>-v01.mp4 --cap 30 --frames <N> --mix mix.wav` to verify:
- Exact 1080×1920, 30 fps, H.264 + AAC, exact frame count, zero decode errors.
- Balanced stereo loudness & true peak headroom (never hot).
- `0.00 ms` audio sync offset across early, mid, and late windows.
- Final AAC Whisper re-transcription matches intended lines with zero clipped words or removed lines left behind.
- Visual contact sheet (`review.jpg`) + first/last frame + mouth-frame lip-sync check.

If audio wasn't auditioned by ear in the agent's environment, state that clearly in the handoff and ask the user for a quick listen before publishing.
