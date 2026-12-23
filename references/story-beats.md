# Story Structure & 10 Reusable Shot Archetypes

Target length: **20–30 seconds total** (typically **18–25s spoken** at 1.0x speed + **4.0s universal end card** = **22–29s**, hard cap **30.0s**). Never pad a tight 24-second story.

## Narrative Arc

| Window | Job | Layout Mode | Spoken Rule |
|---|---|---|---|
| `0–3s` | **Hook** | Split screen (Hero Card + PIP) | Instant outcome or concrete action with the tool named up front. Zero self-intro. |
| `3–7s` | **Proof** | Centered Spotlight Zoom | One real checked number or receipt isolated in a dark vignette spotlight. |
| `7–11s` | **How it connects** | Split screen → Centered Diagram | Plain-English explanation of how the tool plugs in. |
| `11–16s` | **The Action / Prompt** | Split screen (Dark Prompt Window + PIP) | Exact instruction given to the tool, typed deterministically with filter/scope chips. |
| `16–19s` | **Payoff / Speed** | Centered Reaction → Centered Metrics + Receipt | Authentic reaction + real elapsed time / outcome paired with real proof. |
| `19–22s` | **Takeaway / Advantage** | Split screen (Checklist) → **Hard cut to Full-Frame Speaker** | Why this workflow wins — hard-cutting to full-frame human resets attention cleanly before the close. |
| `Last 4.0s` | **Universal End Card** | Centered Blueprint Card (no speech) | `Follow for more` · handle pill · `Thanks for watching` while ducked music swells and fades out. |

## The 10 Reusable Shot Components in `templates/index.html`

1. **`#s1` Hero Product Card (Split):** Product logo/mascot inside a Figma selection box + animated macOS pointer + dark outcome pill popping on the key metric.
2. **`#s2` Spotlight Proof Card (Centered):** Real screenshot inside a macOS browser frame with rapid push-in, dark radial vignette dimming surrounding/private lines, glowing blue focus ring on the proof number, and floating metric badges.
3. **`#s3` Workspace / Context Card (Split):** Product-in-action visual + live green-dot status pill (`● Connected`).
4. **`#s4` Native Connector Diagram (Centered):** Clean illustrative node diagram (`Tool` ── `CONNECTOR` ── `Target App`) + toggle switch. Clearly styled as a diagram, never disguised as a fake screen recording.
5. **`#s5` Dark Prompt / Terminal Window (Split):** Dark macOS window (`#111318`) with deterministic frame-based typing (driven by GSAP tween proxy, never `setInterval`) + blue scope/filter chips snapping in on spoken keywords.
6. **`#s6` Reaction / Mascot Card (Centered):** Visual mascot/avatar with a bold blue Figma speech bubble for a punchy 1–2s comedic or personality beat.
7. **`#s7` Metrics + Receipt Payoff Card (Centered):** Two bold stat tiles (`Time elapsed` + `Outcome`) above a cropped real receipt preview with dark gradient scrim and monospace verification bar.
8. **`#s8` Advantages Checklist Card (Split):** Side-by-side product visual + 3 blue-checkmark rows snapping in sequentially.
9. **`#fullcam-wrap` Full-Frame Speaker Close:** Hard cut straight from blueprint graphics to 100% raw camera footage with a subtle bottom gradient scrim and dark-backed captions for the closing takeaway line.
10. **`#endcard-wrap` Universal 4.0s End Card:** Centered Figma-bordered white card on the blueprint grid (`Follow for more`, handle pill, `Thanks for watching`).

## Evidence & Editorial Rules

- Use only real outcomes, real screenshots, and real spoken lines. Never invent numbers, testimonials, or fake app UI recordings.
- Qualify numbers honestly (e.g., distinguish a `Trash` folder total from reported freed storage).
- If the user asks to remove an off-topic ending or line on revision, strip it from **every** layer: `cuts.json`, `camera_cut`, `voice`, `captions.js`, and `index.html`.
