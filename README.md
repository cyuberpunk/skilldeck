<div align="center">

# skilldeck

**A workspace for AI coding-agent skills, profiles, MCP servers, and session telemetry.**

[![Go 1.24+](https://img.shields.io/badge/Go-1.24+-7AA2F7?style=flat-square&logo=go&logoColor=white)](https://go.dev)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-6EE7B7?style=flat-square&logo=python&logoColor=11141D)](https://www.python.org)
[![Bubble Tea](https://img.shields.io/badge/TUI-Bubble%20Tea%20%2B%20Lip%20Gloss-C4B5FD?style=flat-square)](https://github.com/charmbracelet/bubbletea)
[![License: MIT](https://img.shields.io/badge/License-MIT-FCD34D?style=flat-square)](LICENSE)

*Stop paying 20k+ prompt tokens for idle skills and unused MCP tool schemas on every turn.*

[Bahasa Indonesia](README-id.md) · [Changelog](CHANGELOG.md) · [Quick start](#quick-start) · [Screenshots](#screenshots) · [TUI guide](#the-tui) · [Tutorials](#tutorials) · [CLI](#cli-reference) · [Development](#development)

<br/>

<img src="docs/shots/desktop-skills-dark.png" alt="skilldeck desktop app on the Skills page in dark mode" width="900"/>

</div>

---

skilldeck keeps canonical agent skills in one library, then links only the skills a
task needs into the folders that DSH, Claude Code, Codex, Cursor, OpenCode, Grok,
Devin, OMP, Pi, and dozens of other agents already read.

It ships three surfaces over one Python engine:

- a **TUI** for browsing and editing the active set,
- a **CLI** for scripts, shell aliases, and agents,
- a **desktop app** for people who prefer a window.

The engine is the only writer. The TUI, CLI, and desktop app all call it through a
subprocess, so a change made in one surface is visible in the others.

## Screenshots

The desktop app is the main surface. Light and dark use the same layout and tokens.

<table>
  <tr>
    <td align="center">
      <b>Desktop app, light</b><br/>
      <img src="docs/shots/desktop-skills-light.png" alt="skilldeck desktop app on the Skills page in light mode" width="440"/>
    </td>
    <td align="center">
      <b>Desktop app, dark</b><br/>
      <img src="docs/shots/desktop-skills-dark.png" alt="skilldeck desktop app on the Skills page in dark mode" width="440"/>
    </td>
  </tr>
</table>

Three TUI details: scope grouping, collection grouping, and the connect overview.

<table>
  <tr>
    <td align="center">
      <b>TUI, skills grouped by scope</b><br/>
      <img src="docs/shots/tui-skills-scope.png" alt="skilldeck TUI showing project and global skill groups" width="280"/>
    </td>
    <td align="center">
      <b>TUI, skills grouped by collection</b><br/>
      <img src="docs/shots/tui-skills-collection.png" alt="skilldeck TUI showing skills grouped by collection" width="280"/>
    </td>
    <td align="center">
      <b>TUI, overview of what is connected</b><br/>
      <img src="docs/shots/tui-overview-connected.png" alt="skilldeck TUI overview of connected skills and MCP servers" width="280"/>
    </td>
  </tr>
</table>

Full desktop and TUI gallery with all 20 captures: [docs/screenshots.md](docs/screenshots.md).

### Desktop app

Download the macOS DMG from the [latest release](https://github.com/cyuberpunk/skilldeck/releases/latest). The build is unsigned and Apple Silicon only, so macOS shows a Gatekeeper warning on first launch.

The app does not bundle the engine or a Python runtime. It is a window over the same engine the CLI installs. Install the CLI first:

```bash
brew install cyuberpunk/tap/skilldeck
```

The app looks for the engine at `~/.agents/library/skills/skill-manager-engine/skill_manager.py` and needs Python 3.10 or newer. Without both it reports `engine not found: set SKILLDECK_ENGINE`.

## Why skilldeck exists

Every coding agent loads its skill catalog and connected MCP tool schemas into the
system prompt on every turn. Thirty skills and five MCP servers can add tens of
thousands of tokens before you type a single word.

The usual fix is to delete skills. The better fix is to keep them and control where
they are linked.

Two rules shape the design:

1. **The library is outside every load path.** Canonical skills live in
   `~/.agents/library/skills`. No agent scans that folder, so nothing loads by accident.
2. **A skill is active only where a symlink exists.** Global roots under the home
   directory decide what loads everywhere. Project roots inside a repository decide
   what loads for that repository.

Global does not mean "always". It means "linked into every detected global root".
Turning a skill off removes those links and leaves the library copy untouched.

### What a skill state means

| State | What exists | Where it loads |
|---|---|---|
| `both` | a global link and a project link | everywhere, including this repository |
| `global` | a global link | in every session for every agent |
| `project` | a project link | only in this repository |
| `source` | a real folder in a project root | only in this repository, and it is not the library copy |
| `dupe` | a real folder in a project root plus a global copy | the project copy shadows the global one |
| `link` | a symlink in a project root with no global link | only this repository |
| `off` | only the library copy | nowhere |
| `archived` | a folder under `~/.agents/library/archive` | nowhere |
| `pool` | a staged skill in `~/.dsh/skills-ondemand` | nowhere until linked |
| `orphan` | a folder with no `SKILL.md` and no links | nowhere |
| `broken` | a symlink whose target is gone | nowhere |

`source` and `dupe` are not the same thing. A source is a real skill folder that
has not been adopted into the library. A duplicate is a second copy of a skill that
already exists globally. skilldeck marks both, and the repair action keeps the global
copy as the canonical one.

### The link flow

```mermaid
flowchart LR
  S[Skill source<br/>folder or git URL] --> L[(Library<br/>~/.agents/library/skills)]
  L -->|global on| G[Global roots<br/>~/.dsh/skills, ~/.claude/skills, ...]
  L -->|attach| P[Project roots<br/>.agents/skills, .claude/skills, ...]
  G --> A[Agents]
  P --> A
  F[Profile JSON] -. replaces globals .-> G
  W[Whitelist] -. protects .-> G
```

### One task, end to end

```text
before
  pick the profile and attach the two skills this task needs
  skilldeck --profile coding --repo ~/project/api
  skilldeck --print skills --repo ~/project/api

during
  the agent session starts with a small catalog
  MCP servers stay as they are

after
  detach the task-only skill, or leave it for tomorrow
  skilldeck --turn-off api-design
```

Skill changes reach a running agent on its next skill read. MCP changes through
skilldeck are written only to DSH, which mounts its servers at startup, so a DSH
toggle needs a restart. Other agents own their MCP configuration and are shown
read-only. That asymmetry is why skilldeck is used at task boundaries, not in the
middle of a turn.

---

## Quick start

### Install

Homebrew on macOS or Linux:

```bash
brew install cyuberpunk/tap/skilldeck
```

From source:

```bash
git clone https://github.com/cyuberpunk/skilldeck.git
cd skilldeck
make test
make install
```

`make install` puts the binary at `~/.local/bin/skilldeck` and the engine at
`~/.agents/library/skills/skill-manager-engine/skill_manager.py`. Keep
`~/.local/bin` in your `PATH`.

Requirements:

- Go 1.24+ to build the TUI.
- Python 3.10+ for the engine. Standard library only, no pip packages.
- zstd for reading compressed DSH transcripts in `usage` and DSH schema measurement in `mcp measure`.
- A Nerd Font for the rounded capsule keys. Optional, the layout works without it.

### First run

```bash
cd ~/project/your-app
skilldeck
```

The first screen is the Skills list for the current repository. If the library is
empty, add something first:

```bash
# A local folder, scanned up to four levels deep for SKILL.md
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py add ~/Downloads/my-skills

# A git repository
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py \
  add https://github.com/obra/superpowers
```

`add` copies skills into the library but links nothing. New skills appear as `off`
until you turn them on or attach them.

---

## The TUI

Run `skilldeck` with no arguments for the current directory, or pass `--repo`:

```bash
skilldeck
skilldeck --repo ~/project/api
skilldeck --repo ~/project/api --group collection
skilldeck --repo ~/project/api --panel tree
```

### Screen map

```text
┌ workspace ────┬─ ❯ ~/project/api/{agents, claude}/skills ──────────────┬─ overview ─────┐
│ 1 Skills      │  project                                               │ budget / tree   │
│ 2 Profiles    │    ├─ find-skills                    ◉  2 agents   81  │ or connect      │
│ 3 MCP         │    ├─ impeccable                     ↪  4 agents  152  │                 │
│ 4 Usage       │    ╰─ api-design                     ○  1 agent    46  │                 │
│ 5 Session     │  global                                                │                 │
│ 6 Versions    │    ├─ async-rust                     ●  5 agents  104  │                 │
│ 7 Agents      │    ╰─ docs-writer                    ●  2 agents   73  │                 │
│ 8 Help        │  off                                                   │                 │
│               │    ╰─ old-prototype                  ○  0 agents   28  │                 │
├───────────────┴────────────────────────────────────────────────────────┴─────────────────┤
│ inspector / agent roots / skill tree                                                     │
└──────────────────────────────────────────────────────────────────────────────────────────┘
```

The rail hides on narrow terminals and a tab strip appears instead. The list,
overview, and inspector adapt to the width.

### Three ways to group

Press `t` to cycle. The choice is part of the view, not the data.

**Scope** is the default. It groups by where the skill is active. Inside a
repository the project section comes first, and a skill that is both global and
project appears there once. The project header is built from the roots that
actually hold skills:

```text
❯ ~/project/api/{agents, claude}/skills
  ├─ find-skills              ◉ 2 agents
  ╰─ api-design               ○ 1 agent
  global
  ├─ async-rust               ● 5 agents
  ╰─ docs-writer              ● 2 agents
```

**Collection** groups by the profile or repository that owns the skill. The owner
string is kept exactly as recorded, so `obra/superpowers` and
`anthropics/skills` stay capitalized. Hand-written skills go under
`local (hand-written)` and sort last.

**Flat** is one alphabetical list. It is the view for scanning, filtering, and
answering "what is this skill and where does it live" without opening groups.
Every row keeps a scope mark.

`f` filters the list before grouping: all, loaded, global, project, both, off,
broken.

### Read a row

```text
impeccable                      ↪  4 agents    152
```

- **name** is the library folder name.
- **mark** is the scope and the storage kind.
- **agents** counts the distinct agent roots that carry the skill. `.agents/skills`
  is one root even when thirteen agents read it.
- **cost** is the catalog token estimate.

| Mark | Meaning |
|---|---|
| `◉` | global and project. Red means duplicate real copies. |
| `↪` | a project entry that is a symlink into the library. |
| `●` | global. Open the Skill tree tab to see whether it is a link. |
| `○` | project-owned real folder, off, or archived. The inspector gives the exact state. |
| `◇` | staged in the on-demand pool. |
| `◈` | orphan, a folder with no skill file. |
| `✕` | broken link. |

A filled shape generally means the skill loads. A hollow shape means it does not.
The one exception is `source`: a real project folder loads, but it is not the
library copy, so it is drawn hollow to make the difference visible.

### Inspector and skill tree

The bottom panel has two tabs for the Skills view. Press `T` to switch.

**Inspector** answers "where does this skill load". It merges the old Folders and
Active in sections into one list:

```text
active in · 2 of 3
  ☑ .agents/skills      ~/project/api/.agents/skills
  ☑ .claude/skills      ~/project/api/.claude/skills   + staged
  ☐ .grok/skills        ~/project/api/.grok/skills
stored in ~/project/api/.agents/skills/impeccable
[ + Add another agent ]
```

The checkbox stages a change. It does not write yet. `stored in` names the root
that holds the real folder, which is the path to edit when the skill is hand-written.
There are no `dir` or `link` tags on agents: a symlink is a property of the skill,
not of the agent.

**Skill tree** is the same data as the list, grouped by root:

```text
.agents/skills
  ├─ find-skills              ↪
  ╰─ api-design               ▣
.claude/skills
  ╰─ find-skills              ↪

▣ source folder
↪ link to library
● duplicate data
○ off or archived
```

The tree updates when the list changes. Duplicate entries are marked red, and a
linked global entry keeps its link mark.

### Staged changes and Sync

Nothing about a link changes when you press a checkbox. The TUI stages changes
first, then applies them in one batch:

```text
  space / a / d / i
        |
        v
   staged changes
        |
        +-- S  Sync    -> engine attach/detach for each root
        +-- D  Discard -> drop the batch, write nothing
```

- `space` stages every root in the current panel scope on or off, based on whether
  any root currently carries the skill.
- `a` stages on, `d` stages off.
- `i` enters root focus, where `space` toggles one root at a time.
- The bar above the list shows the count. `S` applies. A failed root stays staged
  and the status line reports how many changes failed. `D` clears the batch.

Actions that are not link changes still apply immediately or use a confirmation:
`!` toggles the whitelist, `*` toggles a favorite, `x` arms Archive, and `R` arms
duplicate cleanup. A confirmation accepts `y`; any other key cancels.

### Keys

Navigation:

| Key | Action |
|---|---|
| `j` / `k` or `↓` / `↑` | Move |
| `g` / `G` | First / last row |
| `Tab` / `Shift+Tab` | Next / previous view |
| `1` to `8` | Skills, Profiles, MCP, Usage, Session, Versions, Agents, Help |
| `h` / `l` or `←` / `→` | Focus the rail or the main panel |
| `]` / `[` | Widen or narrow the overview column |
| `/` | Filter by name, `Esc` clears |
| `q` | Quit |

Skills:

| Key | Action |
|---|---|
| `t` | Cycle Scope, Collection, Flat |
| `f` | Cycle the scope filter |
| `Enter` | Fold or unfold a group |
| `space` | Stage all roots in the panel scope |
| `a` / `d` | Stage all roots on / off |
| `i` | Enter root focus |
| `S` / `D` | Sync or discard staged changes |
| `T` | Switch Inspector and Skill tree |
| `o` | Cycle the overview: budget, tree, connect |
| `x` | Archive the selected skill |
| `R` | Resolve duplicate data |
| `!` | Toggle the whitelist |
| `*` | Toggle a favorite |

Root focus:

| Key | Action |
|---|---|
| `j` / `k` | Move between roots |
| `space` | Stage that root on or off |
| `g` / `G` | First / last root |
| `S` / `D` | Sync or discard |
| `i`, `Enter`, or `Esc` | Leave root focus |

Profiles and MCP:

| Key | Action |
|---|---|
| `Enter` on a profile | Apply its project list only |
| `G` on a profile | Apply project and global lists |
| `space` on a DSH MCP server | Toggle it, with confirmation |
| `space` on any other MCP server | Read-only; edit that agent's own config |
| `!` on a DSH MCP server | Toggle its whitelist pin |

Agents:

| Key | Action |
|---|---|
| `Enter` | Show the skills that agent reads |
| `o` | Open its config directory |
| `O` | Open its first skill directory |
| `c` | Copy its config path |

### Overview panel

Press `o` to cycle three panels:

- **budget** is the prompt cost: catalog tokens, MCP schema tokens, and an activity
  sparkline.
- **tree** is the linked-root view. It answers which roots carry which skills.
- **connect** is what is wired into this repository: enabled MCP servers with tool
  counts, and project skills grouped by root.

Only enabled MCP servers and skills attached here appear in connect. A library-only
skill costs nothing here and stays out.

---

## Tutorials

### 1. Install a skill and turn it on globally

```bash
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py \
  add https://github.com/obra/superpowers
skilldeck --print skills --group flat
```

`add` copies the skills into the library. They show as `off`.

In the TUI:

1. Press `f` until the filter reads `global`.
2. Move to the skill.
3. Press `space` to stage it in every detected global root.
4. Press `S` to sync.

Or do it in one command:

```bash
skilldeck --turn-on superpowers
```

That turns the skill on globally and keeps the project links that already exist.
If you want a repository link too, use the TUI or `attach`.

Verify:

```bash
skilldeck --print skills --scope global
ls -l ~/.dsh/skills/superpowers
```

The link points at `~/.agents/library/skills/superpowers`.

### 2. Set up one repository without touching globals

```bash
cd ~/project/api
skilldeck
```

The inspector opens on project roots. Select a skill and press `space`. The
header changes from `project` to `both` once the global copy also exists. Press
`S` to write the project links.

To toggle one agent only, press `i`, move to the root, and press `space`. The
checkbox in the inspector shows the staged state before you sync.

To make a profile do the same thing:

```bash
skilldeck --profile coding --repo ~/project/api
```

`--profile` is project-only by default. It applies the profile's `project` list
and leaves the global set alone. Use `--with-global` when you really mean to
replace globals:

```bash
skilldeck --profile full --with-global --repo ~/project/api
```

Verify what the repository reads:

```bash
skilldeck --print skills --repo ~/project/api
skilldeck --print agents --repo ~/project/api
```

### 3. Switch between profiles

Profiles are JSON files under `~/.agents/skill-profiles`. A project profile is a
list of skills to attach in a repository. A global profile is a list to link into
global roots.

```bash
skilldeck --profile coding --repo ~/project/api
skilldeck --profile writing --repo ~/blog
skilldeck --profile full --with-global
```

In the TUI, go to Profiles (press `2`):

- `Enter` stages `profile-project`, the project-only apply.
- `G` stages `profile-global`, which replaces the global set.
- Press `y` at the confirmation prompt.

The whitelist survives every apply. A whitelisted skill cannot be turned off by a
profile, and its MCP server cannot be disabled.

### 4. Fix duplicate data

A duplicate is a real project folder next to a global copy of the same skill. The
project copy shadows the library, so edits go to the wrong place and the two drift
apart.

In the TUI the row carries a red `◉`, the inspector says `duplicate copies`, and
`R` arms the repair. The confirmation keeps the global copy, moves the duplicate
real folder into a backup, and replaces the project entry with a symlink.

From the CLI:

```bash
skilldeck --resolve-duplicate impeccable --repo ~/project/api
```

The default keep root is the global root. Content that differs is skipped, not
silently overwritten. The engine reports each root it changed.

Audit first if you are unsure:

```bash
skilldeck --audit
```

### 5. Repair links after moving the library

Moving `~/.agents` leaves symlinks pointing at the old path. Run the project
repair in three steps: relink what still matches the library, import project
folders that are missing from the library, then prune dangling links.

```bash
skilldeck --repair-project --repo ~/project/api
```

The same flow through the engine:

```bash
ENGINE=~/.agents/library/skills/skill-manager-engine/skill_manager.py
python3 "$ENGINE" audit
python3 "$ENGINE" relink --repo ~/project/api --dry-run
python3 "$ENGINE" import --repo ~/project/api --project-only --dry-run
python3 "$ENGINE" prune-links --repo ~/project/api --dry-run
```

Drop `--dry-run` only after the report looks right. `relink` compares
`SKILL.md`, skips real folders, and leaves content that differs alone. `import`
keeps a backup of each original folder. `prune-links` removes only links whose
target is gone.

### 6. Retire a skill without losing it

Three levels, from reversible to permanent:

```bash
# Off: remove every global link, keep the library copy
python3 "$ENGINE" global api-design off

# Archive: move the library copy aside and record the roots that had it
python3 "$ENGINE" archive api-design

# Bring it back
python3 "$ENGINE" unarchive api-design
```

Archive is not delete. The folder moves under `~/.agents/library/archive` and the state
file records which roots were linked, so `unarchive` relinks exactly those roots.
If a root now holds a real folder, it is skipped and reported.

In the TUI, `x` arms Archive and a second `y` applies it. Off is a staged root
change, not a destructive action.

### 7. Script it or call it from an agent

```bash
# Print a view without a TTY
skilldeck --print skills --color
skilldeck --print mcp --repo ~/project/api

# Machine-readable output
skilldeck --json --print skills | jq '.skills[] | {name, scope}'

# Apply a profile quietly from direnv
skilldeck --profile coding --repo "$PWD" >/dev/null

# Find what is loaded but never invoked
skilldeck --json --print usage
```

An MCP client can drive the engine directly:

```json
{
  "mcpServers": {
    "skilldeck": {
      "command": "python3",
      "args": ["/Users/you/.agents/library/skills/skill-manager-engine/skill_manager.py", "serve-mcp"]
    }
  }
}
```

---

## CLI reference

The CLI is the TUI state plus flags. It works without a TTY, which is what makes it
useful in scripts and from agents.

### Views and filters

| Flag | Meaning |
|---|---|
| `--print VIEW` | Print one view: `skills`, `profiles`, `mcp`, `usage`, `session`, `versions`, `agents`, `help` |
| `--json` | Machine-readable output |
| `--color` | Keep truecolor ANSI when printing |
| `--size WxH` | Render size for `--print`, default `126x40` |
| `--repo PATH` | Repository to inspect, default current directory |
| `--scope FILTER` | Filter the Skills view |
| `--group scope\|collection\|flat` | Grouping mode |
| `--flat`, `--tree` | Shortcuts for `--group flat` and `--group scope` |
| `--panel inspector\|tree` | Inspector or Skill tree panel |
| `--overview budget\|tree\|connect` | Right panel |
| `--agent ID` | Limit the view to one agent |
| `--favorite` | Only starred skills |
| `--tag TAG` | Only skills with a tag |
| `--rail-width N` | Workspace rail width |

### Actions

| Flag | Effect |
|---|---|
| `--profile NAME` | Apply a profile, project-only by default |
| `--with-global` | With `--profile`, also replace the global set |
| `--profile-scope project\|global` | Explicit profile scope |
| `--turn-on NAME` | Turn the skill on globally, keeping existing project links |
| `--turn-off NAME` | Remove the skill from every project and global root |
| `--resolve-duplicate NAME` | Collapse duplicate copies, keeping the global root |
| `--repair-project` | Relink, import missing project skills, prune dangling links |
| `--audit` | Report dangling links and library mismatches |

`--turn-off` is a blanket unlink. It does not archive and it does not delete the
library copy. `--turn-on` needs a library copy. If a skill exists only as a real
project folder, adopt it first:

```bash
python3 "$ENGINE" adopt api-design ~/project/api --root .claude/skills --scope project
```

### Examples

```bash
# A compact status line
skilldeck --json --print skills --scope loaded | jq '.skills | length'

# Inspect this repository exactly as the TUI sees it
skilldeck --repo . --print skills --group scope --panel tree

# Preview a profile change without opening the TUI
skilldeck --profile coding --repo .

# Script a cleanup
skilldeck --audit
skilldeck --repair-project --repo ~/project/api

# Version
skilldeck -v
```

### Direct engine commands

The engine is callable on its own. This is the layer to script when the TUI does not
expose a switch yet.

```bash
ENGINE=~/.agents/library/skills/skill-manager-engine/skill_manager.py

python3 "$ENGINE" scan --managed
python3 "$ENGINE" global rust-testing on
python3 "$ENGINE" global rust-testing off
python3 "$ENGINE" attach spec-driven-development ~/project/my-app
python3 "$ENGINE" detach spec-driven-development ~/project/my-app
python3 "$ENGINE" profiles
python3 "$ENGINE" profile coding --repo ~/project/my-app --no-global
python3 "$ENGINE" whitelist list
python3 "$ENGINE" whitelist add skill async-rust
python3 "$ENGINE" whitelist add mcp teable
python3 "$ENGINE" mcp list
python3 "$ENGINE" mcp measure
python3 "$ENGINE" usage --since 30 --repo ~/project/my-app
python3 "$ENGINE" add ~/Downloads/my-skills
python3 "$ENGINE" add https://github.com/owner/skills
python3 "$ENGINE" import --dry-run
python3 "$ENGINE" import --repo ~/project/my-app --project-only --dry-run
python3 "$ENGINE" cleanup api-design ~/project/my-app --keep .dsh/skills --dry-run
python3 "$ENGINE" favorite ui-taste on
python3 "$ENGINE" tag add ui-taste review
python3 "$ENGINE" config
```

`--dry-run` is supported by every write command that can preview a batch. Run it
before `import`, `cleanup`, `repair`, `relink`, and `prune-links` on a real home.

### Custom agent paths

An agent that is not in the built-in registry can still be managed by naming its
skill folders in `~/.config/skilldeck/agents.json`:

```json
{"global": [".myskills/skills"], "project": [".myskills/skills"]}
```

Paths are relative to the home folder for `global` and to the repository for
`project`. Absolute paths, `~`, and `..` are ignored. `skilldeck` reports which
entries were dropped through `config`.

---

## Supported agents

skilldeck covers every agent in the [Agent Skills specification](https://agentskills.io)
table, DSH and OMP included. Detection decides which roots receive links, so a skill
turn-on writes only into agents you actually run.

| Agent | Project root | Global root |
|---|---|---|
| DSH | `.dsh/skills` | `.dsh/skills` |
| Claude Code | `.claude/skills` | `.claude/skills` |
| Codex | `.agents/skills` | `.codex/skills` |
| Cursor | `.agents/skills` | `.cursor/skills` |
| Gemini CLI | `.agents/skills` | `.gemini/skills` |
| GitHub Copilot | `.agents/skills` | `.copilot/skills` |
| Grok Build | `.grok/skills` | `.grok/skills` |
| Devin for Terminal | `.devin/skills` | `.config/devin/skills` |
| OpenCode | `.agents/skills` | `.config/opencode/skills` |
| OMP | `.omp/skills` | `.omp/agent/skills` |
| Pi | `.agents/skills` | `.pi/agent/skills` |
| Windsurf | `.windsurf/skills` | `.codeium/windsurf/skills` |

<details>
<summary>All 78 supported agents</summary>

| Agent | ids | Project root | Global root |
|---|---|---|---|
| AiderDesk | `aider-desk` | `.aider-desk/skills/` | `.aider-desk/skills` |
| Amp | `amp` | `.agents/skills/` | `.config/agents/skills` |
| Antigravity | `antigravity` | `.agents/skills/` | `.gemini/config/skills` |
| AstrBot | `astrbot` | `data/skills/` | `.astrbot/data/skills` |
| Autohand Code CLI | `autohand-code` | `.autohand/skills/` | `.autohand/skills` |
| Augment | `augment` | `.augment/skills/` | `.augment/skills` |
| IBM Bob | `bob` | `.bob/skills/` | `.bob/skills` |
| Claude Code | `claude`, `claude-code` | `.claude/skills/` | `.claude/skills` |
| OpenClaw | `openclaw` | `skills/` | `.openclaw/skills` |
| Cline | `cline` | `.agents/skills/` | `.cline/skills` |
| Codex | `codex` | `.agents/skills/` | `.codex/skills` |
| Dexto | `dexto` | `.agents/skills/` | `.dexto/skills` |
| fx | `fx` | `.agents/skills/` | `.fx/skills` |
| Kimi Code CLI | `kimi-code-cli`, `kimi` | `.agents/skills/` | `.kimi/skills` |
| Loaf | `loaf` | `.agents/skills/` | `.loaf/skills` |
| Pi | `pi` | `.agents/skills/` | `.pi/agent/skills` |
| Sarvam Code | `sarvam-code` | `.agents/skills/` | `.sarvam/skills` |
| Warp | `warp` | `.agents/skills/` | `.warp/skills` |
| Zed | `zed` | `.agents/skills/` | `.agents/skills` |
| Zencoder | `zencoder` | `.agents/skills/` | `.zencoder/skills` |
| CodeArts Agent | `codearts-agent` | `.codeartsdoer/skills/` | `.codeartsdoer/skills` |
| CodeBuddy | `codebuddy` | `.codebuddy/skills/` | `.codebuddy/skills` |
| Codemaker | `codemaker` | `.codemaker/skills/` | `.codemaker/skills` |
| Code Studio | `codestudio` | `.codestudio/skills/` | `.codestudio/skills` |
| Command Code | `command-code` | `.commandcode/skills/` | `.commandcode/skills` |
| Continue | `continue` | `.continue/skills/` | `.continue/skills` |
| Cortex Code | `cortex` | `.cortex/skills/` | `.snowflake/cortex/skills` |
| Crush | `crush` | `.crush/skills/` | `.config/crush/skills` |
| Cursor | `cursor` | `.agents/skills/` | `.cursor/skills` |
| Deep Agents | `deepagents` | `.agents/skills/` | `.deepagents/agent/skills` |
| Devin for Terminal | `devin` | `.devin/skills/` | `.config/devin/skills` |
| Droid | `droid` | `.agents/skills/` | `.factory/skills` |
| Eve | `eve` | `agent/skills/` | `none (project only)` |
| Firebender | `firebender` | `.agents/skills/` | `.firebender/skills` |
| ForgeCode | `forgecode` | `.forge/skills/` | `.forge/skills` |
| Gemini CLI | `gemini`, `gemini-cli` | `.agents/skills/` | `.gemini/skills` |
| GitHub Copilot | `github-copilot`, `copilot` | `.agents/skills/` | `.copilot/skills` |
| Goose | `goose` | `.agents/skills/` | `.config/goose/skills` |
| Grok Build | `grok` | `.grok/skills/` | `.grok/skills` |
| Hermes Agent | `hermes-agent` | `.hermes/skills/` | `.hermes/skills` |
| inference.sh | `inference-sh` | `.inferencesh/skills/` | `.inferencesh/skills` |
| Jazz | `jazz` | `.jazz/skills/` | `.jazz/skills` |
| Junie | `junie` | `.junie/skills/` | `.junie/skills` |
| iFlow CLI | `iflow-cli` | `.iflow/skills/` | `.iflow/skills` |
| Kilo Code | `kilo` | `.agents/skills/` | `.kilo/skills` |
| Kimchi | `kimchi` | `.kimchi/skills/` | `.config/kimchi/harness/skills` |
| Kiro CLI | `kiro-cli`, `kiro` | `.kiro/skills/` | `.kiro/skills` |
| Kode | `kode` | `.kode/skills/` | `.kode/skills` |
| Lingma | `lingma` | `.lingma/skills/` | `.lingma/skills` |
| MCPJam | `mcpjam` | `.mcpjam/skills/` | `.mcpjam/skills` |
| MiniMax Code | `minimax-code` | `.minimax/skills/` | `.minimax/skills` |
| Mistral Vibe | `mistral-vibe` | `.vibe/skills/` | `.vibe/skills` |
| Moxby | `moxby` | `.moxby/skills/` | `.moxby/skills` |
| Mux | `mux` | `.mux/skills/` | `.mux/skills` |
| OpenCode | `opencode` | `.agents/skills/` | `.config/opencode/skills` |
| OpenHands | `openhands` | `.openhands/skills/` | `.openhands/skills` |
| Ona | `ona` | `.ona/skills/` | `.ona/skills` |
| Posit Assistant | `posit-assistant` | `.posit/assistant/skills/` | `.posit/assistant/skills` |
| Qoder | `qoder` | `.qoder/skills/` | `.qoder/skills` |
| Qoder CN | `qoder-cn` | `.qoder/skills/` | `.qoder-cn/skills` |
| Qwen Code | `qwen-code`, `qwen` | `.qwen/skills/` | `.qwen/skills` |
| Reasonix | `reasonix` | `.reasonix/skills/` | `.reasonix/skills` |
| Rovo Dev | `rovodev` | `.rovodev/skills/` | `.rovodev/skills` |
| Roo Code | `roo` | `.roo/skills/` | `.roo/skills` |
| Tabnine CLI | `tabnine-cli` | `.tabnine/agent/skills/` | `.tabnine/agent/skills` |
| Terramind | `terramind` | `.terramind/skills/` | `.terramind/skills` |
| Tinycloud | `tinycloud` | `.tinycloud/skills/` | `.tinycloud/skills` |
| Trae | `trae` | `.trae/skills/` | `.trae/skills` |
| Trae CN | `trae-cn` | `.trae/skills/` | `.trae-cn/skills` |
| Windsurf | `windsurf` | `.windsurf/skills/` | `.codeium/windsurf/skills` |
| ZCode | `zcode` | `.zcode/skills/` | `.zcode/skills` |
| Zenflow | `zenflow` | `.zencoder/skills/` | `.zencoder/skills` |
| Neovate | `neovate` | `.neovate/skills/` | `.neovate/skills` |
| Pochi | `pochi` | `.pochi/skills/` | `.pochi/skills` |
| PromptScript | `promptscript` | `.agents/skills/` | `none (project only)` |
| AdaL | `adal` | `.adal/skills/` | `.adal/skills` |
| DSH | `dsh` | `.dsh/skills/` | `.dsh/skills` |
| OMP | `omp` | `.omp/skills/` | `.omp/agent/skills` |

</details>

Adding an agent is one row in `packages/engine/agent_registry.py`: name, CLI ids,
project skill root, global skill root. Detection, the Agents page, and link writes
all read that table.

---

## MCP servers across agents

The MCP view reads each installed agent's user-level MCP configuration. It groups
rows by agent and names the source file in the inspector. A server that appears in
two agents is two rows with independent state.

| Agent | Config file | Servers key |
|---|---|---|
| DSH | `~/.dsh/storages/mcp_manager.json` | `tables.servers` |
| Claude Code | `~/.claude.json` | `mcpServers` |
| Cursor | `~/.cursor/mcp.json` | `mcpServers` |
| OpenCode | `~/.config/opencode/opencode.json` or `.jsonc` | `mcp` |
| Grok Build | `~/.grok/config.toml` | `mcp_servers` |
| OMP | `~/.omp/agent/mcp.json` | `mcpServers` |
| Command Code | `~/.commandcode/mcp.json` | `mcpServers` |
| Devin for Terminal | `~/.config/devin/mcp_config.json` | `mcpServers` |
| Windsurf | `~/.codeium/windsurf/mcp_config.json`, `~/.codeium/windsurf-next/mcp_config.json`, or the Devin file | `mcpServers` |
| Kiro CLI | `~/.kiro/settings/mcp.json` | `mcpServers` |
| Pi | `~/.pi/agent/mcp.json` | `mcpServers` |
| Hermes Agent | `~/.hermes/config.yaml` | `mcp_servers` |
| Qoder CN | `~/.qoder-cn/settings.json` or `~/.qoder-cn/mcp.json` | `mcpServers` |
| Zed | `~/.config/zed/settings.json` | `context_servers` |
| fx | `~/.fx/mcp.json` | `mcpServers` |

Only DSH rows are switchable here. A toggle writes DSH's MCP manager storage and
needs a DSH restart. Every other row is read-only. The inspector gives the exact
config path, and you change the file in that agent.

Presence counts as on, unless the agent documents an enable flag that says off.
Undocumented fields inside an entry are ignored. `mcp measure` and the schema token
and tool counts are measured from DSH session transcripts. Other agents show empty
numbers because those sessions are not measured yet.

This release reads user-level MCP configs only. Per-project MCP scopes are not shown.

```bash
python3 "$ENGINE" mcp list
python3 "$ENGINE" mcp list --json
python3 "$ENGINE" mcp measure
```

---


## Profiles and whitelist

Profiles live in `~/.agents/skill-profiles/<name>.json`:

```json
{
  "name": "coding",
  "description": "Skills for the current task",
  "global": [],
  "project": [],
  "mcp": []
}
```

A new profile starts with an empty description and no skills or MCP servers
selected. Add a short description and tick only what the task needs. The description
is free text, so use whatever makes sense for the work.

- Applying a profile validates every skill before writing anything.
- A project-only apply reads `project` and leaves globals alone.
- A with-global apply reads both lists and replaces the global set, except
  whitelisted entries.
- Whitelisted skills and MCP servers stay active across every profile switch and
  refuse `global <name> off` or `mcp off <name>` until unpinned.

The desktop Skills list opens on the global scope. Profile detail has two separate
actions, Apply to project and Apply with global, so replacing the global set is
always a deliberate choice.

---

## Where disabled skills go

```text
~/.agents/library/skills/<name>       canonical, never scanned by agents
          |
          +-- global off -----------> links removed, folder stays
          |
          +-- archive --------------> ~/.agents/library/archive/<name>-<stamp>
          |
          +-- delete / purge -------> folder and links removed
```

| Action | Folder moves? | Reversible? | Command |
|---|---|---|---|
| global off | no | yes, turn on again | `global <name> off` |
| project detach | no | yes, attach again | `detach <name> <repo>` |
| archive | yes, to the archive | yes, `unarchive` | `archive <name>` |
| purge | no, deleted | no | `purge <name>` |

Nothing is removed from the library by turning a skill off. That is deliberate: a
skill manager that loses work once is not a tool you use twice. Purge exists, but
it is a second step after archive and refuses an unarchived skill.

---

## Data layout

```text
~/.agents/
├── library/skills/<name>/SKILL.md    canonical library, outside every load path
├── library/archive/<name>-<stamp>    archived library copies
├── skill-profiles/<name>.json        hand-editable profiles
└── skill-state.json                  active profile, whitelist, usage, caches, 0600

~/.dsh/
├── skills/                           DSH global root
├── import-backup/                    backups made by import
└── storages/mcp_manager.json         DSH MCP enable flags, 0600

repo/
├── .agents/skills/                   shared project root
├── .claude/skills/                   Claude Code project root
├── .grok/skills/                     Grok project root
└── ...
```

Architecture in this repository:

```text
apps/
├── cli/skilldeck/                    Go TUI: model, keys, engine subprocess
│   ├── main.go
│   ├── ui.go
│   ├── view.go
│   └── main_test.go
└── desktop/                          Tauri 2 desktop app
packages/engine/
├── skill_manager.py                  the only writer
├── session.py                        catalog preview and upstream checks
├── agents.py                         agent detection
├── agent_registry.py                 78 agent definitions
└── run-tests.sh
```

The engine writes state atomically with `0600` permissions. It never deletes a real
folder it did not create. A symlink is the link, a real folder is the skill.

---

## Desktop app

`apps/desktop` is a Tauri 2 shell with a plain TypeScript frontend. The Python
engine stays the only writer. macOS only for now, unsigned, no installer.

```bash
pnpm install --ignore-scripts
pnpm -C apps/desktop check && pnpm -C apps/desktop test
pnpm -C apps/desktop build
make desktop-app
```

Open the `.app` bundle, not the bare binary: macOS takes the Dock icon from the
bundle. Python 3.10 or newer is required at runtime. Requirements, screens, and
limits live in [docs/desktop.md](docs/desktop.md).

## Landing page

The landing page is live at [skilldeck.cyuber.work](https://skilldeck.cyuber.work/).
The static source lives in `site/`. It is a dependency-free build of the Doop
design: one HTML file, local fonts and images, and a small script for the
animated dither field, switchboard, Copy buttons, and anchor scrolling. No
build step is required.

```bash
python3 -m http.server 4173 --bind 127.0.0.1 --directory site
# open http://127.0.0.1:4173/
```

Cloudflare Pages project `skilldeck` serves a direct upload from `site/` at
the custom domain. Deployment commands are in
[site/README.md](site/README.md). Design rationale is in
[docs/landing-style.md](docs/landing-style.md).

---

## Development

```bash
# Full verification: Python engine suites, go vet, Go TUI tests
make test

# Build a local binary without installing it
make build

# Preview a view in the terminal
./skilldeck --repo . --print skills --color

# One test
GOCACHE=$PWD/.gocache GOPATH=$PWD/.gopath GOFLAGS=-mod=mod \
  go test -v ./apps/cli/skilldeck -run TestTreeUsesRoundedCorners

# Constraints check
make check-constraints
```

The TUI is Bubble Tea and Lip Gloss. The engine is standard-library Python. The
desktop frontend is plain TypeScript and UnoCSS. New behavior goes through the
engine first, then the surfaces call it.

### Troubleshooting

**A skill is off after I turned it on.** Check the filter. `off` hides links, and
a broken link is hidden until you ask for it with `f`.

**The TUI shows a skill but attach fails with "not in library".** The entry is a
project-only folder or a link to a folder outside the library. Adopt it first:

```bash
python3 "$ENGINE" adopt <name> <repo> --root <root> --scope project
```

**A profile reapplied old globals.** You used `G` or `--with-global`. The project
apply is `Enter` or plain `--profile`.

**MCP changes do not show up.** DSH mounts MCP servers at startup. Restart DSH after
a skilldeck MCP toggle. A toggle made inside DSH's own MCP manager needs no restart.
MCP rows for other agents are read-only; edit the config file named in the
inspector, then restart that agent.

**The desktop app shows a permission error for `~/.agents/.skill-state.json.tmp`.**
The app is running under a sandboxed launcher. Start it from your own terminal, or
give the bundle full disk access.

**A symlink points somewhere unexpected.** Run `skilldeck --audit`. A link is
removed by detach even when it points outside the library, but a real folder is
never deleted.

---

## Security model

- **Path safety:** every skill, profile, and MCP name is validated against
  `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$` before any filesystem join. `..`, `/`, hidden
  dotfiles, and empty names are rejected.
- **No destructive overwrites:** real directories in global or project targets are
  never deleted or replaced.
- **Atomic private writes:** state and MCP storage use a temporary file in the target
  directory, `0600`, then `os.replace`.
- **No shell interpolation:** Go and Python use argument arrays, never a shell.

---

## License

[MIT](LICENSE) © 2026 cyuberpunk
