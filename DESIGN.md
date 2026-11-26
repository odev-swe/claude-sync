---
name: claude-sync
description: The /cs browser page and settings editor, a calm developer-tool console for Claude Code profiles.
colors:
  canvas: "#FAFAFA"
  surface: "#FFFFFF"
  hover: "#F5F5F5"
  line: "#EAEAEA"
  line-strong: "#D4D4D4"
  ink: "#171717"
  muted: "#666666"
  faint: "#737373"
  code: "#F5F5F5"
  accent: "#006BFF"
  accent-soft: "color-mix(in srgb, #006BFF 10%, transparent)"
  green: "#0B6E2F"
  amber: "#925700"
  red: "#D93036"
  grey: "#8F8F8F"
  primary: "#171717"
  on-primary: "#FFFFFF"
  canvas-dark: "#0A0A0A"
  surface-dark: "#111111"
  hover-dark: "#1A1A1A"
  line-dark: "#262626"
  line-strong-dark: "#3A3A3A"
  ink-dark: "#EDEDED"
  muted-dark: "#A1A1A1"
  faint-dark: "#8A8A8A"
  code-dark: "#1A1A1A"
  accent-dark: "#3B8EFF"
  accent-soft-dark: "color-mix(in srgb, #3B8EFF 16%, transparent)"
  green-dark: "#3CC46F"
  amber-dark: "#F5A524"
  red-dark: "#FF5A5F"
  grey-dark: "#7A7A7A"
  primary-dark: "#EDEDED"
  on-primary-dark: "#0A0A0A"
typography:
  headline:
    fontFamily: "-apple-system, SF Pro Text, BlinkMacSystemFont, Segoe UI, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.02em"
  title:
    fontFamily: "-apple-system, SF Pro Text, BlinkMacSystemFont, Segoe UI, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: 1.5
  body:
    fontFamily: "-apple-system, SF Pro Text, BlinkMacSystemFont, Segoe UI, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  body-sm:
    fontFamily: "-apple-system, SF Pro Text, BlinkMacSystemFont, Segoe UI, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "-apple-system, SF Pro Text, BlinkMacSystemFont, Segoe UI, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.5
  mono:
    fontFamily: "ui-monospace, SF Mono, SFMono-Regular, Menlo, monospace"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.6
rounded:
  xs: "4px"
  sm: "6px"
  md: "8px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  2xl: "32px"
  3xl: "48px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "32px"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "32px"
  button-secondary-hover:
    backgroundColor: "{colors.hover}"
  input-search:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "0 36px 0 34px"
    height: "32px"
  select:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 30px 0 10px"
    height: "32px"
  select-profile:
    backgroundColor: "{colors.surface}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.sm}"
    height: "32px"
    width: "116px"
  tab:
    textColor: "{colors.muted}"
    typography: "{typography.body}"
    padding: "6px 10px 12px"
  tab-active:
    textColor: "{colors.ink}"
  count-pill:
    backgroundColor: "{colors.hover}"
    textColor: "{colors.muted}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "0 7px"
  badge:
    backgroundColor: "{colors.hover}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "0 8px"
    height: "22px"
  badge-linked:
    textColor: "{colors.green}"
    rounded: "{rounded.pill}"
  card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.md}"
  list-row:
    backgroundColor: "{colors.surface}"
    padding: "12px 16px"
  list-row-hover:
    backgroundColor: "{colors.hover}"
  snippet:
    backgroundColor: "{colors.code}"
    typography: "{typography.mono}"
    rounded: "{rounded.sm}"
    height: "32px"
  toast:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.md}"
    padding: "10px 14px"
---

# Design System: claude-sync

## Overview

**Creative North Star: "The Quiet Console"**

claude-sync is a developer-tool console executed to the category standard, at the craft level of the Vercel dashboard. Data and status carry the page; nothing else does. The ground is white panels on a near-white canvas, ruled with hairlines, and the only colour on screen means something: a profile is linked, split, broken or alone, or a control has focus. Density is high and calm. Rows are tight, tabular numbers align, and the resume command, which is the product, is always one keystroke away in a bordered mono snippet.

The shell never scrolls between jobs. A sticky header holds the mark, a `claude-sync / <profile>` breadcrumb, a global search and snapshot meta. A tab bar under it switches whole views, so each view is a single screen with its own h1. Motion is confined to state feedback, with one authored gesture: the tab indicator sliding to the active tab.

The themed look is rejected. Two themed worlds were tried and turned down, including a front-desk key rack with mahogany, brass and cubbies. No metaphor, no material, no decorative colour comes back unless the user asks for it.

**Key Characteristics:**
- Monochrome ground: white surfaces on #FAFAFA, #EAEAEA hairlines; true-dark mirror at #0A0A0A / #111111 / #262626.
- Colour is reserved for status (green, amber, red, grey) and the single blue accent for focus and links.
- Ink-filled primary buttons, never blue ones.
- One bordered card with hairline rows per list; no stacks of same-size cards.
- System SF Pro at 12/13/14/24 with SF Mono for anything you might paste.
- Flat: shadows only on floating layers (the toast and popovers).

## Colors

A neutral grey scale does all the structural work; colour appears only as a signal.

### Primary
- **Console Ink** (`primary`, dark `primary-dark`): fills primary buttons, the header mark and the toast, with `on-primary` text. Primary actions are ink, so the blue accent never has to double as "press me".
- **Focus Blue** (`accent`, dark `accent-dark`): the focus ring (2px, 2px offset), links, the text caret, `::selection` and search `<mark>` highlights via **Focus Blue Wash** (`accent-soft`, 10% in light and 16% in dark). It also forms the 3px soft halo around a focused search field.

### Secondary
- **Linked Green** (`green`, dark `green-dark`): linked state. Used for status dots, the Linked badge (text at full strength on a 9% tint with a 25% border), the copied-check on a copy button, and "Valid JSON" in the settings editor.
- **Split Amber** (`amber`, dark `amber-dark`): split state and warnings. Status dots, the "36 MB" large-transcript badge, the memory "differs" tag, tab-count warnings, the settings "Unsaved" pill, and a 6% row wash on table rows that differ between profiles.
- **Broken Red** (`red`, dark `red-dark`): a broken link and invalid JSON. Nothing else.
- **Single Grey** (`grey`, dark `grey-dark`): the status dot for a folder held by one profile. It's a dot colour only, never text.

### Neutral
- **Canvas** (`canvas`, dark `canvas-dark`): the page ground behind cards, table header rows and `kbd` keys.
- **Surface White** (`surface`, dark `surface-dark`): header, cards, inputs, selects.
- **Hover Grey** (`hover`, dark `hover-dark`): row hover, tab hover, count pills, neutral badges.
- **Hairline** (`line`, dark `line-dark`): every border and row divider.
- **Hairline Strong** (`line-strong`, dark `line-strong-dark`): control borders on hover, the breadcrumb slash and scrollbar thumbs.
- **Ink** (`ink`, dark `ink-dark`): body text, titles, and the bold leaf of a folder path.
- **Muted** (`muted`, dark `muted-dark`): secondary text, descriptions, times, counts, table headers and the parent segments of a path.
- **Faint** (`faint`, dark `faint-dark`): placeholders, the search icon, the footer and "No prompt recorded". Its values were chosen to pass 4.5:1 on their surfaces.
- **Code Well** (`code`, dark `code-dark`): the fill of command snippets, inline `code` and `pre` blocks.

### Named Rules
**The Colour Only For Status Rule.** Green means linked, amber split or warning, red broken, grey single. No other hue appears except Focus Blue, and that only for focus, links, selection and search marks. If a colour does not answer "what state is this in?" or "where is my focus?", remove it.

**The Once Per Row Rule.** Status is shown once per row. On Folders, a linked row's dot says linked, so its Profiles cell reads "All profiles" in plain muted text with no green badge. Never repeat a state in a second colour on the same row.

**The Tint Must Still Read Rule.** Status text sits on a 9% tint of its own colour, and the tint may sit on the hover row. Light-mode green and amber are dark enough (#0B6E2F, #925700) to keep 4.5:1 on that stack. A lighter green or amber is a contrast regression, not a style choice.

## Typography

**Display Font:** none. No display tier exists.
**Body Font:** System SF Pro (`-apple-system`, with BlinkMacSystemFont, Segoe UI, system-ui fallback)
**Label/Mono Font:** SF Mono (`ui-monospace`, with SFMono-Regular, Menlo fallback)

**Character:** The platform's own UI face, set small and dense with tabular numerals, paired with the platform mono for anything copyable. The system face is a deliberate choice: the page ships as a single offline file with inline CSS only, so it does not carry a web font.

### Hierarchy
- **Headline** (600, 24px, 1.25, -0.02em): the single h1 at the top of each view ("Sessions", "Folders"). One per view.
- **Title** (600, 14px): h2 panel titles inside a view (memory groups, profile comparisons, spend tables), set at body size and separated by weight alone.
- **Body** (400, 14px, 1.5, tabular numerals): row titles (500), table cells, controls, tabs. View descriptions under the h1 cap at 76ch.
- **Body Small** (400, 13px): row sub-lines (folder path), times, counts, header meta, notes, folder sub-rows.
- **Label** (500, 12px): badges, count pills, table headers (muted, sentence case), memory tags, `kbd`.
- **Mono** (400, 12px, 1.6): resume commands, session IDs, inline `code`, JSON in `pre` and the settings editor. File paths in tables use mono at 13px.

### Named Rules
**The Four Sizes Rule.** Type uses 12, 13, 14 and 24px. Hierarchy comes from weight (400/500/600) and colour (ink, muted, faint), not new sizes.

**The Pasteable Is Mono Rule.** Anything a user might copy or type (a command, an ID, a path in a table, JSON) is set in SF Mono. Prose and labels never are.

## Layout

Content sits in a centred 1248px column with 24px gutters (16px on mobile). The settings editor widens to 1400px.

- **Shell.** A sticky header has a 48px row: the 22px ink mark, the `claude-sync / <profile>` breadcrumb (600, with a light 20px slash in Hairline Strong), a 32px search field up to 520px wide with a `/` key hint, and right-aligned two-line snapshot meta in 13px muted. The tab bar sits under it. Each tab is a separate view, so there is no long scroll. View sections use ids `view-<name>` while tabs link to `#<name>`, so a hash change never triggers the browser's jump to the anchor.
- **View rhythm.** 32px top padding, the h1 and its description, 20px to the toolbar, 12px to the card, 72px bottom padding. Grouped views (Memory, Profiles, Spend, Help) lay panels in auto-fill grids with 16px gaps (min 520px or 460px tracks).
- **Session row grid.** Title and path | badge (128px) | snippet (404px) | time (64px), with 16px gaps and 12px × 16px row padding. The 404px snippet column holds the mono box with its attached copy button, plus a fixed 116px profile-select slot. The slot stays in place (invisible) when a session has only one profile, so every copy button lines up in one column.
- **Spacing scale.** 4, 8, 12, 16, 24, 32 and 48px, with 20px between a view head and its toolbar.
- **Breakpoints.** Below 1100px the badge column and header meta drop. Below 760px the tab bar scrolls horizontally behind a right-edge fade mask, the breadcrumb collapses to the mark, the `/` hint hides, the search placeholder shortens to "Search sessions", session rows stack the snippet under the title with the time top-right, and Folders hides its Profiles and Last active columns. The settings editor stacks its panels below 900px.
- **Settings editor.** The same 48px header row (mark, `claude-sync / Settings`, a muted note, an ink Done button), no tab bar. Two side-by-side panels, each with a profile select and the file path in its header, a full-bleed mono textarea, and a footer bar with validity state, Revert and Save. A full-width strip lists the top-level keys that differ. The body is a 100vh flex column and the editors fill it through `flex: 1`. Nothing sets a fixed editor height except the stacked mobile layout (50vh).

### Named Rules
**The No Long Scroll Rule.** One job per view, one view per tab. New sections become tabs or panels inside a view, never another band down a long page.

## Elevation & Depth

The system is flat. Depth comes from tone (white surfaces on the #FAFAFA canvas) and 1px hairlines. Hover is a tonal shift to Hover Grey, never a lift.

### Shadow Vocabulary
- **Floating layer** (`box-shadow: 0 8px 30px rgba(0,0,0,.18)`): the copy toast, and any popover. Nothing else floats.
- **Focus halo** (`box-shadow: 0 0 0 3px` Focus Blue Wash): the search field on focus, with its border switching to ink. This is a focus treatment, not elevation.

### Named Rules
**The Only Floating Things Cast Shadows Rule.** Cards, rows, buttons and the header have no shadow. A shadow means the layer sits above the page: a toast or a popover.

## Shapes

There are four radii, and each role keeps its own: 4px for `kbd` keys and inline `code`, 6px for every control (buttons, inputs, selects, snippets, chips, the mark, the focus outline), 8px for cards, panels and the toast, and 999px for pills (badges, tab counts, warning tags). Borders are always 1px hairlines. The only thicker line is the 2px tab indicator. Status dots are 8px circles in tables and 6px inside tags. Disclosure chevrons are drawn from two 1.5px borders and rotate 90° when opened.

### Named Rules
**The No Side Stripe Rule.** Never put a coloured border-left (or any single-side accent border) above 1px on a row, card or callout. State is a dot, a badge or a tint.

## Components

### Buttons
Restrained and ink-solid.
- **Shape:** 6px corners, 32px tall, 12px horizontal padding, 14px/500 text.
- **Primary:** ink fill with an ink border and `on-primary` text ("Done", "Save", "Clear search and filters"). Hover drops opacity to 0.88.
- **Secondary:** a surface fill with a hairline border ("Revert"). Hover moves to Hover Grey with a Hairline Strong border. Disabled sits at 45% opacity.
- **Copy:** a 32 × 30px icon button fused to the right of the snippet box behind a hairline divider. Muted, turning ink on hover. After a click it shows a green check for 1.8s while the toast confirms which profile's command was copied.
- **Show all:** a full-width 40px hairline-topped button closing the session card.

### Chips
- **Badge:** a 22px pill in Hover Grey with a hairline border and 12px/500 ink text. It names a profile ("cc", "enterprise · 4"). **Linked** is the green variant: green text, a 9% green tint and a 25% green border. The 20px amber variant flags a transcript over 5 MB.
- **Count pill:** an 18px-line pill on a tab, muted on Hover Grey. It turns amber on an amber 14% tint when the count is a warning.
- **Scope chip:** a 32px bordered chip in the toolbar ("Folder **name** ×") showing that Sessions is scoped to one folder. Its × clears the scope.
- **Status:** an 8px dot plus a label ("Linked", "Split", "One profile", "Link broken"). The dot carries the colour; the label stays ink.

### Cards / Containers
- **Corner Style:** 8px.
- **Background:** Surface White on the canvas.
- **Shadow Strategy:** none (see Elevation & Depth).
- **Border:** 1px hairline, with `overflow: hidden` so row hovers and table headers clip to the corners.
- **Internal Padding:** rows at 12px × 16px. Table cells are 10px × 16px, and header cells are 9px × 16px on the canvas tone.

### Inputs / Fields
- **Search:** 32px tall, 6px corners, a hairline border, a 16px search icon inset 10px in Faint, and a `/` kbd hint on the right that hides on focus. Hover moves the border to Hairline Strong. Focus turns the border ink and adds the 3px Focus Blue Wash halo. The caret is accent.
- **Selects:** 32px, 6px corners, hairline borders, native appearance replaced by a 14px chevron. The per-row profile select is fixed at 116px and 13px text.
- **Settings textarea:** full-bleed in the panel on Code Well, mono with 2-space tabs, no wrap and no resize. Focus is an inset 2px accent outline.

### Navigation
- **Tabs:** 14px muted labels with count pills, 6px × 10px padding and 12px below. Hover shows ink text over a Hover Grey rounded backdrop. The active tab is ink with `aria-current=page`. A single 2px ink indicator slides between tabs over 0.22s, the one authored motion in the system. All other transitions are 0.12–0.15s state feedback on `cubic-bezier(.2,.8,.2,1)`, and all of them switch off under reduced motion.
- **Keyboard:** `/` focuses search, `?` opens Help, ↓ from the search moves into the list, ↑/↓ move between session rows, Enter copies the focused row's command, Escape clears the search.

### Session Row (signature component)
This row is the product. A 500-weight prompt title ellipsizes on one line, with "No prompt recorded" in faint italic when there is none. Under it, in 13px, the folder path is muted with its leaf in ink. Then come the profile badge, the snippet and a relative time. **Times** read "now", "9m ago", "3h ago" or "3d ago", switch to day-first dates after 7 days ("17 Nov"), and carry the absolute timestamp in the title attribute. **Search** filters on folder, prompt, ID and profile. It wraps every matched term in an accent-soft `<mark>`, and the result count repeats the query (`12 of 162 sessions match "helm"`). The browse view shows the first 30 rows, and "Show all" reveals the rest.

### Named Rules
**The One Card List Rule.** A list is one bordered 8px card with hairline-divided rows. Sessions, Folders and Memory all follow it. Never render a list as a stack of separate same-size cards.

## Do's and Don'ts

### Do:
- **Do** keep colour for status: green linked, amber split or warning, red broken, grey single. Focus Blue is for focus, links, selection and search marks only.
- **Do** fill primary buttons with ink (#171717, or #EDEDED in dark), never with the accent.
- **Do** show a row's status once: if the dot says linked, the rest of the row stays neutral.
- **Do** set commands, IDs, table paths and JSON in SF Mono at 12px, in a bordered Code Well box with the copy button attached.
- **Do** hold the 116px profile-select slot open (invisible) on single-profile rows so the copy buttons stay in one column.
- **Do** write times as relative ("now", "9m ago", "3d ago") and switch to day-first dates after 7 days ("17 Nov"), with the absolute time in the title.
- **Do** give each view its own tab, its own h1 at 24/600/-0.02em and its own `view-<name>` id.
- **Do** keep 6px controls, 8px cards and 999px pills.

### Don't:
- **Don't** reintroduce a themed look: no metaphors, themed materials (mahogany, brass, cubbies or any other) or decorative colour.
- **Don't** stack separate same-size cards for a list; use one bordered card with hairline rows.
- **Don't** use a coloured border-left or other side stripe above 1px.
- **Don't** add shadows to anything but the toast and popovers.
- **Don't** add type sizes beyond 12/13/14/24; use weight and colour for hierarchy.
- **Don't** animate anything beyond 0.15s state feedback except the 0.22s tab indicator.
- **Don't** hard-code editor heights in the settings editor; let flex fill the viewport.
