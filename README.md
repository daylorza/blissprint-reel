# Blissprint Reel (`blissprint-reel`)

A portable, cross-agent **Agent Skill** for turning raw vertical talking-head footage **or voiceover-only recordings** into crisp, **Blueprint-style motion-graphics explainer reels** (1080×1920 @ 30 fps) — built 100% locally with HTML/CSS, GSAP, HyperFrames, FFmpeg, and Whisper.

No paid APIs. No cloud uploads. Zero external Python dependencies. Works across **Claude Code, Codex, Antigravity / Gemini, Cursor, Windsurf, OpenCode**, and web LLMs.

## What It Produces

- **Light & Full Dark Blueprint Themes:** Choose crisp Light Blueprint (`#F5F5F5` grid, `#FFFFFF` cards) or Full Dark Blueprint (`#0C1017` slate grid, `#151A23` elevated cards, `#181D27` PIP backing, dark-center Figma handles) — both with automatic **1-hex brand re-theming**.
- **3 Presenter Modes:** macOS Apple Vision rotoscoped cutout PIP (`cutout`, via one-command `make_matte.sh` + QA contact sheet), cross-platform rounded camera box (`raw-pip`), or **Faceless / Voiceover-Only** (`faceless`, tall `952×972px` centered cards + bold `#takeaway-wrap` closing card).
- **2 Pacing Presets:** Punchy **`tight` (20–30s)** explainers or deeper **`deep` (45–60s)** technical walkthroughs — always at **1.0x real voice speed**.
- **11 Shot Archetypes + Universal 4s End Card:** Hero card, exact-aspect spotlight-zoom proof card, workspace card, native connector diagram, deterministic dark prompt window, reaction bubble, metrics + real receipt payoff, advantages checklist, **real muted 30fps CFR B-roll / screen-recording cards**, full-frame speaker close, bold faceless takeaway card, and a universal 4-second end card (`Follow for more` / handle / `Thanks for watching`).
- **Declarative `storyboard.json` + Automated Pipeline:** Author an entire reel in one readable `storyboard.json` (or edit the generated HTML/CSS/JS directly) backed by automated RMS dip analysis (`analyze_cuts.py`), asset & spotlight math prep (`prep_assets.py`), Whisper caption generation (`gen_captions.py`), zero-asset procedural UI SFX (`gen_sfx.py`), sub-second pre-render linting (`lint_project.py`), fast preview rendering (`render.sh --fast-preview`), lossless audio-only revisions (`remux_audio.py`), and hard delivery-gate verification (`verify.py`).

---

## Style Showcase

Every frame below is rendered directly from Blissprint Reel's HyperFrames templates using `scripts/scaffold.py`, `scripts/build_storyboard.py`, and `scripts/color_tokens.py`.

### Themes, 1-Hex Brand Accents & Presenter Modes

![Blissprint Reel themes, single-hex accent rebranding, and presenter modes](assets/previews/themes-and-accents.jpg)

*Left to right: (1) Light Blueprint `#0D99FF` (`--theme light --accent "#0D99FF" --mode raw-pip`), (2) Dark Blueprint `#7C3AED` Purple (`--theme dark --accent "#7C3AED" --mode raw-pip`), (3) Light Blueprint `#10B981` Emerald Dark Prompt Window (`--theme light --accent "#10B981" --mode raw-pip`), (4) Dark Blueprint `#F97316` Orange voiceover-only Takeaway card (`--theme dark --accent "#F97316" --mode faceless`).*

### Light Blueprint — 4-Beat Talking-Head Progression (`--theme light --preset tight`)

![Light Blueprint 4-beat talking-head progression: Hero, Spotlight Proof, Dark Prompt Window, Universal 4s End Card](assets/previews/light-blueprint-beats.jpg)

*Left to right: Hero Product Card + PIP (`hero`), Spotlight Proof Zoom with native-aspect radial vignette & focus ring (`spotlight`), Dark Typing Prompt Window + PIP (`prompt`), and the Universal 4-second End Card (`endcard`).*

### Dark Blueprint Faceless — 4-Beat Voiceover & B-Roll Progression (`--theme dark --accent "#7C3AED" --mode faceless`)

![Dark Blueprint Faceless 4-beat progression: Workspace, Native Connector Diagram, B-Roll Screen Recording, Metrics and Receipt](assets/previews/dark-faceless-beats.jpg)

*Left to right: Workspace + Live Green-Dot Status Pill (`workspace`), Native Connector Diagram (`connector`), Muted 30fps CFR B-Roll Screen-Recording Card (`broll`, `.fit-contain`), and Metrics + Receipt Payoff (`metrics_receipt`) in tall `952×972px` faceless cards with `.slot-below` captions.*

---

## Customization

Every visual, pacing, presenter, and audio lever is configurable via CLI flags, `storyboard.json`, or workspace defaults (`AGENTS.md` / `CLAUDE.md` / `GEMINI.md`):

| Lever | Options / Default | How to Customize |
|---|---|---|
| **Theme** | `light` *(default)* \| `dark` | `--theme dark` in `scaffold.py` & `make_matte.sh`, or `"theme": "dark"` in `storyboard.json` |
| **Brand Accent (1-Hex Rebrand)** | `#0D99FF` *(default)* — any `#RRGGBB` / `#RGB` | `--accent "#7C3AED"` in `scaffold.py` or `"accent": "#7C3AED"` in `storyboard.json` — `color_tokens.py` automatically derives `--accent-rgb`, `--accent-dark`, `--accent-soft`, `--accent-bright`, `--accent-glow`, and contrast-safe `--accent-on` across both themes |
| **Presenter Mode** | `cutout` *(macOS default)* \| `raw-pip` \| `faceless` | `--mode cutout\|raw-pip\|faceless` (`--raw-pip` alias kept) in `scaffold.py` / `gen_captions.py`, or `"mode"` in `storyboard.json`; pair `faceless` with `cut_and_audit.py --audio-only` |
| **Pacing / Duration Preset** | `tight` *(20–30s, cap 30s)* \| `deep` *(45–60s, cap 60s)* | `--preset tight\|deep` across `cut_and_audit.py`, `scaffold.py`, `lint_project.py`, `verify.py`, or `"preset"` in `storyboard.json`; customize end-card length with `--end-card-sec` (default `4.0`) |
| **Background Music & Vocal Mix** | Optional MP3/WAV bed, `--voice-gain-db -3.5` | `mix_audio.py --music track.mp3 --music-start 12.5 --music-vol 0.50 --fade-out 1.1 --voice-gain-db -2.5` (auto-ducks under speech, swells into end card) |
| **Procedural UI SFX (Zero Assets)** | `click`, `pop`, `whoosh`, `chime` (off by default unless enabled) | `mix_audio.py --auto-sfx-from storyboard.json` (subtle `0.11` volume on major beat transitions only) or `--sfx-json cues.json` (accepts procedural `"sound"` or custom `"path"`) |
| **End-Card Branding** | `your_handle`, `Follow for more`, `Thanks for watching` | `--handle @your_handle` in `scaffold.py`, or customize `tag`, `title`, `handle`, `thanks` in the `endcard` beat of `storyboard.json` |
| **Workspace Defaults** | Per-project defaults | Put your preferred `--handle`, `--theme`, `--accent`, `--mode`, and default music track in `AGENTS.md`, `CLAUDE.md`, or `GEMINI.md` so agents apply them automatically |
| **Authoring & Direct Overrides** | Declarative `storyboard.json` OR direct HTML/CSS/fonts | Compile fast via `scaffold.py --storyboard storyboard.json` (generates clean, hand-editable `index.html`, `window.css`, `captions.js`), or edit CSS variables, `@font-face` fonts, and [archetypes](references/archetypes.md) directly |

### Quick Customization Examples

```bash
# 1. Dark Blueprint + Purple 1-hex rebrand + Faceless voiceover + 50s Deep preset
python3 scripts/cut_and_audit.py --source voiceover.wav --cuts work/cuts.json --out work/ --audio-only --preset deep
python3 scripts/mix_audio.py --voice work/voice_raw.wav --total-frames 1500 --out work/mix.wav \
  --music track.mp3 --auto-sfx-from work/storyboard.json
python3 scripts/scaffold.py out/hf-launch-v01 --voice work/mix.wav \
  --theme dark --accent "#7C3AED" --mode faceless --preset deep \
  --handle your_handle --storyboard work/storyboard.json

# 2. Light Blueprint talking-head + Raw rounded PIP + Custom emerald accent
python3 scripts/scaffold.py out/hf-demo-v01 --camera work/camera_cut_1080.mp4 --voice work/mix.wav \
  --theme light --accent "#10B981" --mode raw-pip --handle your_handle

# 3. Preview Derived Color Tokens for any single hex
python3 scripts/color_tokens.py --accent "#F97316" --theme dark --format css
```

---

## Example Prompts

Copy, paste, and swap in your own file paths, metrics, accent hex, and handle.

### Quick Start & Themes

- **Classic Light Blueprint (25s Talking-Head + Proof Spotlight + Music):**
  `"Edit ~/Desktop/demo.mp4 with blissprint-reel, tight 25s cut at 1.0x voice speed, spotlight the 10k users metric in proof.png, mix ~/Music/track.mp3 as warm ducked background music, and close with the 4s universal end card for @your_handle."`
- **Dark Blueprint + Purple 1-Hex Rebrand (`#7C3AED`):**
  `"Use blissprint-reel on ~/Desktop/launch.mp4 with --theme dark and --accent #7C3AED purple across the whole reel. Keep the cut under 28s, generate a macOS cutout matte over the dark grid, and verify the final MP4."`
- **Emerald / Orange Brand Color + Cross-Platform `--mode raw-pip` (Windows / Linux / No Cutout):**
  `"Create a blissprint-reel from ~/Videos/take.mp4 using --theme light, --accent #10B981 emerald (or #F97316 orange), and --mode raw-pip so my camera sits cleanly inside a rounded bordered PIP box without needing Apple Vision."`

### Faceless & B-Roll Reels

- **Faceless / Voiceover-Only Reel (No Camera Required):**
  `"Turn ~/Downloads/voice_memo.m4a and my screenshots (hero.png, dashboard.png, receipt.png) into a Dark Blueprint faceless blissprint-reel (--mode faceless, --audio-only). Use tall centered cards, auto-generated kinetic pill captions, and close with a bold takeaway card before the 4s end card."`
- **Screen-Recording / B-Roll Showcase (1.5x Visual Speed, 1.0x Voice):**
  `"Make a blissprint-reel from narration.wav and ~/Desktop/screenrec.mov. Normalize the screen recording with prep_assets.py broll to muted 30fps CFR at 1.5x visual speed inside a macOS window card (.fit-contain), keep my voice at 1.0x, and show the real result in a metrics_receipt card."`
- **Privacy-Safe Metric Spotlight:**
  `"Edit ~/Desktop/inbox_demo.mp4 with blissprint-reel. Run prep_assets.py spotlight on inbox_screenshot.png to zoom cleanly onto the 4,200 unread count while dimming private emails and addresses in the surrounding rows."`

### Deep Explainers & Storyboards

- **Deep 50-Second Technical Architecture Walkthrough (`--preset deep`):**
  `"Build a 50-second deep blissprint-reel (--preset deep) from walkthrough.mp4 in Dark Blueprint. Include a Native Connector Diagram (Agent -> MCP -> Postgres), a typed Dark Prompt Window with filter chips, a muted B-roll terminal clip, and a 3-point advantages checklist."`
- **Zero-Asset Procedural UI SFX + Custom End Card:**
  `"Edit ~/Desktop/tip.mp4 with blissprint-reel, enable subtle procedural UI SFX (--auto-sfx-from storyboard.json) on major scene cuts only, and customize the 4s end card to tag 'Weekly AI Builds', title 'Save & follow', handle '@your_handle', thanks 'See you in the next one'."`
- **Declarative `storyboard.json` + Fast Draft Preview Before Final Render:**
  `"Draft a v1 storyboard.json for ~/Desktop/feature.mp4 with blissprint-reel, compile it with scaffold.py --storyboard, run lint_project.py, and render a quick draft with render.sh --fast-preview first so I can review pacing before the full high-quality render."`

### Fast Iteration & Audio Revisions

- **Lossless Audio-Only Revision (Zero Re-Render Time):**
  `"The visuals in out/demo-v01.mp4 look great, just lower the background music slightly (--music-vol 0.38) and nudge my vocal gain to -2.5 dB. Mix a fresh mix_v02.wav and use remux_audio.py to create out/demo-v02.mp4 losslessly without re-rendering HyperFrames, then re-run verify.py."`
- **Clean Multi-Layer Line Removal:**
  `"Cut the last off-topic sentence from my blissprint-reel project — strip it from cuts.json, re-run cut_and_audit.py and analyze_cuts.py --audit-joins, regenerate captions.js, and bump to a fresh v02 project folder."`

---

## Install (Works With Any Agent)

### Option 1: One-Command Install (Claude Code, Codex, Antigravity/Gemini, Cursor, etc.)
```bash
npx skills add daylorza/blissprint-reel
```

### Option 2: Manual Local Install
Copy or symlink the `blissprint-reel/` folder into your agent's skills directory:
- **Open standard / Antigravity / Gemini:** `~/.agents/skills/blissprint-reel`
- **Claude Code:** `~/.claude/skills/blissprint-reel`
- **Codex:** `~/.codex/skills/blissprint-reel`
- **Project-local (shared via Git):** `.agents/skills/blissprint-reel`

### Option 3: One-Paste Setup Prompt (Beginners / Any Coding Agent)
Copy and paste [SETUP_PROMPT.md](SETUP_PROMPT.md) into your AI coding agent.

### Option 4: Web LLMs (ChatGPT, Claude.ai, Gemini Web)
Zip the `blissprint-reel/` folder and upload it (or paste `SKILL.md` + `references/storyboard-schema.md`) with your transcript and asset list to generate a complete `storyboard.json` or `index.html`/`window.css`/`captions.js` bundle.

---

## Local Requirements (All Free & Local)

Run `bash scripts/doctor.sh` to verify:
- **FFmpeg & ffprobe** with `libx264`, `sidechaincompress`, `loudnorm` (`brew install ffmpeg`)
- **Python 3.9+** (standard library only — zero `pip install` needed)
- **Node.js 20+** and **HyperFrames** (`npx hyperframes@latest --version`)
- **whisper.cpp (`whisper-cli`)** + local `ggml-medium.en.bin` model (`brew install whisper-cpp`)
- *(Optional, macOS only)* **Swift / Apple Vision** for rotoscoped presenter cutouts (`scripts/make_matte.sh`)

Run the zero-asset end-to-end self-test anytime:
```bash
python3 scripts/smoke_test.py
```
