---
world: haus-und-hof
seededFrom: null
---

# ApartmentHunter – Design System

## The world
**Haus & Hof** – ein Leipziger Altbau: Kalkputz, Eiche, dunkelgrüne Fensterläden,
Messingbeschläge. Warme Papiertöne als Grund, tiefes Waldgrün als Hauptfarbe,
Messing als feiner Akzent, Terrakotta für Warnungen. Editorial-ruhig, aber für
dichte Arbeitsoberflächen gebaut.

## Colour
Tokens liegen in `app/app.css` (`:root` + `prefers-color-scheme: dark`).

| Role | Light | Dark |
|---|---|---|
| Ground `--bg` | `#f3eee6` Kalk | `#121713` Nachtgrün |
| Surface `--surface` | `#faf7f1` Papier | `#1a201b` |
| Surface 2 `--surface-2` | `#ede6da` | `#222a24` |
| Line `--line` | `#e2d9cb` | `#2c352d` |
| Ink `--text` | `#2a2420` | `#ede6da` |
| Muted `--muted` | `#786f63` | `#a79d8d` |
| Primary `--accent` | `#1f3d33` Waldgrün | `#7fa893` |
| Accent `--accent-2` | `#b08a4a` Messing | `#d2ae6b` |
| Soft `--accent-soft` | `#e3eae4` | `#22302a` |
| Success `--ok` | `#3e6b4f` | (soft `#1e2f26`) |
| Warning `--warn` | `#a06a2c` | (soft `#33291a`) |
| Danger `--bad` | `#a2452f` Terrakotta | (soft `#33241f`) |
| Info `--info` | `#4a6b7a` Patina | (soft `#1e2a30`) |

Ink on ground and on surfaces is body text; `--muted` only for secondary text.
Primary buttons use `background: accent; color: var(--bg)` so they stay legible
in both modes. Status colours in `app.js` (Messing, Patina, Eiche, Waldgrün,
Terrakotta, Stein) are fixed mid-tones that read on both grounds.

## Type
- Display / headings: **Source Serif 4** (variable, self-hosted, `app/fonts/`).
- UI / body: **Hanken Grotesk** (variable, self-hosted).
- Data / logs: `ui-monospace` stack (`--mono`, JetBrains Mono if installed).
- Headings use the display face at weight 500; body sits at 14px with
  `-webkit-font-smoothing: antialiased`. No text below 11px for content.

## Form & material
- Cards: 16px radius, 1px `--line` border, warm soft shadow (offset + blur).
- Controls: 9–10px radius; chips and badges are pills (99px).
- Numbers that matter (KPIs, scores) use the display face with tabular figures.
- The hero is a deep-green field with cream text and a Messing hairline inset.
- Icons are 1.9px-stroke line SVGs; no emoji as icons.
- Motion is restrained: 0.15–0.3s transitions on colour/border/transform only.

## Browser surface
Selection is Waldgrün with cream text; scrollbars thin in `--line-strong`;
focus rings are 2px Messing.

## Layout
Sidebar 252px + main column. Breakpoints at 1150px (KPIs 2-up, grids collapse)
and 820px (sidebar becomes an off-canvas drawer, topbar actions hide).

## Rules
- Preserve all functional content and flows; the world changes the look, not the product.
- No gradient text, no decorative glow, no one-sided accent bars on rounded boxes.
- White document previews (CV/Mappe) stay white – they represent paper output.
- German copy throughout, informal and direct ("Wohnungssuche starten").
