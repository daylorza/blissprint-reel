# Blissprint Reel (`blissprint-reel`)

A portable, cross-agent **Agent Skill** for turning raw vertical talking-head footage into crisp, 20–30 second **Blueprint-style motion-graphics explainer reels** (1080×1920 @ 30 fps) — built locally with HTML/CSS, GSAP, HyperFrames, FFmpeg, and Whisper.

No paid APIs. No cloud uploads. Works across **Claude Code, Codex, Antigravity / Gemini, Cursor, Windsurf, OpenCode**, and web LLMs.

## What It Produces

- **Technical Blueprint Aesthetic:** Clean `#F5F5F5` engineering grid with subtle compass arcs, Figma-style `#0D99FF` accent blue selection boxes with 4 square corner handles (one CSS variable to re-brand to any color), and a persistent top hook banner.
- **Rotoscoped Presenter PIP:** On macOS, uses Apple Vision (`matte.swift`) so the speaker's head/hair pops cleanly above the selection border; falls back gracefully to a crisp rounded camera box on Linux/Windows.
- **10 Reusable Shot Archetypes:** Hero product card, dark spotlight-zoom proof card, workspace card, connector diagram, dark typing prompt window, reaction bubble, metrics + real receipt card, advantages checklist, pattern-interrupt hard cut to full-frame speaker, and a **universal 4-second end card** (`Follow for more` / handle / `Thanks for watching`) built for TikTok, X, Threads, and Reels.
- **Tight 1.0x Voice + Warm Ducked Music:** Automatically detects left-only wireless mic channels, cuts dead pauses and doubled words at measured RMS dips (never speeds up speech), applies a warm non-hot vocal chain (`~-20 LUFS`, `-4 dBTP` headroom), and sidechain-ducks your background track smoothly under speech before swelling into the 4-second end card.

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
Zip the `blissprint-reel/` folder and upload it (or paste `SKILL.md` + `references/visual-system.md`) with your transcript and asset list to generate the complete `index.html`, `window.css`, and `captions.js` composition.

---

## Local Requirements (All Free & Local)

Run `bash scripts/doctor.sh` to verify:
- **FFmpeg & ffprobe** (`brew install ffmpeg`)
- **Python 3.9+**
- **Node.js 20+** and **HyperFrames** (`npx hyperframes`)
- **whisper.cpp (`whisper-cli`)** + local `ggml-medium.en.bin` model (`brew install whisper-cpp`)
- *(Optional, macOS only)* **Swift / Apple Vision** for rotoscoped presenter cutouts

## Example Prompts

- `"Edit ~/Desktop/demo.mp4 with blissprint-reel, 25 seconds, put my app screenshot front and center, use ~/Music/track.mp3 as the background music, handle @your_handle."`
- `"Make a blissprint-reel cut of this recording. Keep it super tight with zero pauses, spotlight the 10k users metric in proof.png, and end with the 4-second universal end card."`
- `"Use blissprint-reel but swap --accent to #7C3AED purple and use a raw rounded camera box instead of a cutout."`
