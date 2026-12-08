# LIBOTIX design system

This project-specific system was derived from the UI/UX Pro Max `developer operations dashboard` design-system search (density 8, variance 2, motion 1) and its keyboard-navigation and React guidance. It is subordinate to R1, SECURITY and the owner brief. The tool's bright green, external font import, shadows and motion recommendations were rejected to meet that brief.

## Identity and tokens

### Visual correction R3 (2026-12-08; current)

The owner rejected the preceding visual treatment and approved this correction. `apps/web/src/tokens.css` is the current token source: dark application `#101214`, navigation `#191d21`, graph `#0e1012`, elevated surface `#20252a`, borders `#364047`, primary text `#e4e8ec` and muted teal `#8ac7b6`; light chrome retains the dark canvas. Spacing uses 4/8/12/16/24/32/48px; desktop sidebar 224px; toolbar 52px; controls minimum 34px. Typography uses local IBM Plex Sans with system fallback and monospace only for technical data. Node surfaces are neutral, with small semantic indicators. Structural edges are solid; unverified proposal edges are dashed. The canvas grid is intentionally very subtle. Sidebar icons are locally drawn; collapsed navigation uses accessible labels and native titles. Inspector resizing uses a draggable, keyboard-focusable separator. Earlier palette tables below are historical and do not override these tokens.

### R3 canvas and palette (2026-12-08)

Owner requested a black graph in both themes, more distinct semantic node colors, less copy and more deliberate spacing. The canvas stays near-black with a subtle square grid in light and dark modes; surrounding chrome uses neutral graphite or cool off-white. Muted blue denotes repository nodes, coral failed jobs, amber candidate factors and violet experiment plans, with labels so color is never the only signal. A single prominent synthetic-fixture label remains. The UI/UX Pro Max `developer graph dashboard` and `color contrast dark` searches informed the hierarchy and contrast checks; bright green and remote fonts were not adopted. See `apps/web/src/workbench.css` for the applied R3 tokens.

### R2 investigation canvas (2026-12-08)

The owner supplied developer-tool and CI graph references and requested a more detailed relationship graph with a subtle grid and a wider, meaningful palette. Use the grid only on the investigation canvas. Differentiate synthetic repository nodes in muted blue, failure nodes in muted rust, candidate factors in amber and experiment plans in teal; names and status text remain authoritative alongside color. Dashed edges represent unverified candidate relationships. The investigation view is a labeled synthetic fixture until live integration is qualified. The R2 design-system search again recommended a dense shell, visible focus and low motion; its neon and external-font suggestions remain rejected. The reference sites informed interaction patterns, not copied layouts.

Evidence first: structured information, explicit uncertainty, traceable decisions and no decoration that implies verification. Use IBM Plex Sans when locally available, then Segoe UI and sans-serif; use JetBrains Mono when local, then Consolas/monospace. Never load remote fonts without approval. Normal text must meet 4.5:1 contrast and meaningful controls 3:1. Information must not rely on color alone.

| Token | Light | Dark | Purpose |
|---|---|---|---|
| background | #f5f4f0 | #192220 | work surface |
| surface | #fbfaf7 | #222d2a | panels |
| text | #242d2d | #edf1ec | primary text |
| muted | #68726f | #b0bcb4 | supporting text |
| border | #d9ded8 | #46534d | separation |
| accent | #39786e | #8bc9b7 | navigation and emphasis |
| quiet surface | #e9f1eb | #2a4038 | information |

Status colors must have corresponding written status and icon/shape where useful. Never represent an unverified proposal as verified. Spacing uses 4/8/12/16/24/32/48px; one-pixel borders and 3px control radii. No decorative shadows, gradients, glow, glass or neon. Compact data tables, split panes and timelines replace card collections.

## Components and behavior

Use native labeled controls, visible keyboard focus, deliberate tab order and touch-friendly targets where feasible. Links navigate; buttons act; disabled controls explain why. Inputs have visible labels and nearby errors. Tables have headers, truncation with accessible full values, and pagination or measured virtualization for large data. Tooltip content is also available by focus and does not hide essential information. Dialogs trap focus, close on Escape when safe and restore focus. Tabs expose selected state and keyboard interaction. Loading uses labeled skeletons; success-empty, failure, denied, stale and unavailable are distinct. Provide explicit retry only when a supported operation exists.

The navigation shell stacks at smaller widths without blocking zoom or horizontal keyboard access. Both themes use the same semantic tokens and must be checked independently. Respect reduced-motion; motion is optional and never a prerequisite for understanding. Diagrams use selectable nodes and textual alternatives; candidate links must never suggest verified causality. Log and model output render as text, never executable HTML. Recovery is a proposal until independent RP-R1 verification and human review.

## Scope and review

`FRONTEND-INVENTORY.md` contains the screen, interaction, wireframe and contract mapping. `apps/web/src/styles.css` is the current S01 token implementation. Later controls are design intent, not implemented or authorized operations. Review contrast, zoom, keyboard, viewport sizes, long data and errors using actual rendered output before promoting a screen.
