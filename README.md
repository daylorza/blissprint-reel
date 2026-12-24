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
Copy and paste [SETUP_PROMPT.txt](SETUP_PROMPT.txt) into your AI coding agent.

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

## Example Prompts

- **Light Talking-Head (Tight 25s):** `"Edit ~/Desktop/demo.mp4 with blissprint-reel, tight 25s cut, spotlight the 10k users metric in proof.png, add subtle procedural UI SFX, use ~/Music/track.mp3 as background music, handle @your_handle."`
- **Dark Blueprint Faceless + Screen Recording:** `"Turn voiceover.wav and screenrec.mov into a Dark Blueprint faceless blissprint-reel with --accent #7C3AED purple. Speed up the silent screen recording 2x inside a B-roll card, keep my voice at 1.0x, and close with a bold takeaway card + 4s end card."`
- **Deep Technical Walkthrough (50s):** `"Make a 50-second deep blissprint-reel from walkthrough.mp4 with Dark Blueprint theme, connector diagram, typed prompt window, two muted screen-recording clips, and warm ducked music."`
- **Cross-Platform Custom Brand:** `"Use blissprint-reel with --theme light, --accent #10B981 emerald, and --mode raw-pip (rounded camera box) instead of a cutout."`
