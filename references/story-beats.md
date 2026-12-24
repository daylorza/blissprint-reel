# Story Structure, Pacing Presets & Shot Archetypes

Blissprint Reel supports two duration presets (`tight` and `deep`) and three presenter modes (`cutout`, `raw-pip`, `faceless`). Always preserve **1.0x real voice speed** — tighten by removing dead pauses, false starts, and redundant clauses, never by speeding up speech.

## Pacing Presets

| Preset | Total Target | Hard Cap (`verify.py`) | Spoken Window | End Card | Best For |
|---|---|---|---|---|---|
| **`tight`** *(default)* | **20–30s** | **30.0s** | 18–25s | 4.0s (120f) | Punchy product hooks, single-workflow demos, metrics proof reels |
| **`deep`** | **45–60s** | **60.0s** | 41–55s | 4.0s (120f) | Multi-step technical walkthroughs, tool comparisons, B-roll tutorials |

Never pad a tight 24s story to hit 30s, and never stretch a 42s deep story to hit 60s. End cleanly once the takeaway lands.

## Narrative Arc: `tight` Preset (20–30s)

Visual rhythm: change layout or card beat every **2–3 seconds** (60–90 frames).

| Window | Job | Talking-Head Layout | Faceless Layout | Spoken Rule |
|---|---|---|---|---|
| `0–3s` | **Hook** | Split screen (`hero` + PIP) | Tall centered `hero` | Instant outcome + tool name up front. Zero self-intro. |
| `3–7s` | **Proof** | Centered `spotlight` zoom | Tall centered `spotlight` | One real checked number or receipt isolated in a dark vignette spotlight. |
| `7–11s` | **How it connects** | Split `workspace` → Centered `connector` | Tall centered `workspace` / `connector` | Plain-English explanation of how the tool plugs in. |
| `11–16s` | **The Action / Prompt** | Split `prompt` + PIP (or `broll`) | Tall centered `prompt` or `broll` | Exact instruction typed deterministically with scope/filter chips, or real screen recording. |
| `16–19s` | **Payoff / Speed** | Centered `reaction` → Centered `metrics_receipt` | Tall centered `metrics_receipt` | Authentic reaction + real elapsed time / outcome paired with real proof. |
| `19–22s` | **Takeaway / Close** | Split `checklist` → **Hard cut to `fullcam`** | Tall centered `checklist` → Bold **`takeaway`** card | Why this workflow wins — visual pattern-interrupt before the end card. |
| `Last 4.0s` | **Universal End Card** | Centered `endcard` (no speech) | Centered `endcard` (no speech) | `Follow for more` · handle pill · `Thanks for watching` while ducked music swells and fades out. |

## Narrative Arc: `deep` Preset (45–60s)

Visual rhythm: change card or sub-beat every **3–4 seconds** (90–120 frames) across 8–12 beats, mixing static proof cards with real `broll` screen recordings so longer stories stay crisp and kinetic.

| Window | Job | Recommended Archetypes | Editorial Goal |
|---|---|---|---|
| `0–4s` | **Hook + Stakes** | `hero` | Concrete result + why the old way wastes time. |
| `4–11s` | **Real Proof / Baseline** | `spotlight` | Zoom directly into the real before/after metric or receipt. |
| `11–18s` | **Architecture / Setup** | `workspace` → `connector` | Show how the pieces connect with an honest diagram (never fake UI). |
| `18–32s` | **Live Execution (2–3 beats)** | `prompt` → `broll` (1–2 clips) | Show the exact prompt/command, then cut to real muted screen recording B-roll showing it run. |
| `32–42s` | **Verified Outcome** | `reaction` → `metrics_receipt` | Pair elapsed time + measurable outcome with cropped real proof. |
| `42–51s` | **Key Takeaways + Close** | `checklist` → `fullcam` (talking-head) or `takeaway` (faceless) | 3–4 crisp takeaways, then pattern-interrupt to human face or bold typography takeaway card. |
| `Last 4.0s` | **Universal End Card** | `endcard` | Universal handle CTA + music swell and 1.1s fade-out. |

## Faceless / Voiceover Mode Beats (`--mode faceless`)

When cutting a voiceover-only reel (no camera presenter):
- Omit `#pip-layer` and `#fullcam-wrap` completely (`main.mode-faceless`).
- Every story card renders in the taller centered footprint (`952 × 972px`, `top: 276px`) with captions anchored cleanly in `.slot-below` (`top: 1326px`, safe above platform bottom UI).
- Use `broll` screen recordings, `spotlight` zooms, `prompt` windows, `connector` diagrams, and `metrics_receipt` cards to carry visual motion every 2–4 seconds.
- Replace the `#fullcam-wrap` closing pattern-interrupt with the bold **`takeaway`** (`#takeaway-wrap`) closing card right before the 4.0s `endcard`.

## Screen-Recording / B-Roll Card Rules (`broll` / `#s9`)

Real screen recordings make technical explainers dramatically more credible than static mocks. Follow these strict rules:
1. **Normalize with `prep_assets.py broll`:** Always transcode to exact **30 fps CFR** (`-r 30 -c:v libx264 -crf 16 -g 30 -keyint_min 30 -pix_fmt yuv420p -an`). Never drop raw variable-frame-rate (VFR) screen captures into HyperFrames.
2. **Always muted (`-an` + `muted playsinline`):** B-roll carries visual evidence only — never mix raw desktop audio or fan hum into the composition.
3. **Visual-only speedup is allowed; voice speedup is forbidden:** Use `--speed 1.5` or `--speed 2.0` on slow loading bars or scrolling B-roll (`setpts=PTS/<speed>`) to keep pacing brisk while the speaker's voice stays **100% 1.0x real speed**.
4. **Fit mode:** Default to `.fit-contain` (`--fit contain`) for app/terminal/code UI so edges and buttons never clip; use `.fit-cover` (`--fit cover`) only for edge-to-edge cinematic footage.
5. **Unique track indices:** Every `<video class="clip">` (including each B-roll clip) must have a distinct `data-track-index` and explicit `data-start` / `data-duration` matching its beat window.

## All 11 Shot Components (+ Universal End Card)

Every archetype is styled for both Light & Dark Blueprint themes and works via `storyboard.json` or direct HTML ([archetypes.md](archetypes.md)):

1. **`hero` (`#s1`):** Product visual/logo inside a Figma selection box + animated macOS cursor + high-contrast outcome badge pill.
2. **`spotlight` (`#s2`):** Real screenshot inside a macOS window at exact native aspect ratio (`.s2-zoom`), rapid zoom push-in, dark radial vignette dimming surrounding/private rows, glowing accent focus ring, and floating metric pills.
3. **`workspace` (`#s3`):** Product-in-action screenshot or canvas + live green-dot status pill (`● Connected`).
4. **`connector` (`#s4`):** Illustrative node diagram (`Tool` ── `CONNECTOR` ── `Target App`) with animated toggle switch. Clearly styled as a diagram, never disguised as a fake screen recording.
5. **`prompt` (`#s5`):** Dark macOS terminal/prompt window (`#111318`) with deterministic GSAP-proxy typing (never `setInterval`) + accent scope/filter chips snapping in on spoken keywords.
6. **`reaction` (`#s6`):** Mascot/avatar visual with a bold accent Figma speech bubble for a 1–2s personality beat.
7. **`metrics_receipt` (`#s7`):** Two bold stat tiles (`Time elapsed` + `Outcome`) above a cropped real receipt preview with dark gradient scrim and monospace verification bar.
8. **`checklist` (`#s8`):** Optional visual header/side + 3–4 accent checkmark rows snapping in sequentially.
9. **`broll` (`#s9`):** Real muted 30fps CFR screen recording inside macOS window chrome + optional top-right accent pill badge (`.fit-contain` default or `.fit-cover`).
10. **`fullcam` (`#fullcam-wrap`):** Pattern-interrupt hard cut from blueprint graphics straight to 100% raw camera footage with a subtle bottom gradient scrim and dark-backed `.slot-full` captions (talking-head modes).
11. **`takeaway` (`#takeaway-wrap`):** Full-impact bold closing takeaway card with accent highlight line and subtle blueprint frame — the faceless equivalent of the `#fullcam-wrap` pattern-interrupt before the end card.
12. **`endcard` (`#endcard-wrap`):** Universal 4.0s (120-frame) centered Figma-bordered card (`Follow for more`, solid accent handle pill, `Thanks for watching`) built for TikTok, X, Threads, and Reels.

## Evidence & Editorial Rules

- Use only real outcomes, real screenshots, real screen recordings, and real spoken lines. Never invent metrics, testimonials, or fake app UI recordings.
- Qualify numbers honestly (e.g., distinguish a `Trash` folder count from reported freed storage).
- Dim, blur, or crop private details (emails, API keys, personal handles) in real screenshots and screen recordings.
- On revisions where a line or ending is cut, strip it from **every** layer: `cuts.json`, `camera_cut_1080.mp4`, `voice_raw.wav` / `mix.wav`, `captions.js`, and `index.html` (or `storyboard.json`).
