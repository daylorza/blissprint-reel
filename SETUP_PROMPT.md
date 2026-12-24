# Blissprint Reel — One-Paste Setup Prompt

Copy and paste the prompt below into your AI coding agent (**Claude Code, Codex, Antigravity / Gemini, Cursor, Windsurf, or OpenCode**) to install `blissprint-reel` and verify all free local dependencies.

---

```markdown
Install the "blissprint-reel" Agent Skill on my machine and verify all local dependencies.

1. LOCATE THE SKILL:
   Find the `blissprint-reel` folder (either here in the workspace, in `~/Downloads`, or unzipped from `blissprint-reel.zip`) containing `SKILL.md` whose header says `name: blissprint-reel`.

2. INSTALL IT ACROSS MY AGENTS:
   - Copy `blissprint-reel` to `~/.agents/skills/blissprint-reel` (backing up any existing copy with today's date first).
   - If `~/.claude/skills` exists, symlink `~/.claude/skills/blissprint-reel -> ~/.agents/skills/blissprint-reel`.
   - If `~/.codex/skills` exists, symlink `~/.codex/skills/blissprint-reel -> ~/.agents/skills/blissprint-reel`.
   - Run `chmod +x ~/.agents/skills/blissprint-reel/scripts/*.sh`.

3. CHECK DEPENDENCIES:
   Run `bash ~/.agents/skills/blissprint-reel/scripts/doctor.sh`.
   Report which free local tools are ready (`ffmpeg`, `ffprobe`, `python3 >= 3.9`, `node`, `hyperframes`, `whisper-cli`, `ggml-medium.en.bin`, and optional macOS `swift`) and give me exact one-line Homebrew/official install commands for anything missing (ask before running any installer that needs permissions).

4. TELL ME IN PLAIN WORDS:
   - Where `blissprint-reel` is installed and which agents can now use it automatically.
   - The key customization levers available out of the box: Light or Dark Blueprint themes, 1-hex accent rebranding, presenter modes (`cutout`, `raw-pip`, or `faceless` voiceover-only), pacing presets (`tight` 20–30s or `deep` 45–60s), real muted 30fps screen-recording B-roll cards, zero-asset procedural UI SFX, and declarative `storyboard.json` authoring.
   - 4 example prompts I can use right away:
     1) Tight 25s Light Blueprint talking-head reel with a real screenshot spotlight, warm ducked music, and my handle
     2) Dark Blueprint faceless voiceover reel with a real screen-recording B-roll clip and a custom brand hex color
     3) Deep 50s technical walkthrough using `--preset deep` and subtle procedural UI transition SFX
     4) Cross-platform `--mode raw-pip` reel with a custom accent hex

Rules: Keep everything free and local. Never upload private footage or publish anything automatically.
```
