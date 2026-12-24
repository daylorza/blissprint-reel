---
name: blissprint-reel
description: >-
  Create crisp vertical (9:16) tech & AI explainer reels in the Blissprint
  Blueprint style: Light (#F5F5F5) or Full Dark (#0C1017) technical blueprint
  grid, single-hex automatic brand accent re-theming, Figma selection boxes
  with corner handles, rotoscoped presenter PIP / raw-camera box / faceless
  voiceover mode, tight (20–30s) or deep (45–60s) pacing presets, spotlight-zoom
  proof cards, muted 30fps B-roll screen recordings, declarative storyboard.json
  authoring, kinetic pill captions, zero-asset procedural UI SFX, warm ducked
  audio mixing, and a universal 4-second end card for TikTok, X, Threads, and
  Reels. Use whenever the user asks to make, edit, revise, or style a vertical
  blueprint explainer video with blissprint-reel.
---

# Blissprint Reel (`blissprint-reel`)

Evidence-first **vertical (1080×1920, 30 fps)** blueprint explainer reels built 100% locally with **HTML/CSS + GSAP + HyperFrames + FFmpeg + Whisper**. Zero paid APIs, zero external Python packages, zero cloud uploads.

## Core Principles

1. **1.0x real voice only:** Never speed up, pitch-shift, or synthesize the speaker's voice. Cut dead pauses, fillers, and doubled words at measured 30 fps RMS dips. Visual-only speedup is allowed on muted B-roll screen recordings only.
2. **Real evidence only:** Use real screenshots, screen recordings, logos, and verified numbers. Never fabricate UI results or disguise a diagram as a screen recording. Dim or crop private details.
3. **Visual momentum every 2–4 seconds:** Alternate split-screen and full-canvas proof/diagram/B-roll beats, ending with a pattern-interrupt (`fullcam` for talking-head or `takeaway` for faceless) and a universal 4.0s end card.
4. **Warm, non-hot audio:** Auto-center left-only wireless mics, keep vocals warm (`~-20 LUFS`, peaks `<= -3.0 dBTP`), duck background music (`+10–12 dB` vocal lead, swelling into the 4s end card), and place subtle procedural UI SFX only on major scene transitions.
5. **Version every export, verify the actual MP4:** Never overwrite originals or prior versions. Lint before rendering, inspect snapshots, and pass `scripts/verify.py` before handoff. Never publish or upload without explicit permission.

## Quick Options

| Lever | Values | Default |
|---|---|---|
| **Theme** (`--theme`) | `light` (`#F5F5F5`) \| `dark` (`#0C1017`) | `light` |
| **Accent** (`--accent`) | Any single hex (auto-derives RGB, dark, soft, bright, glow, contrast ink) | `#0D99FF` |
| **Mode** (`--mode`) | `cutout` (macOS Vision alpha) \| `raw-pip` (rounded box) \| `faceless` (voiceover-only) | inferred |
| **Preset** (`--preset`) | `tight` (20–30s, cap 30s) \| `deep` (45–60s, cap 60s) | `tight` |

## Required Reading

Resolve all references and scripts relative to this skill directory (`<SKILL>`). Check workspace `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` for user defaults (handle, theme, accent, music).
1. [Visual system](references/visual-system.md) — Light & Dark tokens, 1-hex derivation, `faceless` geometry, `prep_assets.py spotlight` math.
2. [Story beats](references/story-beats.md) — `tight` (20–30s) & `deep` (45–60s) arcs, faceless beats, B-roll rules, all 11 shot components.
3. [Audio & SFX mix](references/audio-mix.md) — `analyze_cuts.py`, `cut_and_audit.py --audio-only`, procedural SFX, `remux_audio.py`, delivery gates.
4. [Storyboard schema](references/storyboard-schema.md) — Fast-track v1 `storyboard.json` spec & complete example.
5. [Archetypes](references/archetypes.md) — Copy-paste HTML/CSS/GSAP snippets when editing `index.html` directly.

## End-to-End Workflow

### Step 1: Check Tools & Analyze Source Audio
Run `bash <SKILL>/scripts/doctor.sh` once per machine. Then run `analyze_cuts.py` to detect left-only wireless mics, measure 30 fps frame RMS dips, flag dead pauses / fillers / doubled words, and generate `cuts_draft.json`:
```bash
python3 <SKILL>/scripts/analyze_cuts.py --source raw.mp4 --out work/
```

### Step 2: Assemble 1.0x Radio Cut & Audit Every Splice Seam
Trim `work/cuts_draft.json` into `work/cuts.json` (half-open 30 fps `[start_f, end_f)` on `< -40 dB` dips). Assemble and verify every splice seam before mixing:
```bash
# Talking-head (add --audio-only for faceless voiceover WAV/MP3/M4A):
python3 <SKILL>/scripts/cut_and_audit.py --source raw.mp4 --cuts work/cuts.json --out work/ --preset tight --end-card-sec 4.0
python3 <SKILL>/scripts/analyze_cuts.py --audit-joins work/cuts_resolved.json --assembled-wav work/voice_raw.wav --out work/
```
Inspect `work/joins_audit.json` and `work/voice_words.json` to confirm zero clipped or doubled words.

### Step 3: Prep Visual Assets & Optional macOS Cutout Matte
- **Optimize screenshots (`< 2 MB`):** `python3 <SKILL>/scripts/prep_assets.py image raw.png --out work/proof.jpg`
- **Compute spotlight math:** `python3 <SKILL>/scripts/prep_assets.py spotlight work/proof.jpg --box x,y,w,h --unit px --scale 2.2`
- **Normalize B-roll (muted 30fps CFR, optional visual speedup):** `python3 <SKILL>/scripts/prep_assets.py broll rec.mov --out work/broll.mp4 --speed 1.5 --fit contain`
- **Optional macOS cutout + 4×3 QA sheet** (skip for `--mode raw-pip` or `--mode faceless`):
  ```bash
  bash <SKILL>/scripts/make_matte.sh work/take_900x1600.mp4 work/cutout.mov --theme light
  ```
  Inspect `work/matte_review.jpg` (hair, glasses, hands, mic); fall back to `--mode raw-pip` if defective.

### Step 4: Mix Warm Vocals, Ducked Music & Procedural UI SFX
Author `work/storyboard.json` first if using `--auto-sfx-from`, or supply `--sfx-json` (each cue takes `sound: click|pop|whoosh|chime` or custom `path`):
```bash
python3 <SKILL>/scripts/mix_audio.py --voice work/voice_raw.wav --total-frames <N> --out work/mix.wav \
  [--music track.mp3 --music-start 0] [--auto-sfx-from work/storyboard.json]
```

### Step 5: Scaffold, Author Beats, Lint, Snapshot QA & Render
- **Fast-Track (`storyboard.json`):**
  ```bash
  python3 <SKILL>/scripts/scaffold.py out/hf-<slug>-v01 --voice work/mix.wav \
    [--camera work/camera_cut_1080.mp4 --presenter work/cutout.mov] \
    --theme light --accent "#0D99FF" --mode cutout --preset tight --handle your_handle \
    --storyboard work/storyboard.json
  ```
  If `storyboard.json` omits `captions`, generate them automatically from Whisper:
  ```bash
  python3 <SKILL>/scripts/gen_captions.py --words work/voice_words.json --storyboard work/storyboard.json --out out/hf-<slug>-v01/captions.js
  ```
- **Manual HTML/CSS Path:** Omit `--storyboard`, generate `captions.js` via `gen_captions.py`, and copy beats from [references/archetypes.md](references/archetypes.md).
- **Pre-render QA (always run before rendering):**
  1. `python3 <SKILL>/scripts/lint_project.py out/hf-<slug>-v01 --cuts-resolved work/cuts_resolved.json --preset tight`
  2. Run `hyperframes lint` and `hyperframes snapshot --at ... --no-end --describe false` across every beat; inspect PNGs for overlap, contrast, and spotlight alignment.
- **Render:** Use `bash <SKILL>/scripts/render.sh --fast-preview out/hf-<slug>-v01` for quick iteration, then warn the user (~2–4 min) and run `bash <SKILL>/scripts/render.sh out/hf-<slug>-v01`.
- **Audio-only revisions (approved picture):** Never re-render; remux losslessly into a fresh version:
  ```bash
  python3 <SKILL>/scripts/remux_audio.py --prev-video out/<slug>-v01.mp4 --mix work/mix_v02.wav --out out/<slug>-v02.mp4 \
    --prev-project out/hf-<slug>-v01 --new-project out/hf-<slug>-v02
  ```

### Step 6: Delivery Gate (Always Verify the Final MP4)
```bash
python3 <SKILL>/scripts/verify.py out/<slug>-v01.mp4 --preset tight --frames <N> --mix work/mix.wav --expected-words work/voice_words.json
```
Hard-fails on bad resolution/fps/cap/frames/decode, hot audio (`TP > -2.0 dBTP` or `LUFS > -15.5`), or sync drift (`> 17 ms`). Inspect the generated `<slug>-v01_verify/review.jpg`, `frame_first.png`, `frame_last.png`, and `verify_transcript.json`. If audio wasn't auditioned by ear, state that clearly and ask the user for a quick listen before publishing.
