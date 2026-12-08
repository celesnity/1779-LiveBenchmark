---
name: 1779 Live Benchmark
description: Public model leaderboards from 1779 Lab, in the celesnity.com blueprint world.
colors:
  night: "#071735"
  night-soft: "#0a2048"
  night-raised: "#0d2856"
  void: "#03060c"
  ice: "#9ec1ff"
  model-1: "#5a9cf2"
  model-2: "#e2733a"
  model-3: "#2fb37a"
  model-4: "#d468c8"
  heat-0: "#252f6e"
  heat-33: "#2a66c2"
  heat-67: "#4fcdbb"
  heat-100: "#fff0b3"
  cobalt: "#174de0"
  cobalt-ink: "#1240c0"
  signal-red: "#ff3b30"
  accent-display: "#e8291f"
  accent-on-paper: "#c4211a"
  paper: "#eceef3"
  paper-raised: "#f7f8fa"
  card: "#ffffff"
  cell-ground: "#eef1f7"
  ink: "#071735"
  prose-ink: "#1d2940"
  muted: "#545b6b"
  faint: "#646b7a"
  other-model: "#8a93a6"
  line: "rgba(7, 23, 53, .16)"
  line-soft: "rgba(7, 23, 53, .08)"
  line-light: "rgba(247, 248, 250, .24)"
  on-night: "#f7f8fa"
  on-night-muted: "#b9c3d9"
  code-text: "#e7ecf8"
typography:
  display:
    fontFamily: "'Inter Variable', Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(2.25rem, 3.9vw, 3.5rem)"
    fontWeight: 300
    lineHeight: 1.02
    letterSpacing: "-0.04em"
  display-home:
    fontFamily: "'Inter Variable', Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(2.5rem, 5.2vw, 4.75rem)"
    fontWeight: 300
    lineHeight: 1.02
    letterSpacing: "-0.04em"
  display-accent:
    fontFamily: "'Libre Caslon Display', Georgia, serif"
    fontSize: "1.06em"
    fontWeight: 400
    letterSpacing: "-0.015em"
  headline:
    fontFamily: "'Inter Variable', Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(1.75rem, 2.4vw, 2.25rem)"
    fontWeight: 300
    lineHeight: 1.1
    letterSpacing: "-0.03em"
  title:
    fontFamily: "'Inter Variable', Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  body:
    fontFamily: "'Inter Variable', Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
    fontFeature: "'cv11', 'ss01'"
  prose:
    fontFamily: "'Inter Variable', Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.7
  label:
    fontFamily: "'Inter Variable', Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.25
  data:
    fontFamily: "'Inter Variable', Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    fontFeature: "'tnum'"
  caption:
    fontFamily: "'Inter Variable', Inter, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.6875rem"
    fontWeight: 400
  mono:
    fontFamily: "'JetBrains Mono Variable', 'SF Mono', Menlo, Consolas, monospace"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.65
rounded:
  cell: "3px"
  focus: "4px"
  inset: "12px"
  surface: "14px"
  card: "16px"
  pill: "999px"
spacing:
  xs: "0.25rem"
  sm: "0.5rem"
  md: "0.75rem"
  lg: "1rem"
  xl: "1.5rem"
  2xl: "2.5rem"
  section: "4.5rem"
  section-mobile: "3rem"
components:
  pill-solid:
    backgroundColor: "{colors.on-night}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    height: "2.75rem"
    padding: "0 1.25rem"
  pill-solid-hover:
    backgroundColor: "{colors.signal-red}"
    textColor: "{colors.ink}"
  pill-ghost:
    backgroundColor: "rgba(4, 16, 44, .62)"
    textColor: "{colors.on-night}"
    rounded: "{rounded.pill}"
    height: "2.75rem"
    padding: "0 1.25rem"
  pill-ghost-hover:
    backgroundColor: "{colors.signal-red}"
    textColor: "{colors.ink}"
  pill-ink:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.card}"
    rounded: "{rounded.pill}"
    height: "2.75rem"
    padding: "0 1.25rem"
  pill-ink-hover:
    backgroundColor: "{colors.cobalt}"
    textColor: "{colors.card}"
  pill-line:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    height: "2.75rem"
    padding: "0 1.25rem"
  segmented-option-on:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.card}"
    rounded: "{rounded.pill}"
    height: "2.125rem"
    padding: "0 1rem"
  segmented-option-off:
    backgroundColor: "{colors.card}"
    textColor: "{colors.muted}"
    rounded: "{rounded.pill}"
    height: "2.125rem"
    padding: "0 1rem"
  rail-link-current:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "0.375rem 0.75rem"
  rank-badge:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.muted}"
    rounded: "{rounded.pill}"
    size: "1.75rem"
  rank-badge-leader:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    size: "1.75rem"
  heat-cell:
    backgroundColor: "{colors.cell-ground}"
    textColor: "{colors.ink}"
    typography: "{typography.data}"
    rounded: "{rounded.cell}"
    height: "3.75rem"
    width: "2rem"
  sheet:
    backgroundColor: "{colors.card}"
    rounded: "{rounded.inset}"
  sheet-bar-focus:
    backgroundColor: "{colors.cobalt}"
    height: "12px"
  sheet-bar-other:
    backgroundColor: "{colors.other-model}"
    height: "12px"
  sheet-flag:
    backgroundColor: "{colors.card}"
    textColor: "{colors.muted}"
    rounded: "{rounded.pill}"
    padding: "0.125rem 0.5rem"
  sheet-flag-warn:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "0.125rem 0.5rem"
  title-block:
    textColor: "{colors.cobalt-ink}"
    typography: "{typography.caption}"
  disclosure-pill:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "0.625rem 1.125rem"
  matrix-frame:
    backgroundColor: "{colors.card}"
    rounded: "{rounded.surface}"
  panel:
    backgroundColor: "{colors.card}"
    rounded: "{rounded.surface}"
    padding: "1.25rem 1.25rem 1rem"
  status-note:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.muted}"
    rounded: "{rounded.inset}"
    padding: "0.875rem 1.125rem"
  code-block:
    backgroundColor: "{colors.night-raised}"
    textColor: "{colors.code-text}"
    typography: "{typography.mono}"
    rounded: "{rounded.inset}"
    padding: "1rem"
---

# Design System: 1779 Live Benchmark

## Overview

**Creative North Star: "The Blueprint Ledger"**

The site is the celesnity.com blueprint world put to work as an instrument. A void band (near-black) carries the claim, the release facts and the actions over a generative particle field, on the home page and on every release page; the ranking starts in the matrix below. On a release page the whole data run stays on void (the section rail, Every topic, Findings and Areas), and every number in it is drawn in ice and white as points; paper takes over at Methodology. On paper the working ground is calm, cool and flat so that the only saturated thing in view is data: cobalt fills, cobalt heat, a cobalt chevron on the sorted column. Red marks rank one: the leader's ring in the matrix is the only red in the data, and on night or void red sets only the h1's italic word.

Density is researcher-grade. A release page opens on a single wide matrix with pinned rank and model columns, a score bar with its interval, three core metrics and every topic as a heat-shaded column, read in one sweep; the findings and six area sheets follow. Type is Inter Variable throughout, light at display sizes with tight negative tracking, regular and semibold in the table, tabular everywhere a number appears. Libre Caslon Display italic is the world's single voice of warmth, used for one word in a heading and nowhere else.

The system rejects decoration that does not carry measurement: no stat cards, no gradient fills on data, no shadows on paper, no opacity tricks for state.

**Key Characteristics:**
- Navy night band above, cool paper below; night returns only for the CLI and cite sections, and the footer opens in night.
- Table first: on a release page the first thing under the hero is the ranked matrix, not a summary of it.
- Cobalt is the data colour; red is a locus, never a fill on paper.
- Pills for every control; 14px soft rectangles for every container of data.
- Flat surfaces separated by hairlines at 8% and 16% navy.
- Tabular numerals on every number, from hero facts to heat cells.

## Colors

A two-ground palette: deep navy night and cool blue-grey paper, with cobalt for data and a rationed red.

### Primary
- **Blueprint Cobalt** (cobalt): score-bar fills, the heat ramp, chart point strokes, sort chevrons, focus rings, text selection, and the ink-pill hover. The one colour that means "measured value".
- **Deep Cobalt Ink** (cobalt-ink): cobalt as text on paper: text links, prose links, hovered and sorted header labels, the crosshair column label. Passes 7.8:1 on paper-raised.

### Secondary
- **Signal Red** (signal-red): hover fill for controls on the night band only (solid and ghost pills, the header CTA, the code-block Copy button), always with ink text. Inherited from the blueprint theme.
- **Display Red** (accent-display): the Libre Caslon italic word inside a night-band h1. Large text only (4.0:1 on night).
- **Paper Red** (accent-on-paper): the leader's 2px ring on the rank badge in the matrix. That ring is the paper locus, so the charts and the area atlas carry no red; the atlas warning flag is ink. The only red allowed on paper (5.9:1 on white).

### Neutral
- **Night** (night): hero band, night sections, header, footer, theme-color. Also the ink value for text on paper.
- **Night Soft / Night Raised** (night-soft, night-raised): night-raised is the code-block surface inside night sections.
- **Paper Raised** (paper-raised): the page body ground.
- **Paper** (paper): methodology section ground, rail-link and rank-badge fills, status note, empty score-bar track.
- **Card White** (card): matrix frame, panels, release cards, header cells, pill-line and segmented grounds.
- **Cell Ground** (cell-ground): the zero point of the heat ramp and the dimmed state of every heat cell.
- **Muted Slate** (muted): secondary text on paper and inactive control labels.
- **Faint Slate** (faint): units, interval text, footnotes, topic n counts, chart leader lines. Kept at this value so it holds 4.7:1 even on cell ground.
- **Other-Model Grey** (other-model): bars and dots for the models that are not highlighted, in the area sheets. A graphic mark only, never text.
- **Prose Ink** (prose-ink): long-form method body copy.
- **Hairlines** (line, line-soft, line-light): line for frames and header undersides; line-soft for row rules and the rail border; line-light for every rule and border on night.
- **On-Night / On-Night Muted** (on-night, on-night-muted): primary and secondary text on night. code-text is the code foreground on night-raised.

### Named Rules
**The Heat Ceiling Rule.** A heat cell is cobalt mixed into cell ground at value × 0.62, so the darkest cell is 62% cobalt and navy ink text on it still passes 5.4:1. Never raise the ceiling, never switch the cell text to white, never use a second hue.

**The Red Marks Rank One Rule.** In the data, red is the matrix leader ring and nothing else (accent-on-paper on paper, signal red on void); chart points, atlas flags and warnings stay ink, cobalt or ice. On night, display red sets the h1's one italic word and nothing else. Signal red exists only as a hover fill on night controls.

**The Leave In A New Tab Rule.** Any link to another site (Hugging Face, the release report, GitHub, uv, celesnity.com) opens in a new tab with rel noopener; links within the site, including section anchors and matrix sort links, stay in place. The layout script applies it, so Markdown links follow it too.

**The Void And Ice Rule.** Near-black (void, #03060c) replaces night for the hero on the home page and on release pages, which carries the particle field, and for a release page's whole data run: the section rail, Every topic, Findings and Areas. On void, data is never cobalt: chrome and keys are ice (#9ec1ff) and white, and colour has two jobs that never swap (see The Two Colour Jobs Rule); marks are drawn as points (stippled bars, point clouds around dots), and every data point stays at its exact value with the cloud as decoration around it. Each of those sections carries the `.void` class, which re-points the shared tokens (card, paper, paper-raised, ink, muted, faint, line, cell-ground, cobalt), so panels, tables and controls follow without their own rules; two void sections in a row drop the rule between them.

**The Two Colour Jobs Rule.** On void, colour does exactly two jobs. Identity: each model keeps one hue everywhere (blue #5a9cf2, orange #e2733a, green #2fb37a, orchid #d468c8), assigned in the release's result order and never by rank, set in lib/palette.ts and handed to marks as --m. The four were checked as a set on the #0a1120 panel with every pair in play: all sit in the dark lightness band (OKLCH L 0.48–0.70), clear 3:1, and pass the normal-vision floor; the closest colour-blind pair (orchid and blue, deutan ΔE 7.6) is legal only because every model is always named beside its mark. A fifth model gets slate (#7d8cab), never a recycled hue. Magnitude: every score cell takes the heat ramp, indigo #252f6e → blue #2a66c2 → teal #4fcdbb → pale gold #fff0b3, mixed in OKLab on a rising lightness line by the cell's own value (0–100%). It is deliberately multi-hue, so it is read with its numbers printed on top and never alone. A model colour never fills a score cell, and the ramp never marks a model.

**The Cobalt Means Data Rule.** Cobalt is reserved for values, sort state, links, focus and the highlighted model. Do not use it for decoration, section grounds or headings.

**The Highlight Rule.** When one model is picked out, it alone takes cobalt; every other model drops to other-model grey. The highlighted model's name and value go ink 600, the rest stay muted.

## Typography

**Display Font:** Inter Variable (with Inter, ui-sans-serif, system-ui)
**Accent Font:** Libre Caslon Display, italic (with Georgia)
**Mono Font:** JetBrains Mono Variable (with SF Mono, Menlo, Consolas)

All three are self-hosted through Fontsource; their licences ship in web/public/licenses.

**Character:** A light, tightly tracked grotesque that reads as engineering drawing, with one Caslon italic word that gives the page's h1 its human emphasis.

### Hierarchy
- **Display** (300, clamp(2.25rem, 3.9vw, 3.5rem), 1.02, -0.04em): release title in the night band. The home hero uses display-home (up to 4.75rem, max 16ch).
- **Display Accent** (Caslon italic 400, 1.06em, -0.015em): one word inside the night-band h1, in display red. A release page uses it there and nowhere else; its section headlines are plain Inter. The home page also sets one word in its night quickstart headline, in on-night.
- **Headline** (300, clamp(1.75rem, 2.4vw, 2.25rem), 1.1, -0.03em): section titles (Six areas, Every topic, Findings, Method, Run it yourself, Cite, Benchmarks). 1.5rem at 720px and below.
- **Title** (600, 1rem, -0.01em): panel headings, balanced; model names use 600 at 0.9375rem. Area sheet titles run 500 at 1.0625rem, -0.015em.
- **Body** (400, 1rem, 1.55, cv11 + ss01): default running text. Ledes run 1.0625rem on night at max 40rem.
- **Prose** (400, 1rem, 1.7, max 40rem): method article; h2 at 400/1.5rem, h3 at 600/1.0625rem.
- **Label** (500, 0.8125rem, 1.25): matrix header buttons; vertical topic labels at 500/0.75rem.
- **Data** (400, 0.8125rem, tabular): matrix body; scores at 600/1.0625rem; heat values 0.75rem, 600 when ≥55, 700 when best.
- **Caption** (400, 0.6875rem): topic n.
- **Mono** (400, 0.8125rem, 1.65): code blocks and inline code.

### Named Rules
**The Tabular Rule.** Every number on the site sets in tabular figures: hero facts, matrix, readout, chart labels, chart value lists, mini-board.

**The One Italic Word Rule.** A heading gets at most one Caslon italic word, and a release page has exactly one, in its h1. Caslon never sets a sentence, a label, a number or a paper section headline.

**The Pretty Wrap Rule.** Paragraphs, list items and figcaptions wrap with text-wrap: pretty; headings balance. Footnotes and chart footers hold to 75ch, ledes and prose to 40rem.

## Layout

One frame, min(1480px, 100vw − 48px), centred; 100vw − 32px at 720px and below. Sections stack full-bleed: header and hero band on void, a sticky section rail (3rem, solid void; it reads Every topic · Findings · Areas · Methodology · Run it · Cite), then the matrix, Findings and the area atlas, all on void, then paper sections separated by a line-soft top rule, then the CLI and cite sections on void (`.night-void`: code panels #0a1120 with ice hairlines; the home page's quickstart uses the same), then the celesnity.com footer.

Both heroes are a single column of copy on the left over the full-bleed particle field, at least clamp(24rem, 46vh, 32rem) tall (34rem at 720px and below). The field sits right of the copy on desktop and below it on phones.

The area atlas is a three-column grid of sheets with 1rem gaps, two columns below 1240px and one below 720px. Its controls (metric segmented control, Highlight select, Order select) sit in one wrapping row directly above the grid, with no key line; reordering moves the list items themselves so reading order follows the visual order.

Secondary sections use a two-column split: a heading column of minmax(15rem, 21rem) and a content column, 2.5rem × 4rem gaps; the method heading column is sticky under the rail. The split collapses to one column at 1100px, where the header nav also hides.

The matrix scrolls horizontally inside its frame, with rank (3rem) and model (12rem, 9.5rem on phones) pinned left and a white edge fade while more columns sit off to the right. Its minimum width is 86.75rem, 98.25rem with all metrics. At 720px and below the three core metric columns move behind "All metrics", the segmented control fills the width, and the readout becomes screen-reader-only. At 720px the area-sheet bar rows narrow their name column to 7.5rem. Charts redraw at their panel's real width: below 560px ranked bars, dumbbells and topic rows put each name on its own line above its marks, and the scatter drops its value labels for a value list beneath. Chart panels stack to one column at 960px and below; ranking tabs wrap; the frontier keeps its labels clear of the points and draws a 1px faint leader line back to any label it had to move. Chart tables scroll sideways with a pinned model column and the same white edge fade as the matrix.

Section rhythm is 4.5rem vertical (3rem on phones); the atlas sits tighter at 1.5rem top, and the matrix section that follows opens with a line-soft rule and a full 4.5rem (3rem on phones). Inline gaps run 0.25 / 0.5 / 0.625 / 0.75 / 1 / 1.5rem.

## Elevation & Depth

Flat. Depth comes from the two grounds (night over paper), from white cards on paper-raised, and from hairlines. The only box-shadows are inset strokes that act as borders: the leader ring (inset 2px, red) and the pinned model column's right rule (inset −1px line-soft). The sticky rail is solid void, with no shadow. Neither hero carries raster art: the particle field is drawn on a canvas and fades out under the copy through a mask.

### Named Rules
**The Inset-Only Rule.** Shadows exist only as zero-blur strokes that mark state or a boundary, always inset. No drop shadows anywhere.

**The Dim By Ground Rule.** The crosshair steps cells back by swapping their fill to cell ground and their text to muted, never by opacity, so every dimmed value stays legible.

## Shapes

Two shape families. Every control is a full pill (999px): CTAs, header CTA, segmented control and its options, the All metrics toggle, the select, rail links, tags, Copy buttons. Every container of data is a soft rectangle: 14px for the matrix frame and chart panel, 16px for release cards, 12px for area sheets, code blocks, status notes and the mini-board, 3px for heat cells and strip cells, 4px for focus rings, checkboxes and the rounded data end of every bar. Bars are square at the baseline. Rank badges are circles. Sort chevrons are drawn 12px SVG strokes (1.8 width, round caps) used as a mask in cobalt. Hairline borders are 1px throughout.

## Components

### Buttons (pills)
Quietly confident, all pill-shaped, 2.75rem tall (2.5rem in the matrix bar and on phones), 500 weight at 0.9375rem.
- **Solid (on night):** on-night ground, ink text. Hover fills signal red.
- **Ghost (on night):** 58% white hairline over night at 62%, on-night text. Hover fills signal red with ink text.
- **Ink (on paper):** ink ground, white text. Hover goes cobalt.
- **Line (on paper):** white ground, line border, ink text. Hover darkens the border to ink.
- **Motion:** every pill lifts 1px on hover over 0.25s with the house ease, cubic-bezier(0.16, 1, 0.3, 1); colour changes take 0.2s.
- **Focus:** 2px cobalt outline, 3px offset.

### Segmented control and toggle
- **Segmented:** white pill track with a line border and 3px inset; the checked option fills ink with white text, others are muted and go ink on hover.
- **Toggle:** a line-bordered pill with a 0.875rem rounded checkbox drawn in CSS; checked turns the border and box ink with a drawn white tick.

### Disclosure pill

### Navigation
- **Header:** night bar, Celesnity orbit mark and Helvetica Neue wordmark (the brand lockup), a hairline, then the site name in on-night muted. Centre nav links are pills that take a 10% white fill on hover. The 1779 Lab CTA is a ghost pill with a drawn arrow.
- **Section rail:** sticky, translucent paper; muted links become ink on a paper pill when hovered or current. The current link follows the section in view.

### Cards / Containers
- **Matrix frame and panel:** white, 1px line border, 14px radius, no shadow.
- **Release card:** white, 16px radius, 2rem padding, holding copy and a mini-board on paper-raised.
- **Status note:** night-raised ground, 12px radius, no border; lives in Run it, never beside the matrix.

### Particle field (hero)
A canvas behind the hero copy on the home page and on release pages (components/ParticleField.astro, noise in lib/noise.ts). About ten thousand ice-blue and white points trace a seeded 3D simplex-noise surface in perspective: its rows read as wave lines spaced evenly on screen, points on height bands brighten into topographic contours, a soft rise sits at the focal point with a few faint glow sprites (no bloom, no connecting lines), and roughly a thousand dust grains drift above in a slow noise flow. Nearer points are larger and brighter; the pointer shifts the camera a little for parallax. It runs at about 30 fps, pauses off screen and in hidden tabs, draws one still frame under reduced motion, and fades out under the copy through a mask (to the right on desktop, downwards on phones). The header turns void on pages that carry it.

### The data run on void
Panels are #0a1120 with ice hairlines at 14%; the tool row is #0d1628. Bars fill with a 4px two-dot stipple pattern (a denser, brighter one on hover) over a faint track; dots carry an 18–24 point cloud that drifts a pixel or two and stops under reduced motion; bars, dots, rings and clouds take the model's colour, and a mark with no model (the question mix) falls back to ice and white; the frontier is a dotted ice line. Checked tabs and segments fill ice with void text. The question-mix bars use the same stipple as a CSS dot grid.

In the matrix, each model name carries an 8px dot in its colour, its score bar is a 3px dot grid in that colour and its interval a white-edged band of the same colour at 22%. Heat cells (matrix, area table and atlas strips) are filled on the heat ramp by value with a 4px dot screen 20% lighter than the fill; text is white below 38% and void from 38% up (a step, set in CSS from --v); an empty cell stays bare and a strip cell under five questions stays on the panel. Atlas bars are 3px dot grids in each model's colour, at 50% opacity except for the highlighted model. Chart bars use a per-model stipple pattern (pc-m0 to pc-m3, with a denser -hi pattern on hover); dots, rings, dumbbell links (45%) and point clouds take the model colour. Head-to-head cells that clear zero are tinted with the ramp's teal at 22%. The weakest-area flag is outlined in ice. The leader's rank ring is signal red.

### Footer
The celesnity.com footer, ported without its motion: the world-model photograph (public/footer/world-model.jpg) behind a wash that opens in night at the top and darkens at the foot; a frosted-glass pane (paper-raised at 72%, 18px blur, 22px radius, white 60% border) holding the Celesnity lockup, one intro line, the contact (serif mail link, GitHub) and three link columns, with the policies and the licence line along its foot; the floor row in white (notice, London hour with a cobalt live dot, X and LinkedIn marks); and the Celesnity wordmark cut by the page's foot in overlay blend. Every word and link lives in src/lib/footer.ts; external links carry ↗. The pane stacks at 1080px, the columns go two-up at 820px.

### Area sheet (signature)
One drawing sheet per area, in the atlas grid. White, 1px line border, 12px radius, no shadow.
- **Head:** the area name (500, 1.0625rem), then a muted tabular meta line (scored questions, of total when partial, and topic count) that may end in a flag pill.
- **Flags:** a muted line pill reads "Tied lead"; when the area is the weakest for two or more models, the pill goes ink with an ink border and 500 weight ("Weakest area for k of n models"). Never red.
- **Bars:** one 12px bar per model on a cell-ground track, square at the start, 4px at the data end; name, track, value in a 8.5rem / 1fr / 3.75rem row. The highlighted model is cobalt with ink 600 name and value; the others are other-model grey with muted text. Widths animate over 380ms on the house ease.
- **Topic strip:** the highlighted model's score on each topic in the area as 1.75rem heat cells with 2px gaps, on the matrix ramp. Each cell links to the matrix sorted by that topic (and metric when not the default). Hover draws a 1.5px inset ink ring. Topics under five questions are faint text on white with a line ring; missing scores are a faint dash on white, as in the matrix.

### Results matrix (signature)
- **Pinned columns:** rank badge (paper circle, muted numeral; the leader gets a white fill and the paper-red ring) and model name with provider and a Baseline tag pill.
- **Bar and labels:** two radios (Whole questions, Answer parts) and the All metrics toggle; the hover readout sits at the right end of the same row and is empty at rest. No legend, no instruction line, no result sentence (the hero already states the ranking). One footnote line under the frame: "95% Wilson intervals. How we score", linking to Method. Count metrics render as count / total · percent (40 / 448 · 8.9%), the total and percent in faint. The CSV download lives in Cite, not in the matrix bar.
- **Score cell:** percentage at 600, the fully correct count in muted, a 6px paper track with a cobalt fill and an ink-bracketed 95% Wilson interval, and the interval in caption text.
- **Heat cells:** 2rem × 3.75rem, 1.5px gutters, 3px radius, ramp per the Heat Ceiling Rule. Best in topic is 700 weight; every other cell is 400. No result is a faint dash on white.
- **Group row:** a muted 0.75rem row above the headers: "Overall" over the overall columns (its span follows the columns showing) and "By topic · numeric check" over the topic columns. This row carries the judged/numeric split; nothing else repeats it.
- **Headers:** sortable buttons with a name and a faint direction arrow (↑ higher is better, ↓ lower is better); metric names wrap to two lines. Topic headers set vertically with their n beneath. The sorted header shows a cobalt chevron; sort state goes to the URL.
- **Crosshair:** pointing at a cell lights its row and column and dims the rest by ground; the readout names model, topic, n and value. Pointing at a score cell reads its 95% interval, which is otherwise only drawn as the whisker. Focusing a model names its two strongest and two weakest topics, excluding topics with fewer than five questions. Focusing a topic header reads the column.
- **Sort motion:** rows slide to their new order in 380ms on the house ease; skipped under reduced motion.

### Charts
The Findings section: six panels in a two-column grid (wide panels span both), all open by default: the partial-credit gap, the accuracy-versus-time frontier (log scale on by default), the response-time spread, rankings on every metric, then head to head beside the question mix. No disclosure hides charts; a panel that only repeats the matrix or the atlas is cut, not tucked away. Each panel is a white 14px panel with the same chrome: a header whose 600 title states the finding, computed from the data (the frontier title recomputes when its axes change), a muted one-line subtitle naming the chart, and a faint tabular stamp on the right; a paper-raised tool row (ink tab pills, the segmented control, pill selects, the checkbox toggle); the plot; and a footnote strip in faint 0.75rem that states method and caveats, with a "Data table" disclosure where marks would otherwise be the only route to the values.
- **Marks:** bars are cobalt, at most 18px thick, square at the baseline with a 4px rounded data end, on a cell-ground track; value at the tip in ink 600. Points are filled cobalt 12px dots with a 2px card ring; a second series is an ink ring on card (hollow), joined to the first by a 2px ink line at 28%. Intervals are 1.5px ink whiskers with end caps. De-emphasised models in the topic profile are #8a93a6 dots; the highlighted model is cobalt.
- **Chrome:** line-soft hairline grid, faint 11px tick labels with units, ink 600 names, faint sub-labels, 1px faint leader lines from a displaced label back to its point. Text never takes the series colour. No corner captions inside the plot. No red, no shadows; the only motion is the ranked bars sliding to their new order in 380ms on the house ease when the metric tab changes.
- **Tooltips:** a night pill with the value first (600, tabular), then the model, then a muted note; shown on hover and keyboard focus, never the only route to a value.
- **Tables:** the head-to-head table shades cells whose 95% interval clears zero (cobalt 16% when ahead, cell ground when behind) and outlines the rest, with true minus signs.
- **Honesty:** every derived figure (area pooling, Newcombe differences, the frontier) states its rule in the panel's or section's footnote.

### Code block
Night-raised ground, line-light border, 12px radius; a header strip with the label in muted on-night and a pill Copy button that fills signal red on hover; mono body with horizontal scroll.

## Do's and Don'ts

### Do:
- **Do** shade topic cells by mixing cobalt into cell ground at no more than 62%, with navy ink text.
- **Do** keep red to rank one: the matrix leader ring (signal red on void, accent-on-paper on paper); display red for the h1 italic word on night or void.
- **Do** serve the newest version of a benchmark at /benchmarks/<id>/; its versioned URL redirects there, older versions keep /benchmarks/<id>/<version>/, and result files (results.csv, results.json) always stay under the versioned path.
- **Do** dim non-focused cells by swapping to cell ground and muted text.
- **Do** set every number in tabular figures.
- **Do** use faint (#646b7a) as the lightest text value on paper, and never on a ground darker than cell ground.
- **Do** compute and label any interval shown, as the site does with its 95% Wilson intervals.
- **Do** leave topics with fewer than five questions out of strongest and weakest readouts.
- **Do** use pills for controls and 12–16px soft rectangles for containers.
- **Do** draw icons and chevrons as inline SVG strokes.
- **Do** title a chart with the finding it shows, computed from the data, and name the chart in the subtitle.
- **Do** give a highlighted model cobalt and drop every other model to other-model grey (#8a93a6).

### Don't:
- **Don't** use opacity to dim data, or white text on heat cells.
- **Don't** put display red or signal red on paper, or use red as a fill for data, a chart point or a warning flag.
- **Don't** add drop shadows; depth is ground, hairline and inset stroke.
- **Don't** add stat cards, a separate topic table or a second accent hue beside the matrix.
- **Don't** set more than one Caslon italic word in a heading, put Caslon in a paper section headline, or set it at body or label size.
- **Don't** use system fonts for display type; Helvetica Neue is the brand wordmark only.
