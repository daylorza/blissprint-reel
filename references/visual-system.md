# Blissprint Blueprint Visual System

Fixed canvas: **1080×1920 (9:16), 30 fps**. Every visual element is deterministic HTML/CSS + SVG over real user assets so text, timing, theme, and brand color remain 100% reproducible.

## Light Blueprint & Full Dark Blueprint Themes

Select a theme via `--theme light` (default) or `--theme dark` in `scaffold.py`, `"theme": "dark"` in `storyboard.json`, or `data-theme="dark"` on `<main>`.

| Token | Light Blueprint (`[data-theme="light"]`) | Full Dark Blueprint (`[data-theme="dark"]`) | Role |
|---|---|---|---|
| `--paper` | `#F5F5F5` | `#0C1017` | Technical blueprint canvas ground |
| `--grid` | `rgba(15, 23, 42, 0.055)` | `rgba(148, 163, 184, 0.075)` | Fine `36×36px` square grid lines |
| `--card` | `#FFFFFF` | `#151A23` | Elevated floating UI window surface |
| `--card-border` | `rgba(15, 23, 42, 0.08)` | `rgba(255, 255, 255, 0.09)` | Subtle `1px` elevation hairline on dark cards |
| `--card-subtle` | `#F8FAFC` | `#1B2230` | Nested tiles, checklist rows, connector nodes |
| `--ink` | `#0D0E12` | `#F8FAFC` | Primary headlines, captions, metric numbers |
| `--muted` | `#525866` | `#94A3B8` | Secondary subtitles & metadata labels |
| `--mac-bar-bg` | `#F3F4F6` | `#1A202C` | Theme-aware macOS window titlebar |
| `--handle-bg` | `#FFFFFF` | `#0C1017` | Figma corner handle interior fill |
| `--pip-bg-top` / `--pip-bg-bottom` | `#E2E3E5` → `#D2D4D7` | `#1D2330` → `#141923` (`~#181D27`) | Presenter PIP studio backing gradient |
| `--dark` / `--dark-bar` | `#111318` / `#1B1E26` | `#0B0E14` / `#161B26` | Dark prompt/terminal & B-roll shell |
| `--scrim-bg` | `rgba(13, 14, 18, 0.80)` | `rgba(8, 11, 17, 0.88)` | Full-frame caption pill backing |

## Single-Hex Automatic Accent Derivation (`color_tokens.py`)

`templates/window.css` contains **zero** hardcoded blue RGBA or tint literals — every border, glow, pill, chip, handle, and spotlight ring reads CSS custom properties derived from **one** `--accent` hex (default `#0D99FF`).

When you pass `--accent #7C3AED` to `scaffold.py` or set `"accent": "#7C3AED"` in `storyboard.json`, `scripts/color_tokens.py` automatically computes and injects both `[data-theme="light"]` and `[data-theme="dark"]` blocks into `window.css`:

| Derived Token | Role |
|---|---|
| `--accent` | Normalized `#RRGGBB` primary accent (borders, pills, handles, badges, toggle) |
| `--accent-rgb` | Comma-separated `R, G, B` channel triplet used in `rgba(var(--accent-rgb), ...)` glows/tints |
| `--accent-dark` | Deepened HSL tone for high-contrast label text on light surfaces |
| `--accent-soft` | Theme-aware blended surface tint (`11%` over `#FFFFFF` in light; `18%` over `#151A23` in dark) |
| `--accent-bright` | Luminous high-contrast accent tone for dark prompt chips, badges, and dark-theme pills |
| `--accent-glow` | `rgba(R, G, B, 0.34)` (light) or `rgba(R, G, B, 0.44)` (dark) drop-shadow glow |
| `--accent-on` | Auto-computed foreground ink (`#FFFFFF` or `#0D0E12`) based on WCAG relative luminance |

Preview derived tokens from the CLI anytime:
```bash
python3 <SKILL>/scripts/color_tokens.py --accent "#7C3AED" --theme dark --format css
```

## Typography (Bundled Locally)

- **Display / Captions:** `Space Grotesk` (`space-grotesk.woff2`), weights `400–700`, tight `-0.03em` tracking.
- **Labels / Terminal / Metrics / Handle:** `JetBrains Mono` (`jetbrains-mono.woff2`), weights `400–700`.
- Always load fonts via local `@font-face` so headless Chromium capture never stalls on external network requests.

## Layout Zones & Presenter Modes (Phone-Safe Vertical Geometry)

1. **Blueprint Ground + Compass Arcs:** `36×36px` grid + theme-aware SVG dashed compass circles (`.compass-ring-1`, `.compass-ring-2`, `.compass-axis`).
2. **Persistent Top Banner (`#top-banner`, `top: 72px`):** Two-line hook promise visible during blueprint shots, with the second line wrapped in `.pill-inline` (`--accent` background, `--accent-on` text). Hidden during `#fullcam-wrap`, `#takeaway-wrap`, and `#endcard-wrap`.
3. **Talking-Head Card Footprints (`cutout` & `raw-pip`):**
   - **Split-Screen Top Card (`.split-card`):** `left: 82px, top: 268px, width: 916px, height: 590px` with `3.5px solid var(--accent)` Figma border, 4 square `18×18px` corner handles (`.h.tl/.tr/.bl/.br`), and top-left `.figma-tag`.
   - **Centered Full-Canvas Card (`.center-card`):** `left: 64px, top: 310px, width: 952px, height: 820px` when the presenter PIP hides (proof, diagram, reaction, payoff, B-roll).
4. **Presenter PIP Modes (`#pip-layer`):**
   - **`cutout` (default on macOS):** `#panel` at `left: 110px, top: 1365px, width: 860px, height: 558px` with `3.5px solid var(--accent)` border + 4 corner handles. `#person` (`cutout.mov` ProRes 4444 alpha) pops ~200–250px **above** `#panel`'s top edge, leaving a clean gap below `.slot-mid` captions.
   - **`raw-pip` (cross-platform fallback / `--mode raw-pip` / `--raw-pip`):** Adds `class="raw-pip"` on `#pip-layer`; expands `#panel` to `top: 1120px, height: 760px, border-radius: 32px` (hiding square handles) and clips raw `camera_cut_1080.mp4` cleanly inside (`border-radius: 28px`, `object-fit: cover`). Never render a broken matte.
5. **Faceless / Voiceover Mode (`--mode faceless` → `main.mode-faceless`):**
   - Hides `#pip-layer` and omits `#fullcam-wrap` (no camera footage required).
   - Expands BOTH `.split-card` and `.center-card` to a tall centered footprint: **`left: 64px, top: 276px, width: 952px, height: 972px`** (`~952×980px`), eliminating any dead bottom PIP void.
   - Routes both `.slot-mid` and `.slot-below` captions cleanly to **`top: 1326px` (`74px` bold)** safely beneath the card and above platform bottom chrome.
   - Uses **`#takeaway-wrap`** (centered `920px` Figma-bordered bold closing takeaway card with eyebrow, highlighted headline, subtitle, and optional monospace pills) as the pattern-interrupt close right before the 4.0s end card.
6. **Three Safe-Zone Caption Slots (`#words`):**
   - `.slot-mid` (`top: 904px`, `68px` bold): Center band between split-screen card (`y=858`) and presenter hair (`y≈1120`).
   - `.slot-below` (`top: 1210px`, `74px` bold; `top: 1326px` in faceless mode): Clean band beneath centered cards.
   - `.slot-full` (`top: 1500px`, `64px` bold white inside `.cap-bg` `var(--scrim-bg)` pill): Clear of speaker's mouth/mic and above TikTok/Reels/Shorts bottom UI.
   - Highlight **1 meaningful word/phrase** per cue in `.cap-pill` (`background: var(--accent); color: var(--accent-on)`), never word-by-word karaoke.

## Spotlight-Zoom Proof Card Math (`prep_assets.py spotlight`)

Never eyeball spotlight zoom percentages or set `object-fit: cover` on `.s2-zoom img` (which shifts corners out of frame and fails `lint_project.py`). Use `scripts/prep_assets.py` instead:

1. **Optimize large screenshots (`< 2 MB`):**
   ```bash
   python3 <SKILL>/scripts/prep_assets.py image raw_proof.png --out proof.jpg --max-mb 2.0 --quality 2
   ```
2. **Compute exact native-aspect spotlight geometry:**
   ```bash
   python3 <SKILL>/scripts/prep_assets.py spotlight proof.jpg \
     --box 1200,140,180,68 --unit px --card-width 952 --scale 2.2
   ```
   What `prep_assets.py spotlight` calculates and prints as JSON (which drops directly into `beat.spotlight` in `storyboard.json`, plus a `css_snippet`):
   - **Exact native-aspect container height:** `height = round(card_width * img_h / img_w)` (e.g., `952 × 595px` for `16:10`).
   - **Focus ring coordinates:** exact `focus_ring: {left, top, width, height}` percentages for `.s2-focus-ring`.
   - **Centered radial vignette:** `vignette: {cx, cy, rx, ry, background}` radial gradient (`rgba(10, 12, 18, 0)` → `0.82`) dimming unrelated or private rows.
   - **Safe outer-corner-biased `transform_origin`:** Biased slightly past the proof box center toward the outer edge and mathematically clamped to `p' = S*p - (S - 1)*o` within `[4%, 96%]` so scaling `2.1–2.4x` never clips the highlighted proof box or pulls screenshot edges inside the frame.

## Universal 4-Second End Card (TikTok / X / Threads / Reels)

- Theme-aware blueprint grid + centered Figma-bordered card (`.endcard-box`, `width: 860px`, `background: var(--card)`) with `.figma-tag`, bold headline (`Follow for more`), solid `--accent` handle pill (`your_handle` — no platform-specific icon or comment-bait CTA), and warm closing line (`Thanks for watching`).
- Holds for **4.00 seconds (120 frames)** while the ducked music track swells smoothly and fades out over the final `1.1s`.
