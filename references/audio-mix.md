# Audio Editing & Music Mix Standards

## 1. Channel Audit First (Wireless Mic Gotcha)

Many iPhone + wireless lapel recordings place the voice exclusively on **Channel 1 (Left)** while Channel 2 (Right) is `-70` to `-100 dB` silence. Always probe first with `ffmpeg -af astats`.
- If one channel is silent, center the active channel with `pan=stereo|c0=c0|c1=c0`.
- Never discard valid stereo recordings.

## 2. Tight 1.0x Voice Cutting (Zero Pauses, Zero Doubled Words)

- **Always 1.0x original camera speed.** Shorten by cutting dead air, restarts, and redundant clauses — never time-stretch or pitch-shift.
- **Single timebase:** Use half-open 30 fps frame ranges `[start_frame, end_frame)`. At 48 kHz, each 30 fps frame is **exactly 1,600 samples**. Trim video with `trim=start_frame=sf:end_frame=ef` and audio with `atrim=start_sample=sf*1600:end_sample=ef*1600`, plus short `6–8ms` edge fades on quiet dips to avoid DC clicks.
- **Inspect 33ms (1-frame) RMS before every cut:** Never trust ASR word timestamps alone (Whisper drifts 0.2–0.6s and can hide doubled words like `"emails and [pause] and open up"`). Cut inside real dips (`< -40 dB`), leaving 1–2 frames (`33–67ms`) of natural breath at phrase joins so consonants are never clipped.
- **Audit every splice with local Whisper `medium.en` (`-ng`)** on both isolated join windows and the full assembled cut before mixing or rendering.

## 3. Warm, Non-Hot Vocal Chain (Avoid Loudnorm Squashing!)

Close-mic'd smartphone/lavalier recordings often arrive already loud (`-17` to `-18 LUFS`, peaks near `-1 dBTP`). Pushing them upward with two-pass `loudnorm` at `-14.5 LUFS` makes voices sound harsh, compressed, and "hot."

Instead, use a **warm, relaxed vocal chain** with generous headroom:
- `highpass=f=70` — remove handling rumble without thinning vocal warmth.
- `equalizer=f=3500:t=q:w=1.6:g=-2.0` + `treble=g=-1.5:f=7000` — gently smooth wireless-mic upper-mid harshness/sibilance while keeping the speaker 100% natural and recognizable.
- `acompressor=threshold=-16dB:ratio=2.2:attack=10:release=140:makeup=1` — softly catch close-mic plosive spikes (`makeup=1` = unity gain, no upward pumping).
- `volume=-3.5dB` (adjust ±1.5 dB if source is quieter than `-21 LUFS`) — places vocal RMS comfortably around **`-25` to `-26.5 dBFS`** with peaks around **`-4.0` to `-5.0 dBTP`**.

## 4. Sidechain-Ducked Background Music & End-Card Swell

When a music track is supplied:
1. Trim from the requested start (default `0.0s`) to the exact total duration (`total_frames / 30.0`), resampled to `48 kHz` stereo.
2. Apply gentle leveling (`dynaudnorm=f=400:g=25:p=0.55:m=4.0`) so quiet song intros stay clearly audible from second 0 without later beat drops overpowering the voice.
3. Carve a subtle vocal pocket (`highpass=f=40,equalizer=f=1300:t=q:w=1.2:g=-3.0`).
4. Drive `sidechaincompress` directly from the processed vocal stem (`threshold=0.022:ratio=3.0:attack=22:release=340:makeup=1.0:knee=4`):
   - **Under speech:** Music sits ~`-35` to `-37 dBFS` (**`+10` to `+12 dB` vocal lead** — warm, audible, cozy background bed that never competes with speech).
   - **In pauses & 4s End Card:** Sidechain smoothly releases over `340ms`, swelling the music **`+12` to `+14 dB`** into the end card (`~-23 dBFS`), then fading out cleanly over the last `1.1s` (`afade=t=out`).
5. **Restrained beat clicks (optional):** Place subtle UI clicks/swishes ONLY on major visual scene transitions (`volume=0.09–0.14`), never on captions.
6. **Final safety ceiling:** Use a transparent safety limiter (`alimiter=limit=-2.5dB:attack=5:release=60`) and exact sample trim (`aresample=48000,apad,atrim=start_sample=0:end_sample=total_frames*1600`). Target final integrated mix around **`-18.5` to `-20.5 LUFS`**, true peak **`<= -3.0 dBTP`**.

## 5. Audio-Only Revisions

When visuals are already approved and only audio balance changes, never re-render the video from scratch: create a fresh versioned project folder with the updated `mix.wav` and remux losslessly (`ffmpeg -i prev.mp4 -i new_mix.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2 -movflags +faststart next.mp4`), then re-run `verify.py`.
