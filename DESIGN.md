# Design: skilldeck Desktop - V1

Companion to SPEC.md. This document is the implementation reference for the approved Doop design.

## 1. Source and status

| Item | Value |
|---|---|
| Canvas | skilldeck Desktop (Tauri) |
| URL | https://doop.cyuber.work/c/Sy4bpYWdIF |
| Pages | Design (34 frames), Components (19 component mains, dark background) |
| Approval | All 34 Design frames set to ready_for_dev on 2026-12-12 |
| Theme variants | Every screen exists in dark and light |
| Components | 24 reusable components on the Components page |
| Page deep links | Design: ?page=9Si8eVReJL, Components: ?page=page-mximvwu6 |

The Doop canvas is the visual source of truth. This document records what each frame contains, the tokens and components behind it, and the behaviour the app must implement. If the two disagree, the canvas wins for visuals and this document wins for behaviour, and the difference is a bug in one of them.

## 2. Design principles

1. One accent. Amber marks selection, primary action, and favourite. Nothing else competes for attention.
2. Dense but calm. 36 px body rows, mono for numbers and paths, sentence case for names.
3. Cost is always visible. Every list that loads into a prompt shows its token cost on the same row.
4. Reversible by default. Link, never delete. Backup before import. Pin before update.
5. Vendor neutral. No agent is special. Paths, config files, and transcripts are described per agent.
6. Tokens, not money. No currency anywhere.
7. Two panes of truth. The list answers where it is, the inspector answers what it costs and how to change it.

## 3. Design tokens

All values are CSS custom properties on the canvas and in apps/desktop/src/styles/tokens.css. Theme switch uses data-doop-theme="dark" or "light" on the root element.

### 3.1 Colour

| Token | Dark | Light | Use |
|---|---|---|---|
| --color-ground | #0C0F14 | #F4F5F7 | App background |
| --color-surface | #12161D | #FFFFFF | Panels, cards, list surface |
| --color-raised | #171C25 | #ECEEF2 | Hover, active row, chips |
| --color-overlay | #1D2430 | #E3E6EC | Overlay surfaces, toggles off |
| --color-line | #242C39 | #E0E3E9 | 1 px dividers, card borders |
| --color-line-strong | #333D4E | #C9CFD9 | Inputs, ghost button border, focus |
| --color-ink | #E9EEF6 | #15181E | Primary text |
| --color-ink-dim | #B6C0CF | #404A59 | Secondary text |
| --color-ink-faint | #8A94A6 | #6C7686 | Labels, hints, units |
| --color-accent | #E9B44C | #E9B44C | Selection, primary button, favourite |
| --color-accent-soft | #3A2E15 | #F4EFE5 | Accent wash behind active chips |
| --color-success | #7FD1AE | #1C7A57 | Connected, current, on |
| --color-danger | #E5797A | #B23B38 | Conflict, broken, destructive |
| --color-info | #8FB0E0 | #3A6AA8 | Informational scope |
| --color-scope-both | same as success | same as success | Scope both |
| --color-scope-global | same as info | same as info | Scope global |
| --color-scope-project | #E9B44C | #8F6A2C | Scope project |
| --color-scope-pool | #C3A6E8 | #6C4B9C | Scope pool |
| --color-scope-off | #6E7A8C | #79828F | Scope off, symlink |
| --color-scope-broken | same as danger | same as danger | Broken links |
| --color-on-accent | #1A1403 | #1A1403 | Text on amber |
| --color-brand | #E9B44C | #E9B44C | Brand mark fill |
| --color-on-brand | #1A1403 | #1A1403 | Knocked out mark detail |

Owner decision: the light accent is identical to the dark accent. The intended consequence is that amber text on white (for example the agent names in a path header, the active filter chip label, and the favourite star) sits around 2:1 contrast. Contrast is acceptable for large or icon use and weak for small text. If small amber text must be readable, add a separate --color-accent-ink token that stays dark in light mode; that is an open item, not an approved change.

### 3.2 Radius, spacing, type

| Token | Value | Notes |
|---|---|---|
| --radius-sm | 6 px | Chips, tags, shortcuts, checkbox |
| --radius-md | 10 px | Small surfaces |
| --radius-lg | 14 px | Cards, dialogs, list container |
| Button and input radius | 12 px | Owner request, applies to Button, SearchField, Field |
| Shortcut kbd radius | 6 px | Owner request, applies to every kbd |
| Checkbox | 18 x 18 px, radius 6 px | Centered check mark |
| --spacing-1 | 4 px | |
| --spacing-2 | 8 px | |
| --spacing-3 | 12 px | |
| --spacing-4 | 16 px | |
| --spacing-6 | 24 px | |
| --spacing-8 | 32 px | |
| --font-ui | "Inclusive Sans", system-ui | Names, sentences, buttons |
| --font-mono | "JetBrainsMono Nerd Font Mono", ui-monospace | Numbers, paths, labels, keys |

Fonts are bundled in the app from Fontsource: @fontsource/inclusive-sans and @fontsource/jetbrains-mono. The patched JetBrainsMono Nerd face is not shipped; the handful of marks that needed it (filled dot, hollow dot, link arrow, square with inner mark, star, check, cross) are rendered as inline SVG icons in ui/icons.ts so glyph coverage never depends on the user machine.
| --text-label | 10 px | Uppercase section labels, tracking 0.08em |
| --text-xs | 11 px | Meta, hints, table headers |
| --text-sm | 12 px | Secondary text, buttons |
| --text-base | 13 px | Row names, body |
| --text-md | 15 px | Screen titles, dialog titles |
| --text-lg | 20 px | Stat values |
| --text-xl | 26 px | Onboarding title |
| --leading-tight | 1.2 | Titles |
| --leading-normal | 1.5 | Body |
| --tracking-label | 0.08em | Uppercase labels |

Uppercase labels always use mono, 600 weight, 0.08em tracking, and --color-ink-faint.

### 3.3 Layout metrics

| Element | Size | Notes |
|---|---|---|
| Window | 1280 x 880 default, min 1024 x 720 | Centered on launch, title bar overlay |
| Chrome | 52 px | Radius 0, bottom border, traffic dots at left with 84 px left padding for the brand |
| Brand mark | 22 px in chrome | Amber squircle with knocked out sd |
| Context chip | 30 px height, radius 999 | Shows scope label, repo name, 12 repos, caret |
| Add repo CTA | 28 px height, dashed border, radius 999 | Sits right of the context chip |
| Rail | 232 px | Border right, 20 px top padding, 14 px horizontal |
| Rail item | 34 px height | Radius 8, active has raised background and an amber 2x20 indicator at x 11 |
| Rail label | 10 px mono uppercase | 0.08em tracking, 24 px top gap for the second group |
| Toolbar | 64 px | Title, counts, spacer, search, actions |
| Stats row | 4 columns, 12 px gap, 20 px top padding, 24 px horizontal | Tile padding 14 x 16, radius 12 |
| List card | Margin 20 to 24 px, radius 14, border 1 px | Head 40 px, body rows 36 px, padding 8 px |
| Table head | 40 px | Uppercase mono label, bottom border, right aligned numeric columns |
| Body row | 36 px | Owner request; all table body rows, never 40 or 44 |
| Row padding | Left 26 px, right 10 px | Selection indicator at x 11, 2 px wide, 20 px tall, radius 2 |
| Inspector | 320 px | Border left, padding 20 x 24 |
| Inspector label | 10 px mono uppercase | Section divider is a 1 px hairline |
| Kv row | 11 px mono, line height 1.6 | Label in UI font and faint, value in mono |
| Status bar | 32 px | Shortcuts left, totals right, top border |
| Numbers | Mono, tabular | Tokens use k and m suffixes, one decimal below 100 |

### 3.4 Elevation and borders

No drop shadows in product surfaces. Depth comes from surface colour steps and 1 px borders. Dialogs and the repo popover use a single shadow: 0 24px 60px rgba(0,0,0,.45) in dark and the same in light for separation from the page.

### 3.5 Focus and selection

Selection: raised background plus a 2 px amber bar at the left of the row, vertically centered, 20 px tall, radius 2.
Focus ring: 1 px solid --color-line-strong plus the same amber bar for keyboard focus. Do not use browser default outlines inside the app.
Hover: raised background only, never accent.

## 4. Brand

The mark is the provided squircle silhouette with the letters sd knocked out of the tile, one path in currentColor so the holes show what sits behind it.

| Variant | Size | Use |
|---|---|---|
| Primary | 150 px | Brand sheet, app icon source |
| Chrome | 22 px | Header next to the wordmark |
| Small | 16 px | Dense rows, favicon |
| Mono ink tile | 44 px | Light surfaces, one colour ink on tile |

Rules: never redraw the letters with type, never place the mark on a non token background, keep clear space equal to 25 percent of the tile, and use --color-brand with --color-on-brand.

## 5. Component catalog

All components live on the Components page and are used through doop-use in every screen. Heights are the current values after the 36 px body row decision.

| Component | Props and states | Size and structure |
|---|---|---|
| Button | tone: primary, ghost, quiet; label | 34 px height, radius 12, padding 0 16, gap 8, 12 px 600 UI font. Primary amber with on-accent text, ghost transparent with line-strong border, quiet borderless dim text |
| IconButton | slot icon | 32 x 32, radius 8, border 1 px line, icon 14 px currentColor |
| SearchField | placeholder | 34 px, radius 12, surface background, 1 px line, leading magnifier 14 px, trailing kbd 6 px radius |
| Toggle | state on, off | 44 x 24 track, radius 999, knob 16 px. On: accent track with accent-soft wash, knob amber. Off: overlay track, knob ink-faint |
| ScopeChip | tone: both, global, project, pool, off, broken; label | 22 px height, radius 6, 1 px border at 32 percent of the tone colour, text in tone colour, color-mix wash |
| StatTile | label, value, hint | Surface, 1 px line, radius 12, padding 14 x 16. Label 10 px mono uppercase, value 20 px mono, hint 11 px UI faint |
| SidebarItem | state idle, active; label; count; slot icon | 34 px, radius 8, active raised plus amber indicator. Count mono 11 px right |
| SectionHeader | path, agents, meta | 36 px row. Path 11 px mono, agent names in accent, meta mono faint right. No count in the group title itself |
| SkillRow | mark none, both, link; state idle, hover, selected; name, where, cost | 36 px, grid 18 px mark, 1fr name, 84 px folders, 52 px cost. Mark glyphs: filled dot for both, arrow for linked, empty for idle. Favourite replaces the mark with an amber star |
| ProfileRow | state idle, active; label; count | 26 px row, 10 px dot, name 12 px, count mono faint |
| LegendRow | tone, label, count | 24 px row, 10 px glyph in tone colour, label 12 px, count mono faint right |
| ScopeHeader | path, meta | 36 px group header, mono path faint, mono meta right |
| BrandMark | none | currentColor SVG, renders at 16, 22, 44, 150 |
| AgentRow | state on, off; agent, path | 34 px row, agent name 12 px 500, path mono 11 px faint, toggle at right |
| ServerRow | state on, off; name, transport, tools, cost | 36 px, grid 1fr 64 96 64 34. Uniform grid, name 13 px, transport mono uppercase, tools and schema mono right, toggle |
| AgentListRow | name, kind, skills, mcp | 36 px, grid 1fr 64 88 72, kind mono uppercase faint, counts mono right |
| VersionRow | state update, current, pinned; name, source, change, label | 36 px, grid 1fr 200 156 72. State pill: update amber, current success, pinned neutral outline |
| ProfileListRow | state applied, idle; name, desc, skills, mcp | 36 px, name plus 11 px description under it, counts mono right, applied shows an amber dot |
| SessionRow | agent, when, calls, tokens | 36 px, grid 1fr 72 96 80. No cost column, tokens only |
| DialogCard | title, subtitle; slots body, actions | 560 x auto, radius 14, padding 24, gap 18, shadow 0 24 60 rgba(0,0,0,.45) |
| CheckRow | state checked, open, conflict; name, meta | 36 px, grid 18 1fr auto. Box 18 px radius 6, checked amber with centered check, conflict danger border |
| Field | label, value, hint | Label 10 px mono uppercase, input 34 px radius 12, hint 11 px UI faint |
| TagChip | label | 24 px, radius 6, raised background, 5 px pool colour dot, remove x on hover |
| RepoRow | state active, idle; name, path, count | 36 px, grid 16 1fr auto. Active shows amber check and raised background, path mono 10 px |

Component rules:
- Never restyle a component inside a frame. Change the component.
- New one off layout stays plain HTML; anything used twice becomes a component.
- Instance overrides are for content only, not for colour or radius.

## 6. Board structure

### 6.1 Design page, 34 frames

Rows are pairs: dark left, light right, one row per screen.

| y | Frames | Size |
|---|---|---|
| 120 | Brand mark sheet, Components primitives showcase | 1000x470, 1240x340 |
| 760 | Skills dark and light | 1280x880 |
| 1760 | MCP dark and light | 1280x880 |
| 2760 | Agents dark and light | 1280x880 |
| 3760 | Versions dark and light | 1280x880 |
| 4760 | Profiles dark and light | 1280x880 |
| 5760 | Usage dark and light | 1280x880 |
| 6760 | First run dark and light | 960x620 |
| 7520 | Components headers and rows showcase | 1480x470 |
| 8040 | Components rows continued showcase | 1480x470 |
| 8620 | Import dark and light | 1280x880 |
| 9520 | Add source dark and light | 1280x880 |
| 10420 | Custom agent paths dark and light | 1280x880 |
| 11320 | Use from an agent dark and light | 1280x880 |
| 12220 | Favourites and tags dark and light | 1280x880 |
| 13120 | Profile detail dark and light | 1280x880 |
| 14920 | Profile edit dark and light | 1280x880 |
| 16820 and 17720 | Repo switcher dark and light | 1280x880 |

### 6.2 Components page

19 component mains in a 4 column grid, x at 120, 900, 1680, 2460 and y at 120, 300, 480, 660, 840. Page background #0C0F14 so dark components read correctly. Do not move mains out of this page; instances follow them.

### 6.3 Chat frame names

The canonical names are the frame names above. Use them in reviews, issues, and PRs, for example "Skills dark", "Profile edit light", "Repo switcher dark".

## 7. Screen specifications

Shared chrome on every screen: traffic dots, brand mark and wordmark, context chip (PROJECT repo 12 repos, or GLOBAL 12 repos), Add repo CTA, right side MCP pill "2 MCP on" and version pill "v0.1.29". Rail on every screen with counts. Status bar on every screen.

### 7.1 Skills

Purpose: the library view and the main attach surface.

Layout: toolbar with title Skills, counts "58 on, 9 off, 70 shown", segmented control Scope, Collection, Flat and a plus button. Four stat tiles: CATALOG COST 201.6k tokens per session start, MCP SCHEMAS 16.7k, AGENT FOLDERS 15 detected on this machine, UPDATES 11 of 31 sources checked. List card with table head SKILL, FOLDERS, COST and two row groupings.

Rail: views Skills 58/67, Profiles 5, MCP 2/9, Usage 27, Session 6, Versions 11/31, Agents 15; profiles list coding 34, design 18, full 58, ops 12, writing 9; scope legend both 2, global 52, project 4, pool 3, off 9, broken 45, symlink 11; foot "~/.agents, 13 agents".

Rows: section header shows the absolute path and the agents reading it, then rows with mark, name, folders count, tokens. Selected row has the amber indicator. A favourite row shows an amber star instead of the mark. The list ends with "56 more skills in this list" when truncated.

Inspector: name, chips project and local (hand-written), catalog 120 tok, body only when invoked 3.4k tok, FOLDERS list with four entries (.agents/skills dir, .claude/skills, .devin/skills, .grok/skills, each labeled dir or link), ACTIVE IN 3 OF 4 with per agent toggles (claude on, grok on, devin on, cursor off), a hint that toggling links the skill and off removes the link but keeps the library copy, and the actions Add another agent and Open folder.

Interactions: up/down select, enter fold, t group, space toggle agent, + add agent. Toggling writes through the engine (attach or detach) and refreshes the list.

Data: engine scan --json, attach, detach.

### 7.2 Favourites and tags

Purpose: personal view that narrows the library without changing links.

Layout: toolbar Skills, counts "64 on, 89 off, 12 favourites", search placeholder "Search skills, tags". A filter chip row under the toolbar: all 153 (active), star favourites 12, tag review 5, tag rust 4, untagged 132. Table head SKILL, TAGS, FOLDERS, COST.

Rows: name, tags joined with a middle dot, folders, cost. Both group and global group.

Inspector: name, chips both, local (hand-written), favourite, TAGS with two removable chips review and docs plus "+ add tag", catalog 120 tok, folders 4, filter match "tag review", hint that favourites and tags never change a link, actions Remove favorite and Add tag.

Status bar: f favourite, t tag, space toggle link, right side "filter: all, 12 favourites, 9 tagged". Rail foot "favorites and tags in ~/.agents/skill-state.json".

Data: engine favorite, tag, scan --favorite, scan --tag.

### 7.3 MCP

Purpose: see and control what every enabled server costs per session.

Layout: toolbar MCP servers, counts "2 on, 7 off", search "Search servers, tools", Refresh, plus button. Tiles SCHEMA COST 16.7k tokens per session, ENABLED 2 of 9 configured, TOOLS 87 across enabled servers, IDLE SERVERS 7 configured and not paid.

List: head SERVER, TRANSPORT, TOOLS, SCHEMA. Groups CONNECTED with "2 servers, 16.7k tok" and DISABLED with "7 servers, 0 tok". Rows: DoopDesign http 74 tools 11.2k on, teable http 13 tools 5.5k on, chrome-devtools stdio 26 tools 6.8k off, codebase-memory stdio 9 tools 2.1k, composio stdio 41 tools 9.4k, Scalar http 12 tools 3.2k, designmd http 7 tools 1.8k, artemis stdio 18 tools 4.1k, rea stdio 0 tools 0. Toggle at the row end.

Inspector: DoopDesign, chips http, connected, 74 tools; endpoint 127.0.0.1:4401; schema 11.2k tokens; last used 4 min ago; TOOLS FIRST 5 with per tool schema cost (doop_design_screen 412 tok, doop_create_frame 388, doop_get_canvas 301, doop_update_component 276, doop_append_frame_html 254); note that every enabled server writes its schema into the prompt at session start and turning one off frees tokens immediately; actions Test connection and Remove.

Status bar: space toggle server, enter inspect, r refresh, right "16.7k of 201.6k catalog, 2/9 on". Rail foot "mcp config, per agent, no single file".

Data: engine mcp list --json, mcp on, mcp off. Warning: a running agent may rewrite its own MCP config; surface that as an inline notice, not a toast.

### 7.4 Agents

Purpose: explain which agents exist and which roots they read.

Layout: toolbar Agents, "15 detected, 13 read the shared root", search, Refresh, plus. Tiles DETECTED 15, SKILL FOLDERS 15, SHARED READERS 13, WITH MCP 2.

List: head AGENT, KIND, SKILLS, MCP. Rows sorted by name: claude cli 4 skills 1 mcp, cursor cli, devin, grok, and the rest.

Inspector: name, chips cli and detected, version if known, binary path, config dir, project root (.claude/skills), global root, ROOTS list with dir kinds, hint that an agent counts as installed when its binary is on PATH or its config folder exists and that a repo folder alone does not count.

Status bar: enter inspect, o open dir, c copy path, right "15 agents, 13 shared, 2 dedicated". Rail foot "detection: binary or config dir".

Data: engine agents --json.

### 7.5 Versions

Purpose: keep third party skills current without surprise changes.

Layout: toolbar Versions, "11 updates, 31 sources checked", search "Search skills or sources", Check all. Tiles SOURCES 31 tracked by blob sha, UPDATES 11 available now, UP TO DATE 16 checked in the last 6h, PINNED 4 never auto updated.

List: head SKILL, SOURCE, CHANGE, STATE. Groups UPDATES (ui-taste, async-rust, hallmark, docs-manage), UP TO DATE (documentation-and-adrs local hand-written, spec-driven-development, antislop), PINNED (impeccable held at 7ab21c0). Change column shows short sha before and after.

Inspector: ui-taste, chips update, 2 commits behind, uizze.sh; local commit a1b2c3d, upstream 9f8e7d6, checked 4 min ago, state not pinned; WHAT CHANGED with SKILL.md frontmatter +12 -4, references/checklist.md +38 -0, scripts/tokens.py +6 -9; note that updating pulls the source and shows the diff before it replaces anything and that a pinned skill keeps the version agents load today; actions Update to 9f8e7d6 and Pin.

Status bar: u update, p pin, d diff, right "11 updates, checked 4m ago". Rail foot "checked every 6h by upstream blob sha".

Data: engine versions --json, versions update, versions pin.

### 7.6 Profiles

Purpose: switch what loads for a repository in one action.

Layout: toolbar Profiles, "coding applied, 34 of 58 skills", search "Search profiles", New profile. Tiles PROFILES 5 saved sets of skills, APPLIED coding active in this project, SKILLS COVERED 58 across all profiles, CATALOG DELTA minus 71 percent with hint "coding loads 58.4k not 201.0k".

List: head PROFILE, SKILLS, MCP. Groups APPLIED HERE with 1 profile and SAVED with 4 profiles. Rows show name, one line description, skill and MCP counts; the applied row has an amber dot.

Inspector: coding, chips applied, 34 skills, 2 mcp; catalog per session 58.4k tok; saved 2026-11-29; last applied 2 min ago; INCLUDES list with documentation-and-adrs project, spec-driven-development project, async-rust global, diagnose global, +30 more global; note that applying a profile switches which skills load and that skills not in the profile stay in the library; actions Apply to project and Duplicate.

Status bar: enter apply, n new profile, d duplicate, right "coding, 34 skills, 58.4k tok". Rail foot "profiles live in ~/.agents/skill-profiles".

### 7.7 Profile detail

Purpose: inspect one profile before applying it.

Layout: toolbar coding, "34 skills, 2 mcp, applied here", Duplicate, Apply to project. Tiles CATALOG 58.4k from 201.6k, SAVED 71 percent per session, SKILLS 34 explicit includes, MCP 2 servers enabled.

List: head SKILL, SCOPE, COST. Group PROJECT SKILLS 12 included (documentation-and-adrs project 120, spec-driven-development project 152, planning-and-task-breakdown project 68) and GLOBAL SKILLS 22 included (async-rust 104, diagnose 77, antislop 27, docs-manage 391).

Inspector: profile coding, chips applied here, 34 skills, 2 mcp; description Daily driver; saved date; last applied; file coding.json; MCP SERVERS with DoopDesign 11.2k and teable 5.5k; note that a profile decides which skills load and which MCP servers are enabled and that skills not in the profile stay in the library; actions Edit and Apply to project.

Status bar: e edit, a apply, d duplicate, right "34 skills, 2 mcp, catalog 58.4k of 201.6k".

Data: engine profile show <name> --json, profile apply.

### 7.8 Profile edit

Purpose: build or change a profile.

Layout: toolbar Edit profile, "coding, unsaved changes", Cancel, Save profile. Form row with two Fields: name coding with hint "lowercase, no spaces", description "Daily driver for TypeScript and Go work" with hint "one line, shown in the list". Then section label "SKILLS IN THIS PROFILE, 34 SELECTED" and a SearchField "Filter skills, tags, collections". List with head SKILL, SCOPE, COST and groups PROJECT 3 of 12 selected and GLOBAL 31 of 52 selected; each row has an 18 px checkbox.

Inspector: SUMMARY 34 skills selected; chips catalog 58.4k and minus 71 percent; rows full catalog 201.6k, this profile 58.4k, saved per session 143.2k; MCP SERVERS IN PROFILE with DoopDesign on, teable on, composio off; note that saving writes ~/.agents/skill-profiles/<name>.json and that applying is a separate step; actions Save as new and Save.

Status bar: space toggle skill, cmd+s save, right "34 selected, 18 not selected, catalog 58.4k".

Data: engine profile save, profile duplicate, profile apply. Validation: name must match the profile name rules the engine already enforces.

### 7.9 Usage

Purpose: show which skills actually earn their place, in tokens.

Layout: toolbar Usage, "27 sessions, last 30 days", search "Search sessions or agents", window selector "Last 30 days". Tiles SKILL CALLS 1,284 explicit invocations, TOKENS 4.2M input plus output, SESSIONS 27 last 30 days, CACHE HIT 61 percent prompt prefix reused.

List: head AGENT, WHEN, CALLS, TOKENS. Groups TODAY 6 sessions (claude 12:40 18 calls 412k, cursor 10:05 9 calls 238k, claude 09:12 4 calls 96k), YESTERDAY 4 sessions (codex 21:48 22 calls 512k, grok 16:30 6 calls 141k, gemini 11:02 12 calls 301k), EARLIER THIS WEEK 17 sessions (claude Tue 19:20 31 calls 688k, cursor Mon 14:11 8 calls 184k).

Inspector: claude, 12:40 today, chips project franplus and 27 min; calls 18; tokens in and out 374k and 38k; cache hit 64 percent; tokens per call 23k; TOP SKILLS documentation-and-adrs 6 calls, spec-driven-development 4, diagnose 3, impeccable 2; note that token counts come from session transcripts on disk and that no money is estimated because prices differ per model; actions Open transcript and Export CSV.

Status bar: enter open session, w window, e export, right "1,284 calls, 4.2M tokens, 27 sessions". Rail foot "usage from agent transcripts".

Data: engine usage --json. Never display currency.

### 7.10 Import

Purpose: adopt skills that already live in agent folders, safely.

Layout: toolbar Import, "3 to import, 1 conflict, 73 links", search "Search folders", Rescan. List with a check specific head (box, skill folder, where). Group "not in the library, 3 folders": documentation-and-adrs .agents/skills 4 folders checked, planning-and-task-breakdown .agents/skills 4 folders checked, ui-taste .claude/skills 1 folder checked. Group "conflict, 1 folder": impeccable .claude/skills differs, unchecked.

Inspector: Import existing skills, chips 3 selected and dry run first; rows library path ~/.agents/library/skills, backup ~/.agents/skilldeck/backups/<stamp>, after import agent entry is a link; WHAT HAPPENS steps 1 copy folder into library, 2 keep original as backup, 3 link the agent folder back; note that a folder whose name already exists with a different SKILL.md is reported and left untouched; actions Dry run and Import 3 skills.

Status bar: space toggle row, r rescan, right "3 folders selected, backup kept". Rail foot library path and "backup kept on import".

Data: engine import --dry-run and import. Conflicts are never auto resolved.

### 7.11 Add source

Purpose: copy a skill from a git URL or local folder into the library.

Layout: toolbar Add source, "2 found, 1 already here", a source input with the URL and a Fetch button. Lists: head skill folder and where; group "found in this source, 1 skill" with spec-driven-development at skills/spec-driven-development checked; group "already in the library, 1 skill" with documentation-and-adrs, same content, unchecked.

Inspector: addyosmani/agent-skills, chips git, shallow clone, 1 selected; cloned to temp directory; search depth 4 levels; lands in library only; WHAT IS CHECKED with SKILL.md present skill, safe folder name required, name already used skipped; note that adding copies files into the library and links nothing; actions Pick a folder and Add 1 skill.

Status bar: enter fetch, space toggle row, right "source cloned to a temp folder, removed after add".

Data: engine add <source> --dry-run and add <source>.

### 7.12 Custom agent paths

Purpose: teach skilldeck about extra roots without editing code.

Layout: toolbar Custom agent paths, "2 extra roots, agents.json", Open file. Two groups. GLOBAL ROOTS with hint "extra, relative to home": .myskills/skills global with remove, .omp/agent/skills global with remove, then a dashed input "add a global path". PROJECT ROOTS with hint "extra, relative to the repo": .myskills/skills project with remove, then a dashed input "add a project path".

Inspector: ~/.config/skilldeck/agents.json, chips global and project; relative only required; absolute, tilde, dot dot dropped; used by scan, attach, TUI; VALIDATION rows /Users/me/skills ignored, ../outside ignored, .myskills/skills ok; note that dropped entries are reported by skilldeck config so a typo never silently changes where links go; actions Show config and Save.

Status bar: a add root, d remove, right "2 global, 1 project, 0 ignored". Rail foot "agents.json, relative roots only". This screen uses the GLOBAL context chip.

Data: engine config and the agents.json file. Reject absolute, home relative, and parent relative paths with a visible reason.

### 7.13 Use from an agent (MCP server mode)

Purpose: let an agent call skilldeck itself.

Layout: toolbar "Use from an agent", "MCP server, stdio", Copy config. List: head TOOL, WHAT IT DOES, WRITE. Group "exposed tools, 5 tools": scan_skills read, attach_skill write, detach_skill write, set_favorite write, check_versions read. Group "server command, no restart needed" with python3 .../skill_manager.py serve-mcp stdio and a copy affordance.

Inspector: skilldeck MCP, chips stdio, JSON-RPC, 5 tools; engine same as the TUI; approval not needed; deletes skills never; CONFIG SNIPPET "command": "python3" and "args": ["...", "serve-mcp"]; note that every call goes through the same code path as the app; actions Docs and Copy JSON.

Status bar: c copy config, right "5 tools, read 2, write 3, no delete". Uses the GLOBAL context chip.

Data: engine serve-mcp, protocol 2024-11-05.

### 7.14 Repo switcher

Purpose: change repository context when many repos exist.

Layout: context chip in chrome, popover 380 px wide anchored below the chip, radius 14, shadow, padding 10. Header "Switch repository" and count 12 repos. SearchField "Search repositories". PINNED section with Global, "library and global agent roots, no project", 64 skills. RECENT section with franplus active and checked, skilldeck, tarsio, doop. ALL REPOSITORIES with 12 and the remaining repos. Footer with kbd cmd+O "switch" and right "up down enter, 8 more".

Behaviour: search filters names and paths; recent is capped at four; Global is always first and never reordered; active repo shows an amber check and raised background; escape closes; enter switches; the chosen repo persists.

Status bar on the screen: cmd+O switch repo, slash search, right "franplus, 12 repos known". Rail foot "repos from ~/.agents/skill-state.json".

Data: engine state, scan --repo <path>, and the per repository map in skill-state.json.

### 7.15 First run

Purpose: explain the machine state on first launch.

Layout: 960 x 620 frame, no rail. Chrome with brand, "first run" chip, skip link. Title 26 px "Start with what is already here". Paragraph: this machine already has skill folders for 15 agents, skilldeck can bring them into one library and link them back so each agent keeps working the way it does now. Three numbered steps: 1 Detect agents, look for binaries and config folders, not just repo paths, 15 found; 2 Import existing skills, copy into the library, keep a backup, link the agent folder back, 73 links; 3 Attach what this project needs, per project per agent reversible at any time, optional. Footer note with library path ~/.agents/library/skills and a primary action Continue.

States: detection running, nothing found, already set up.

### 7.16 Brand mark sheet

Purpose: reference for the mark and its sizes.

Content: the squircle with sd knocked out, notes "provided squircle silhouette: sd cut out of the tile, one path, colour from the parent, so the holes show whatever sits behind it", variants v2 primary 150, chrome 22, small sizes, mono ink tile 44, light background example.

### 7.17 Component showcases

Three frames on the Design page render the components in context on a dark ground with labelled slots: primitives (Button tones, IconButton, SearchField, Toggle on and off, ScopeChip tones, StatTile, SidebarItem, BrandMark), headers and rows (SectionHeader, ScopeHeader, SkillRow, ProfileRow, LegendRow, AgentRow), rows continued (ServerRow, AgentListRow, VersionRow, ProfileListRow, SessionRow).

They are review aids, not product screens. When a component changes, check these three frames.

## 8. Interaction model and flows

### 8.1 Global keyboard

| Key | Action |
|---|---|
| 1 to 5 | Switch view |
| cmd+O | Open repo switcher |
| slash | Focus search |
| up, down, j, k | Move selection |
| enter | Primary action of the selected row |
| space | Toggle the selected thing: agent link, MCP server, skill in profile |
| f | Toggle favourite (skills) |
| t | Tag selected skill (favourites and tags) |
| r | Refresh current view |
| esc | Close popover or clear search |
| cmd+s | Save profile (edit screen) |

### 8.2 Attach and detach

1. Select a skill in Skills.
2. Inspector shows ACTIVE IN with one toggle per agent that has a root for the repository.
3. Space, or clicking a toggle, calls attach or detach through the engine.
4. The row folder count, the group header count, and the rail counts update.
5. The library copy is never moved or deleted.

### 8.3 Import

1. Engine scans agent roots for skill folders that are real directories, not links, and not present in the library.
2. App shows candidates with a checkbox and conflict rows for same-name different-content folders.
3. Dry run returns the same plan without writing.
4. Import copies each selected folder into the library, writes a backup under ~/.agents/skilldeck/backups/<stamp>/, then replaces the agent entry with a symlink.
5. Conflicts are reported and skipped. Nothing is overwritten.

### 8.4 Add source

1. Owner pastes a git URL or a local path and presses Fetch.
2. Engine shallow clones to a temp folder when it is a URL, then walks up to 4 levels for SKILL.md.
3. Found skills are listed with their relative path and checked by default unless the name already exists.
4. Add copies into the library only. Attaching stays a separate, explicit step.
5. Temp folder is removed after the run.

### 8.5 Profile apply and edit

1. Profiles list shows the applied profile with an amber dot.
2. Detail shows what the profile includes and its catalog delta.
3. Edit changes name, description, and skill selection, with a live summary of tokens and MCP servers.
4. Save writes the profile file. Apply is a separate action so a profile can be prepared without changing the project.

### 8.6 Repository and Global context

1. The chip always shows the active scope and the number of known repos.
2. Global is pinned at the top of the switcher and means library plus global agent roots, with no project.
3. Picking a repo rescans and re-renders every view for that repo.
4. The choice persists across launches.

### 8.7 MCP toggle

1. Space on a server row calls mcp on or mcp off.
2. Schema cost tiles and the enabled count update.
3. If a running agent may rewrite its config, the app shows an inline notice that the change can be reverted by that agent.

## 9. State matrix

| Surface | States |
|---|---|
| Theme | dark, light, system default on first launch |
| Row | idle, hover, selected, keyboard focus, favourite, conflict |
| Scope | both, global, project, pool, off, broken, symlink |
| Server | on, off, unknown transport, tools not measured |
| Version | update, current, pinned, unpinned, local only |
| Profile | applied, idle, unsaved changes |
| Agent | on, off, installed but unreadable |
| Checkbox | checked, open, conflict, disabled |
| Popover | closed, open, filtered, empty result |
| Empty list | no skills, no servers, no profiles, no sources, no sessions |
| Error | engine missing, engine command failed, permission denied, config invalid |

Empty states use one sentence and one action. Errors show the engine message verbatim in the status bar and never a generic toast.

## 10. Accessibility

- Every interactive element is reachable with Tab and visible focus; the amber selection bar doubles as keyboard focus.
- Row height 36 px with full row click target.
- Contrast: dark theme text passes 4.5:1 for body and 3:1 for large text. Light theme body passes; small amber text does not, see the token decision above.
- Toggles expose role switch and aria-checked.
- Status bar shortcuts are text, not icons only.
- No motion beyond 120 ms hover transitions. Respect prefers-reduced-motion.
- Numbers always carry a unit or a suffix so colour is never the only signal.

## 11. Assets

| Asset | Source |
|---|---|
| Fonts | Inclusive Sans and JetBrains Mono, bundled via Fontsource in the app; hosted in the Doop font library on the canvas |
| Brand mark | Provided squircle silhouette, one path in currentColor, exported as component BrandMark |
| App icon | Generated from the mark with amber tile and on-accent sd, in apps/desktop/src-tauri/icons |
| Screenshots | docs/shots in the repo for release notes |
| Canvas | https://doop.cyuber.work/c/Sy4bpYWdIF |

## 12. Traceability

| Feature | Screens | Components used | Engine commands | Design | App |
|---|---|---|---|---|---|
| Skills list and inspector | Skills | SkillRow, SectionHeader, ScopeHeader, StatTile, SidebarItem, AgentRow, Button, SearchField | scan, attach, detach | ready | partial (Skills view exists) |
| Favourites and tags | Favourites and tags | SkillRow, TagChip, StatTile, CheckRow | favorite, tag, scan filters | ready | not built |
| MCP servers | MCP | ServerRow, Toggle, StatTile, Button | mcp list, mcp on, mcp off | ready | partial (MCP view exists) |
| Agents and roots | Agents, Custom agent paths | AgentListRow, AgentRow, Field, Button | agents, config | ready | partial (Agents view exists) |
| Versions | Versions | VersionRow, StatTile, Button | versions, versions update, versions pin | ready | partial (Versions view exists) |
| Profiles | Profiles, Profile detail, Profile edit | ProfileListRow, ProfileRow, CheckRow, Field, TagChip | profiles, profile, profile apply | ready | not built |
| Usage | Usage | SessionRow, StatTile, ScopeHeader | usage | ready | partial (Usage view exists, token only) |
| Import | Import | CheckRow, Button | import, import dry run | ready | not built |
| Add source | Add source | Field, CheckRow, Button | add, add dry run | ready | not built |
| Agent access over MCP | Use from an agent | DialogCard pattern, Button | serve-mcp | ready | not built |
| Repository context | Repo switcher | RepoRow, SearchField | state, scan --repo | ready | not built |
| Onboarding | First run | BrandMark, Button | agents, scan | ready | not built |

Partial means the view renders real engine data, but does not yet match every section of the approved frame.

## 13. Open design items

1. Session view in the rail has no frame. Either design it or remove it from the rail until it exists.
2. Empty states are described in words but not drawn. Draw one frame per empty list if the app needs them.
3. Toast and inline error treatment is not drawn. The status bar message is the current rule.
4. Light theme small amber text contrast. Decide between accepting it or adding --color-accent-ink.
5. Fonts: resolved. Bundled from Fontsource, marks as inline SVG. Verify the mono numerals at 10 to 11 px in both themes during the parity pass.
6. Dialog primitives (DialogCard) are not used by any screen yet; the first real dialog should confirm the sizing.
7. Scrollbar styling in long lists and trees is not specified.
8. Window minimum width with the 232 px rail and 320 px inspector leaves 472 px for the list; confirm that is acceptable at 1024 px.

## 14. Change log

| Date | Change |
|---|---|
| 2026-12-11 | Board reorganised to one Design page plus Components page; screens paired dark and light per row |
| 2026-12-11 | Light accent aligned with dark accent (#E9B44C), on-accent darkened |
| 2026-12-11 | Button and input radius 12 px, shortcut radius 6 px, checkbox 18 px radius 6 with centered check |
| 2026-12-11 | All table body rows 36 px |
| 2026-12-11 | Brand mark replaces the text logo in every chrome |
| 2026-12-11 | Repo switcher added, Global pinned first, Add repo CTA in every chrome |
| 2026-12-11 | Profile detail and Profile edit added |
| 2026-12-12 | Currency removed from Usage; tokens only; SessionRow loses the cost column |
| 2026-12-12 | DSH specific paths and labels replaced with per agent language |
| 2026-12-12 | All 34 Design frames approved ready_for_dev |
