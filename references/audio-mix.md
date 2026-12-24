# Audio Editing, Procedural SFX & Music Mix Standards

## 1. Channel Audit First (Wireless Mic Gotcha)

Many iPhone + wireless lapel recordings place the voice exclusively on **Channel 1 (Left)** while Channel 2 (Right) is `-70` to `-100 dB` silence. Both `scripts/analyze_cuts.py` and `scripts/cut_and_audit.py` automatically run `ffmpeg -af astats` on the first 15 seconds:
- If `L > -45 dB` and `L - R > 25 dB`, they automatically center Channel 1 to stereo (`pan=stereo|c0=c0|c1=c0`).
- Pass `--force-left` to override detection explicitly; native stereo and mono recordings are preserved cleanly.

## 2. Automated RMS Dip Analysis & Draft Cuts (`analyze_cuts.py`)

Never trust ASR word timestamps alone (Whisper drifts `0.2–0.6s` and can hide doubled words like `"emails and [pause] and open up"`). Always inspect exact **30 fps per-frame RMS dBFS** (1,600 samples/frame at 48 kHz) first:

```bash
python3 <SKILL>/scripts/analyze_cuts.py \
  --source raw_take.mp4 \
  --out work/ \
  [--silence-db -40.0] [--min-pause-ms 200] [--pad-frames 1] \
  [--force-left] [--no-whisper] [--model <path>]
```

What it produces in `work/`:
- `analysis.json` — channel RMS audit, every 30 fps frame's dBFS, quiet dips (`< -40.0 dBFS`), dead pauses (`>= 200ms`), and (when Whisper `medium.en` runs with `-ng`) flagged **doubled words** and **common fillers** (`um`, `uh`, `uhm`, `erm`, `er`, `hmm`, `like`, `you know`).
- `cuts_draft.json` — ready-to-edit half-open 30 fps segment list `[{"start_f": ..., "end_f": ..., "purpose": "..."}]` with `--pad-frames` (default `1`, i.e., `33ms`) breath buffers preserved around cuts so consonants are never clipped.
- `source_words.json` — word-level Whisper transcript of the source take.

Edit `cuts_draft.json` into your final `cuts.json` by removing off-topic takes, restarts, fillers, and doubled words while keeping every splice edge inside a measured quiet dip (`< -40 dB`).

## 3. Tight 1.0x Assembly & Seam Join Audit (`cut_and_audit.py` + `--audit-joins`)

- **Always 1.0x original camera/voice speed.** Shorten by cutting dead air and restarts — never time-stretch or pitch-shift the speaker's voice.
- **Single 30 fps timebase:** Half-open ranges `[start_f, end_f)`. At 48 kHz, each 30 fps frame is **exactly 1,600 samples**. Video uses `trim=start_frame=sf:end_frame=ef`, audio uses `atrim=start_sample=sf*1600:end_sample=ef*1600`, with short `6ms` fade-in and `8ms` fade-out on quiet dips to prevent DC clicks.

```bash
# Talking-head (tight 20-30s or deep 45-60s):
python3 <SKILL>/scripts/cut_and_audit.py \
  --source raw_take.mp4 --cuts work/cuts.json --out work/ \
  --preset tight --end-card-sec 4.0

# Faceless / voiceover-only (accepts WAV/MP3/M4A/video, skips camera_cut_1080.mp4 & take_900x1600.mp4):
python3 <SKILL>/scripts/cut_and_audit.py \
  --source voiceover.wav --cuts work/cuts.json --out work/ \
  --audio-only --preset deep --end-card-sec 4.0
```

Outputs:
- `voice_raw.wav` (48 kHz stereo PCM)
- `cuts.tsv` and `cuts_resolved.json` (contains `fps`, `preset`, `audio_only`, `voice_frames`, `end_card_frames`, `total_frames`, `duration_s`, `segments[]`)
- `voice_words.json` (word-level Whisper audit of the assembled voice)
- Talking-head mode also writes `camera_cut_1080.mp4` (`-g 30 -keyint_min 30`, padded with `--end-card-sec` tail) and `take_900x1600.mp4` (for optional macOS matte).
- `--preset tight` warns if total duration `> 30.0s`; `--preset deep` warns if `> 60.0s`.

**Audit every splice seam before mixing:**

```bash
python3 <SKILL>/scripts/analyze_cuts.py \
  --audit-joins work/cuts_resolved.json \
  --assembled-wav work/voice_raw.wav \
  --out work/
```

This extracts `±1.0s` windows around every splice seam (`work/joins/seam_XX.wav`), runs Whisper on each seam, checks frame RMS immediately before/after the cut, and writes `work/joins_audit.json` flagging `hot_seam_no_quiet_dip`, `doubled_word`, or `possible_clipped_word`. Fix any flagged splice in `cuts.json` and re-run `cut_and_audit.py`.

## 4. Warm, Non-Hot Vocal Chain (`mix_audio.py`)

Close-mic'd smartphone/lavalier recordings often arrive already loud (`-17` to `-18 LUFS`, peaks near `-1 dBTP`). Pushing them upward with two-pass `loudnorm` makes voices sound harsh, compressed, and "hot."

`scripts/mix_audio.py` uses a **warm, relaxed vocal chain** with generous headroom:
- `highpass=f=70` — removes handling rumble without thinning warmth.
- `equalizer=f=3500:t=q:w=1.6:g=-2.0` + `treble=g=-1.5:f=7000` — smooths close-mic upper-mid harshness and sibilance while keeping the speaker 100% natural.
- `acompressor=threshold=-16dB:ratio=2.2:attack=10:release=140:makeup=1` — catches plosive spikes softly with unity makeup gain (zero pumping).
- `volume=-3.5dB` (customizable via `--voice-gain-db`; raise by `+1.5` to `+2.5 dB` if source is quieter than `-21 LUFS`) — places vocal RMS comfortably around **`-25` to `-26.5 dBFS`** with peaks around **`-4.0` to `-5.0 dBTP`**.

## 5. Sidechain-Ducked Background Music & End-Card Swell

When `--music <track>` is supplied to `mix_audio.py`:
1. Trims from `--music-start` (default `0.0s`) to exact `total_frames / 30.0`, resampled to `48 kHz` stereo.
2. Applies `highpass=f=40,equalizer=f=1300:t=q:w=1.2:g=-3.0` (carves a subtle vocal pocket) and `dynaudnorm=f=400:g=25:p=0.55:m=4.0` (keeps quiet intros audible from second 0 without later beat drops overpowering speech).
3. Applies `--music-vol` (default `0.50`), `0.35s` fade-in, and `--fade-out` (default `1.1s`) fade-out at the end.
4. Drives `sidechaincompress=threshold=0.022:ratio=3.0:attack=22:release=340:makeup=1.0:knee=4` directly from the processed vocal stem:
   - **Under speech:** Music sits `~-35` to `-37 dBFS` (**`+10` to `+12 dB` vocal lead**).
   - **In pauses & 4s End Card:** Sidechain releases smoothly over `340ms`, swelling music **`+12` to `+14 dB`** into the end card (`~-23 dBFS`), then fading out cleanly over the final `1.1s`.
5. **Final safety ceiling:** Transparent limiter (`alimiter=limit=-2.5dB:attack=5:release=60`) and exact sample trim (`total_frames * 1600` samples). Target final mix: **`-18.5` to `-20.5 LUFS`**, True Peak **`<= -3.0 dBTP`**.

## 6. Zero-Asset Procedural UI SFX (`gen_sfx.py` & `mix_audio.py`)

Place subtle UI SFX **only on major visual scene transitions** (never on every caption). `scripts/gen_sfx.py` synthesizes 4 warm, tactile 48 kHz stereo WAVs using pure Python stdlib (zero downloaded assets):

| Sound | Duration | Character | Default Storyboard Beat Mapping |
|---|---|---|---|
| `click` | `~45ms` | Crisp wooden/mechanical UI click | `workspace`, `connector`, `prompt`, `checklist` |
| `pop` | `~85ms` | Warm organic upward-gliding card/pill pop | `hero`, `reaction` |
| `whoosh` | `~165ms` | Silky airy stereo card-slide sweep | `spotlight`, `broll`, `fullcam` |
| `chime` | `~175ms` | Warm muted two-note marimba/glass accent | `metrics_receipt`, `takeaway`, `endcard` |

Three ways to use procedural SFX:
1. **Automatic from storyboard (recommended):** Pass `--auto-sfx-from storyboard.json` to `mix_audio.py` (reads `sfx.enabled` / `sfx.volume` — default `0.11` — and optional per-beat `sfx` overrides; frame `0` opening skips SFX unless explicitly set on beat 0):
   ```bash
   python3 <SKILL>/scripts/mix_audio.py \
     --voice work/voice_raw.wav --total-frames 780 --out work/mix.wav \
     --music track.mp3 --auto-sfx-from work/storyboard.json
   ```
2. **Explicit JSON cue list (`--sfx-json`):** Each cue accepts **either** a custom `"path"` **or** a procedural `"sound"` (`click|pop|whoosh|chime`, auto-synthesized on demand):
   ```json
   [
     {"frame": 90, "sound": "pop", "volume": 0.11},
     {"frame": 270, "sound": "click", "volume": 0.10},
     {"frame": 660, "sound": "chime", "volume": 0.12}
   ]
   ```
3. **Standalone pack generation:** `python3 <SKILL>/scripts/gen_sfx.py --out work/sfx [--sounds click,pop,whoosh,chime]`.

## 7. Versioned Lossless Audio-Only Revisions (`remux_audio.py`)

When the picture is already approved and only vocal gain, music balance, or SFX changes, **never re-render HyperFrames from scratch**. Mix a fresh `mix_v02.wav` and remux losslessly:

```bash
python3 <SKILL>/scripts/remux_audio.py \
  --prev-video out/demo-v01.mp4 \
  --mix work/mix_v02.wav \
  --out out/demo-v02.mp4 \
  --prev-project out/hf-demo-v01 \
  --new-project out/hf-demo-v02
```

- Refuses to overwrite existing MP4s or project folders.
- Validates that `mix.wav` matches the video duration within 1 frame.
- Copies the project folder (if `--prev-project`/`--new-project` are supplied) and updates its `mix.wav`.
- Remuxes with `-map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2 -movflags +faststart`.
- Always re-run `scripts/verify.py` on the newly remuxed MP4.

## 8. Hard Delivery Gate Limits (`verify.py`)

`scripts/verify.py` enforces hard non-zero exit failures on audio quality and A/V sync:
- **True Peak:** `<= -2.0 dBTP` (`--max-tp -2.0`; target `<= -3.0 dBTP`)
- **Integrated Loudness:** `<= -15.5 LUFS` (`--max-lufs -15.5`; target `-18.5` to `-20.5 LUFS`)
- **Audio Sync Drift:** `<= 17.0 ms` (`--max-sync-ms 17.0`, i.e., `<= 0.5 frame` across early, mid, and late windows when `--mix` is provided; target `0.00 ms`)
- **Stream alignment:** Video/audio start times and durations match within `<= 1/30s`.
