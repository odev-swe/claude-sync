---
name: claude-sync
description: The /cs browser page, a front desk key rack for two Claude Code profiles.
colors:
  rail: "#3A1E1A"
  rail-deep: "#2A1512"
  rail-ink: "#E6D6BA"
  rail-muted: "#C4AE8C"
  brass: "#B8893B"
  brass-hi: "#D3A757"
  brass-lo: "#8E6A2C"
  plate-ink: "#2A1512"
  baize: "#244A3B"
  baize-hi: "#2F5D4A"
  slip: "#F1E4CC"
  slip-2: "#E0D0B2"
  amber: "#D69A2D"
  red: "#A8352A"
  green-ink: "#1F5A43"
  ground: "#ECEEEB"
  panel: "#FFFFFF"
  line: "#D8D4CD"
  line-soft: "#E9E6E1"
  ink: "#1C1A18"
  muted: "#625B54"
  sel: "#F4ECDC"
  code: "#F3F0EA"
  ground-dark: "#15110F"
  panel-dark: "#1E1916"
  line-dark: "#3A302A"
  line-soft-dark: "#2B231F"
  ink-dark: "#ECE6DE"
  muted-dark: "#AA9F94"
  sel-dark: "#2F251D"
  code-dark: "#28201C"
  green-ink-dark: "#8FCBAE"
typography:
  headline:
    fontFamily: "Avenir Next, Avenir, -apple-system, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 600
    lineHeight: 1.2
  title:
    fontFamily: "Avenir Next, Avenir, -apple-system, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: 1.3
  search:
    fontFamily: "Avenir Next, Avenir, -apple-system, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
  body:
    fontFamily: "Avenir Next, Avenir, -apple-system, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.45
    fontFeature: "tnum"
  meta:
    fontFamily: "Avenir Next, Avenir, -apple-system, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 500
  plate:
    fontFamily: "Avenir Next Condensed, Avenir Next, Arial Narrow, sans-serif"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: 1
  label:
    fontFamily: "Avenir Next Condensed, Avenir Next, Arial Narrow, sans-serif"
    fontSize: "12px"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.12em"
  mono:
    fontFamily: "ui-monospace, SF Mono, Menlo, monospace"
    fontSize: "12px"
    fontWeight: 400
rounded:
  plate: "2px"
  tag: "3px"
  chip: "4px"
  control: "5px"
  panel: "6px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "28px"
  gutter: "32px"
  section: "56px"
components:
  rail:
    backgroundColor: "{colors.rail}"
    textColor: "{colors.rail-ink}"
    height: "72px"
    padding: "0 32px"
  brand-plate:
    backgroundColor: "{colors.brass}"
    textColor: "{colors.plate-ink}"
    typography: "{typography.label}"
    padding: "9px 14px"
  search-field:
    backgroundColor: "#FAF8F4"
    textColor: "{colors.ink}"
    typography: "{typography.search}"
    rounded: "{rounded.control}"
    height: "44px"
  segmented-control:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "6px 14px"
  segmented-control-pressed:
    backgroundColor: "{colors.rail}"
    textColor: "{colors.rail-ink}"
  copy-button:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    typography: "{typography.meta}"
    rounded: "{rounded.chip}"
    padding: "6px 10px"
  copy-button-done:
    backgroundColor: "{colors.baize-hi}"
    textColor: "#E5F0E9"
  command-chip:
    backgroundColor: "{colors.code}"
    textColor: "{colors.muted}"
    typography: "{typography.mono}"
    rounded: "{rounded.tag}"
    padding: "2px 6px"
  profile-tag-owner:
    textColor: "{colors.rail}"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "5px 7px"
  profile-tag-other:
    backgroundColor: "{colors.rail}"
    textColor: "#EAD7B3"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "5px 7px"
  profile-tag-linked:
    backgroundColor: "{colors.baize-hi}"
    textColor: "#E5F0E9"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "5px 7px"
  session-row:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    padding: "12px 16px"
  session-row-hover:
    backgroundColor: "{colors.sel}"
  rack:
    backgroundColor: "{colors.rail}"
    rounded: "{rounded.panel}"
    padding: "14px 14px 12px"
  cubby:
    backgroundColor: "{colors.baize}"
    textColor: "{colors.slip}"
    height: "40px"
    width: "84px (2 profiles), 60px (3-4), 52px (5+)"
  cubby-lit:
    backgroundColor: "{colors.baize-hi}"
  room-plate-linked:
    backgroundColor: "{colors.brass}"
    textColor: "{colors.plate-ink}"
    typography: "{typography.plate}"
  panel-card:
    backgroundColor: "{colors.panel}"
    rounded: "{rounded.panel}"
---

# Design System: claude-sync

## Overview

**Creative North Star: "The Front Desk Key Rack"**

The page is a hotel front desk. Every folder is a numbered room; each room has one cubby per profile, and a linked room's cubbies merge into one under a brass bridge. A mahogany rail with a brass rule crowns the page, the session ledger sits on a cool porcelain ground, and the key rack (mahogany board, baize-green cubbies, cream slips) is the signature object. The ledger is an index into the rack: hovering or focusing a session lights the cubby it lives in, and clicking a cubby scopes the ledger to that room.

Density is high and calm: one sans family on a four-step scale, tabular figures everywhere, mono only where text will be pasted into a terminal. Material is flat except where the rack is physical: inset cubby shadows, slips with a hairline drop, brass plates with an inner highlight. The user rejected a terminal costume, and the thesis rejects the default dev-tool dashboard: no sidebar of cards, no stat tiles, no purple accent.

The face is system Avenir Next by decision: this is a Mac-only personal tool, opened with macOS `open`, so the bundled humanist face and its Condensed cut are reliably present.

**Key Characteristics:**
- Mahogany rail (72px) with a 3px brass rule; sticky.
- Two-column desk: sessions ledger (62fr) and sticky key rack (38fr, min 340px).
- Brass means linked or selected, and nothing else.
- State is shape-coded (notch, merged cubby, bridge), never colour alone.
- Light and dark mode via `prefers-color-scheme`; the rail and rack are the same in both.

## Colors

A warm hotel-lobby palette: mahogany and brass on a cool porcelain ground, with baize green as the cubby interior.

### Primary
- **Concierge Brass** (brass): linked room plates, the scoped room plate, the brand plate, the linked bridge, the rail's bottom rule and the focus ring. Its highlight (brass-hi) is the inner edge on plates, the column headers on the rack and the lit-cubby ring; its shadow (brass-lo) outlines room numbers, command buttons and the cc tag.
- **Mahogany Rail** (rail, rail-deep): the header rail, the rack board, the pressed segment, the non-owner profile tags. Its ink (rail-ink, rail-muted) carries text on mahogany.

### Secondary
- **Billiard Baize** (baize, baize-hi): cubby interiors; baize-hi is a lit cubby, the linked tag and the Copied state. Green ink (green-ink) marks same/enabled values in the comparison tables.
- **Cream Slip** (slip, slip-2): the key slips stacked inside a cubby, and cubby counts.

### Tertiary
- **Split Amber** (amber): the split-folder corner notch, the differs-row corner notch and its tint (9 to 22% mixes). Warning text on amber tints is #8A5A12 in light, #F0C27A in dark.
- **Broken Red** (red): the "link broken" bridge only.

### Neutral
- **Porcelain Ground** (ground): page background. Dark: ground-dark.
- **Panel White** (panel): ledger, memory and profile panels, buttons. Dark: panel-dark.
- **Ledger Lines** (line, line-soft): panel borders and row dividers.
- **Desk Ink** (ink) and **Pencil** (muted): text and secondary text.
- **Selection Linen** (sel): row hover/focus, segment hover, scope chip.
- **Code Paper** (code): command chips and JSON blocks.

### Named Rules
**The Brass Is Earned Rule.** Brass fill is reserved for linked rooms and the scoped (selected) room. Every other room is a name set directly on the mahogany beside an outlined room number.

**The Shape Before Colour Rule.** State never relies on colour alone. Split is an amber corner notch on the cubby; a differing table row carries an amber corner notch; linked is one merged cubby with a brass bridge across a mahogany partition; broken is a red bridge with words.

## Typography

**Body Font:** Avenir Next (with Avenir, -apple-system, system-ui)
**Label Font:** Avenir Next Condensed (with Avenir Next, Arial Narrow)
**Mono Font:** ui-monospace (SF Mono, Menlo)

**Character:** One humanist family in two widths. The regular cut reads; the condensed cut labels, like engraving on a brass plate.

### Hierarchy
- **Headline** (600, 20px, 1.2): section titles (Sessions, Key rack, Memory, Profiles).
- **Search** (400, 16px): the search field, the empty-state title, cubby counts.
- **Body** (400, 14px, 1.45, tabular): session prompts, tables, nav, panel titles (600, 14px, 1.3), room plate names (condensed 600, 14px).
- **Label** (condensed 600, 12px, 0.06 to 0.22em, uppercase): brand plate, rack column headers, profile tags, table headers, bridge text, room numbers.
- **Meta** (500, 12px): Copy button, folder path, legend, counts in the rail, footer.
- **Mono** (12px): commands, file names, JSON. Nothing else.

### Named Rules
**The Four Steps Rule.** The scale is exactly 12 / 14 / 16 / 20px. A new size is a system change, not a local fix.

**The Mixed-Case Plate Rule.** Room plate names stay in their real case. Folder names are case-sensitive paths and uppercasing them would misstate the folder. Condensed caps are for the brand, column headers, tags and room numbers only.

**The Mono Means Paste Rule.** Monospace marks text that goes into a terminal or is a file: commands, file names, JSON.

## Layout

A 1520px max container with 32px side gutters (16px below 640px) under a sticky 72px rail (64px below 640px). The desk is a two-column grid, sessions `minmax(0,62fr)` and rack `minmax(340px,38fr)`, 32px gap. The rack sticks at 99px (rail plus rule plus air) and its list scrolls inside with a fade mask at the bottom that clears at the end. Lower sections (Memory, Profiles) start 56px below with a hairline rule and 28px top padding; memory cards flow on an auto-fill grid of min 560px, profile panels on three columns (one below 1100px).

Session rows are a fixed grid: 64px right-aligned time, 92px tag, then the body. Rack rows are `1fr repeat(N, cubby-width)` for N profiles (cubby width from the token; 52px below 640px). Spacing rhythm: 4, 8, 12, 16 for intra-component, 28 and 32 for gutters, 56 between sections.

Breakpoints:
- **Above 900px:** two columns.
- **640 to 900px:** one column; a compact rack (216px tall list) sits above the sessions; section nav hides.
- **Below 640px:** sessions list first, rack after; rows restack to tag-and-time over body.
- **Below 1100px:** rail counts hide; profile panels stack.

**The Aligned Copy Column Rule.** Command chips share one width (the longest command, `59ch` plus padding) so every Copy button lands in one aligned column. Chips truncate with an ellipsis rather than wrap.

## Elevation & Depth

Flat by default. The ledger and lower panels are bordered white sheets with no shadow. Depth exists only where the world is physical: the rack.

### Shadow Vocabulary
- **Rack lift** (`box-shadow: 0 10px 24px -14px rgba(42,21,18,.7)`): the rack board only.
- **Cubby well** (`box-shadow: inset 0 4px 7px rgba(0,0,0,.5)`): the recessed cubby interior.
- **Slip hairline** (`box-shadow: 0 1px 1px rgba(0,0,0,.35)`): each key slip.
- **Brass plate** (`box-shadow: inset 0 0 0 2px var(--brass-hi), 0 1px 2px rgba(0,0,0,.35)`): the brand plate; the linked bridge uses `inset 0 0 0 1px brass-hi, 0 2px 3px rgba(0,0,0,.4)`.
- **Search well** (`box-shadow: inset 0 1px 2px rgba(42,21,18,.18)`): the search field.

### Named Rules
**The Physical Rack Rule.** Shadows belong to rack objects (board, cubby, slip, plate). Paper surfaces stay flat and separate by hairlines.

## Shapes

Small, tight corners that step with object size: 2px room-number plates, 3px tags and chips, 4px buttons and code blocks, 5px controls, 6px panels and the rack. Cubbies and plates are square-cornered. Outlines are 1px inset rings (brass-lo) rather than borders, so outlined and filled variants share a footprint. Corner notches are CSS border triangles (13px on cubbies, 8 to 9px on tags and rows). Disclosure chevrons are a rotated 7px two-sided border. Icons are inline 16-unit SVG strokes at 1.5px.

## Components

### Buttons
- **Copy:** panel background, 1px brass-lo border, 4px radius, 6px 10px, meta type with a copy icon. Hover mixes 18% brass into the panel; active nudges down 1px. On copy it turns baize-hi with a check and "Copied" for 1.6s, announced through a live region.
- **Show all:** full-width, same border language, 5px radius, 10px padding.
- **Empty-state reset:** mahogany fill, rail-ink text, 4px radius.

### Segmented Control
- **Style:** All plus one segment per profile (short label: `cc-` dropped) in a 1px-lined 5px pill on the panel. Pressed segment is mahogany with rail-ink text (`aria-pressed`); unpressed hover is selection linen.

### Chips
- **Profile tags:** condensed caps. The owner profile is an outlined tag (brass-lo ring), every other profile a mahogany fill with its short label, linked is baize-hi fill. The owning profile appears wherever a session does.
- **Scope chip:** selection linen with a brass-lo border, the room name and a clear button.
- **Command chip:** code paper, mono 12px, selectable as a unit, fixed shared width.
- **Value pills (profiles):** enabled is green ink on a baize tint; installed/present is an outlined pill; absent is muted.

### Inputs / Fields
- **Search:** 44px, 5px radius, near-white field (#FAF8F4) on the mahogany rail in both schemes, brass-lo border, inset well, 16px type, search icon at left, `/` shortcut key at right (hidden on focus and below 640px). Escape clears.
- **Focus:** a 2px brass outline at 2px offset, everywhere.

### Navigation
- **Rail nav:** Sessions / Memory / Profiles in rail-ink, 14px; hover draws a 1px brass underline. Hidden below 900px.

### Session Row
Time right-aligned in tabular figures, profile tag, then the room number (outlined condensed plate), the folder path (parent muted, base bold), the first prompt clamped to two lines, and one command line: the chip shows `<profile> --resume <id>`, then a fixed 112px profile picker slot (a select on linked rows, an invisible placeholder elsewhere, so every Copy button stays in one column), then Copy. Hover and focus-within paint selection linen (0.18s) and light the matching cubby.

### Key Rack (signature)
A mahogany board with brass-hi condensed column headers (Folder, then one short label per profile). Each room is a button: an outlined room number and its mixed-case name, then one 40px baize cubby per profile holding up to three stacked cream slips and a count. An empty cubby is dark mahogany with an en dash. Linked rooms span every profile column as one cubby, divided by a mahogany partition between each profile and crossed by a brass "linked" bridge; the room plate fills brass. Split cubbies carry the amber notch. Search or profile filters dim non-matching rooms to 32% opacity. A legend explains the bridge and the notch, and a note points to `/cs enable`.

**The Lit Cubby Rule.** The one authored motion: when a session is hovered or focused, its cubby turns baize-hi with a 2px brass-hi ring and the slips lift 3, 5 and 7px in sequence (0.26s, ease-out `cubic-bezier(.16,1,.3,1)`). Everything else is 0.18s state feedback (0.22s for room dimming), and `prefers-reduced-motion` disables all transitions.

### Memory and Profile Panels
White 6px panels with a 14px 600 title bar. Memory groups are disclosures, open when a file differs, with an amber "merge before linking" warning. Tables use condensed caps headers, 7px 14px cells and hairline rows; differing rows get a 9% amber tint and a corner notch. Settings are a JSON disclosure in mono, one column per profile. With more than two profiles the three comparison tables stack full width.

## Do's and Don'ts

### Do:
- **Do** reserve brass fill for linked and scoped rooms (The Brass Is Earned Rule).
- **Do** pair every state colour with a shape: notch, merged cubby, bridge, or words.
- **Do** keep room plate names in their real case; condensed caps only for brand, column headers, tags and room numbers.
- **Do** stay on 12 / 14 / 16 / 20px in Avenir Next and its Condensed cut, with tabular figures.
- **Do** give command chips one shared width so the Copy buttons align.
- **Do** keep 0.18s for state feedback and let only the lit cubby's slip lift (0.26s) be authored motion.

### Don't:
- **Don't** uppercase folder names on plates.
- **Don't** use mono for anything that is not a command, file name or JSON.
- **Don't** add shadows to paper panels; depth belongs to the rack.
- **Don't** add a sidebar of cards, stat tiles or a purple accent.
- **Don't** dress the page as a terminal.
