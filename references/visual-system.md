# Blissprint Blueprint Visual System

Fixed canvas: **1080×1920 (9:16), 30 fps**. Every visual element is code-drawn HTML/CSS + SVG over real user assets so text, timing, and accent color stay 100% deterministic.

## Color Tokens (Customizable via CSS Variables)

| Token | Default | Role |
|---|---|---|
| `--paper` | `#F5F5F5` | Technical blueprint ground |
| `--grid` | `rgba(15, 23, 42, 0.055)` | Fine `36×36px` square grid lines |
| `--accent` | `#0D99FF` | Figma/Blueprint accent blue (selection boxes, handles, pills, badges, toggle) |
| `--accent-dark` | `#0077D6` | High-contrast label text on `--accent-soft` |
| `--accent-soft` | `#E8F4FF` | Soft pill & icon container tint |
| `--ink` | `#0D0E12` | Primary headlines, captions, high-contrast metric tiles |
| `--muted` | `#525866` | Secondary labels & subtitles |
| `--card` | `#FFFFFF` | Floating UI window surface |
| `--dark` | `#111318` | Dark prompt/terminal window surface |

Any user can re-brand the entire reel by changing `--accent`, `--accent-dark`, and `--accent-soft` in `window.css`.

## Typography (Bundled Locally)

- **Display / Captions:** `Space Grotesk` (`space-grotesk.woff2`), weights `500–700`, tight `-0.03em` tracking.
- **Labels / Terminal / Metrics / Handle:** `JetBrains Mono` (`jetbrains-mono.woff2`), weights `500–700`.
- Always load fonts via local `@font-face` so headless capture never stalls on network requests.

## Layout Zones (Phone-Safe Vertical Geometry)

1. **Blueprint Ground + Compass Arcs:** `36px` square grid + low-opacity SVG dashed compass circles centered behind the card and PIP zones.
2. **Persistent Top Banner (`y = 72..210px`):** Two-line hook promise visible across Shots #1–#8, with the second line wrapped in an `--accent` blue pill (`An AI assistant that` / `[cleans up Gmail]`). Hidden during full-frame speaker close and end card.
3. **Split-Screen Top Card (`left: 82px, top: 268px, width: 916px, height: 590px`):** Floating card with `3.5px solid var(--accent)` Figma selection border, 4 square `18×18px` white corner handles (`.h.tl/.tr/.bl/.br`), and a small blue `.figma-tag` tab at top-left.
4. **Centered Full-Canvas Card (`left: 64px, top: 310px, width: 952px, height: 820px`):** Used on proof/diagram/reaction/payoff shots when the presenter PIP hides.
5. **Rotoscoped Presenter PIP (`#pip-layer`):**
   - Backing frame `#panel`: `left: 110px, top: 1365px, width: 860px, height: 558px`, light neutral studio grey gradient (`#E2E3E5` → `#D2D4D7`), `3.5px solid var(--accent)` border + 4 square corner handles.
   - Cutout video `#person`: positioned so the speaker's head/hair pops ~200–250px **above** the top blue border of `#panel`, leaving a clean gap beneath the middle captions. Adjust `top` and `clip-path` per shoot so hair never touches captions and chest/shoulders anchor cleanly to the bottom edge.
   - **Raw-camera fallback (non-macOS or failed matte):** Place the raw camera video cleanly inside a rounded `border-radius: 28px` `#panel` with `overflow: hidden` and `object-fit: cover` (`--raw-pip` class). Never show a broken matte.
6. **Three Safe-Zone Caption Slots:**
   - `.slot-mid` (`top: 904px`, `68px` bold): Center gap between split-screen card (`y=858`) and presenter hair (`y≈1120`).
   - `.slot-below` (`top: 1210px`, `74px` bold): Clean band below centered cards (`y=1130`), safely above bottom platform UI.
   - `.slot-full` (`top: 1500px`, `64px` bold white on `rgba(13,14,18,0.80)` pill backing): Clear of mouth/mic AND above TikTok/Reels/Shorts bottom overlays.
   - Highlight **1 meaningful word/phrase** per cue in `.cap-pill` (`background: var(--accent); color: #fff`), never every word.

## Spotlight-Zoom Proof Card Math (No Clipping!)

When spotlighting a specific metric inside a real screenshot:
1. Convert raw PNG screenshots `> 2 MB` to crisp JPEG (`-q:v 2`) so HyperFrames inlines them with zero bundle warnings.
2. Size the `.s2-zoom` container to the screenshot's **exact native aspect ratio** (e.g., `952 × 595px` for `16:10`), NOT `object-fit: cover` — otherwise the target corner can shift out of frame.
3. Measure the exact `(left%, top%, width%, height%)` of the proof region on the native image, center the radial dark vignette (`rgba(10,12,18,0.82)`) and `.s2-focus-ring` over that exact box, and set `transform-origin` slightly past the box toward the outer corner so scaling `2.1–2.4x` brings the highlighted number cleanly into focus while dimming unrelated/private rows.

## Universal 4-Second End Card (TikTok / X / Threads / Reels)

- Clean blueprint grid + centered Figma-bordered white card (`width: 860px`) with `.figma-tag`, bold headline (`Follow for more`), solid `--accent` handle pill (`your_handle` — no platform-specific icon or comment-bait CTA), and a warm closing line (`Thanks for watching`).
- Holds for **4.00 seconds (120 frames)** while the ducked music track swells smoothly and fades out over the final 1.1 seconds.
