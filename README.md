<div align="center">

# skilldeck

**A fast 3-pane terminal manager for AI coding-agent skills, profiles, MCP servers, and session telemetry.**

[![Go 1.24+](https://img.shields.io/badge/Go-1.24+-7AA2F7?style=flat-square&logo=go&logoColor=white)](https://go.dev)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-6EE7B7?style=flat-square&logo=python&logoColor=11141D)](https://www.python.org)
[![Bubble Tea](https://img.shields.io/badge/TUI-Bubble%20Tea%20%2B%20Lip%20Gloss-C4B5FD?style=flat-square)](https://github.com/charmbracelet/bubbletea)
[![License: MIT](https://img.shields.io/badge/License-MIT-FCD34D?style=flat-square)](LICENSE)

*Stop paying 20k+ prompt tokens for idle skills and unused MCP tool schemas on every turn.*

[Install](#install) · [Usage](#usage) · [Profiles & Whitelist](#profiles-and-whitelist) · [Power Hacks](#hacks-and-workflows) · [Development](#how-to-develop) · [Contributing](CONTRIBUTING.md)

<br/>

<img src="docs/shots/skills.png" alt="skilldeck 3-pane workspace" width="900"/>

</div>

---

## Why skilldeck exists

Every coding agent loads its global skill catalog and connected MCP tool schemas into the system prompt on **every single turn**. When you collect 30+ skills and 5+ MCP servers across DSH, Claude Code, OpenCode, OMP, Pi, and Codex, your prompt balloons before you even type a message.

Worse, storing your canonical skill library directly inside `~/.agents/skills` means agents that scan `~/.agents/skills` as a global root load **everything**, making "global off" a no-op.

**skilldeck** fixes this with two simple ideas:

1. **Keep the library out of load paths:** Canonical skills live in `~/.agents/library/skills`. Nothing loads that folder automatically.
2. **Manage active sets via symlinks and profiles:** Switch between `coding`, `design`, `writing`, `ops`, or custom profiles from any directory, pin must-have skills/MCPs to an **always-on whitelist**, and inspect real invocation counts from your session transcripts.

---

## Screenshots

<table>
  <tr>
    <td align="center">
      <b>Profiles</b><br/>
      <img src="docs/shots/profiles.png" alt="Profiles view" width="440"/>
    </td>
    <td align="center">
      <b>MCP Servers & Token Cost</b><br/>
      <img src="docs/shots/mcp.png" alt="MCP servers view" width="440"/>
    </td>
  </tr>
  <tr>
    <td align="center">
      <b>Transcript Usage Telemetry (30d)</b><br/>
      <img src="docs/shots/usage.png" alt="Usage view" width="440"/>
    </td>
    <td align="center">
      <b>Keyboard Shortcuts</b><br/>
      <img src="docs/shots/help.png" alt="Help view" width="440"/>
    </td>
  </tr>
  <tr>
    <td align="center">
      <b>Session Cost Preview</b><br/>
      <img src="docs/shots/session.png" alt="Session preview" width="440"/>
    </td>
    <td align="center">
      <b>Upstream Version Check</b><br/>
      <img src="docs/shots/versions.png" alt="Versions" width="440"/>
    </td>
  </tr>
  <tr>
    <td align="center">
      <b>Installed Agents</b><br/>
      <img src="docs/shots/agents.png" alt="Agents" width="440"/>
    </td>
    <td align="center">
      <b>Skills That Do Not Load</b><br/>
      <img src="docs/shots/idle.png" alt="Off scope" width="440"/>
    </td>
  </tr>
</table>

---

## Features

- **3-pane adaptive workspace:** Left `workspace` navigation rail, center tabular list with rounded capsule pills, right stacked `inspector` + `overview` telemetry (degrades cleanly to 2-pane and 1-pane on narrow terminals).
- **Multi-agent symlink sync:** Manages global and per-project skill links for **DSH**, **Claude Code**, **OpenCode**, **OMP**, **Pi**, and **Codex** from one place.
- **Profiles that cleanly swap globals:** Applying a profile replaces the active global set so yesterday's skills do not leak into today's task.
- **Always-on whitelist (`!`):** Pin critical skills and MCP servers so they survive every profile switch and refuse accidental disable.
- **MCP cost visibility:** Reads `~/.dsh/storages/mcp_manager.json` and measures exact per-server tool counts and prompt token costs from recent DSH transcripts (`mcp measure`).
- **Real usage tracking:** Scans DSH (`.jsonl.zstd`), Claude Code (`.jsonl`), and OMP (`.jsonl`) transcripts with incremental per-file caching (~0.2s warm).
- **Session cost preview:** Shows what every agent sends at chat start (catalog lines plus MCP schemas) separately from skill bodies that load only on invocation.
- **Upstream version check:** Compares each library skill with the repository it came from and flags outdated, current, or unpinned, cached for 6 hours.
- **Scriptable & agent-friendly:** Non-interactive `--print`, `--json`, `--color`, and `--profile` flags work without a TTY.
- **Safe by default:** Never deletes or overwrites real directories, rejects path traversal names, and writes state files atomically with `0600` permissions.

---

## Supported agents

Two capabilities, deliberately separated: **link management** (`attach`, `global`, profiles) writes symlinks into the roots an agent reads, and **detection** only reports what is installed.

| Agent | Binary | User skill root | Managed |
|---|---|---|---|
| DSH | `dsh` | `~/.dsh/skills`, `~/.agents/skills` | yes |
| Claude Code | `claude` | `~/.claude/skills` | yes |
| Codex | `codex` | `~/.codex/skills` | yes |
| OpenCode | `opencode` | `~/.config/opencode/skills` | yes |
| OMP | `omp` | `~/.omp/agent/skills` | yes |
| Pi | `pi` | `~/.pi/agent/skills` | yes |
| Grok | `grok` | `~/.grok/skills` | yes |
| Devin | `devin` | none observed | detect only |
| Cursor | `cursor` | none observed | detect only |
| Gemini CLI | `gemini` | none observed | detect only |

Project roots: `.agents/skills` and `.claude/skills` are always linked. `.opencode/skills`, `.omp/skills`, `.codex/skills`, `.pi/skills`, and `.grok/skills` are linked when the repository already has them.

`detect only` means the agent appears on the Agents page because its config directory exists, but no skills directory was found, so skilldeck has nothing to link into. If a future release of that agent gains a skills root, add it to `AGENTS` in `engine/agents.py` (detection) and to `GLOBAL_TARGETS` / `PROJECT_TARGETS` in `engine/skill_manager.py` (management).

Adding an agent is two entries, no other code changes:

    # engine/agents.py
    {"key": "newagent", "name": "New Agent", "binary": "newagent", "home": ".newagent",
     "skills": [".newagent/skills"], "projects": [".newagent/skills"],
     "mcp": ".newagent/mcp.json", "mcp_kind": "mcpServers"}

    # engine/skill_manager.py
    GLOBAL_TARGETS  += [".newagent/skills"]
    PROJECT_TARGETS += [".newagent/skills"]

---

## Install

### Prerequisites

- **Go 1.24+** (to build the TUI binary)
- **Python 3.10+** (standard library only, zero pip dependencies)
- **zstd** (optional, required only for reading compressed DSH transcripts in `usage` / `mcp measure`)
- A **Nerd Font** (such as JetBrains Mono Nerd Font) for rounded capsule pills (`` / ``)

### Homebrew (macOS & Linux)

```bash
brew tap cyuberpunk/tap
brew install skilldeck
```

Or in one command:

```bash
brew install cyuberpunk/tap/skilldeck
```

### Build from source

```bash
git clone https://github.com/cyuberpunk/skilldeck.git
cd skilldeck
make test
make install
```

`make install` puts the TUI binary at `~/.local/bin/skilldeck` and the engine at `~/.agents/library/skills/skill-manager-engine/skill_manager.py`. Make sure `~/.local/bin` is in your `PATH`.

---

## Usage

### Interactive TUI

Run `skilldeck` from any repository (or any folder):

```bash
# Open the TUI for the current directory
skilldeck

# Target a specific repository
skilldeck --repo ~/project/my-app

# Apply a profile first, then open the TUI (exits cleanly with code 0 when piped / no TTY)
skilldeck --profile coding
skilldeck --profile design --repo ~/project/landing-page
```

### Keyboard navigation

| Key | Action |
|---|---|
| `j` / `k` or `↑` / `↓` | Move cursor |
| `g` / `G` | Jump to first / last row |
| `Tab` / `Shift+Tab` | Cycle views smoothly |
| `1`-`8` | Jump to Skills, Profiles, MCP, Usage, Session, Versions, Agents, Help |
| `f` | Cycle the scope filter: all, loaded, global, project, both, off |
| `Enter` | Fold or unfold the selected source collection |
| `t` | Switch between grouped tree and flat list |
| `o` | Switch the overview panel: budget or connect |
| `]` / `[` | Widen or narrow the overview column |
| `o` | Agents panel: open the selected agent config dir in your file manager |
| `O` | Agents panel: open its first skill directory |
| `c` | Agents panel: copy its config path to the clipboard |
| `h` / `l` or `←` / `→` | Switch focus between left `workspace` rail and main panel |
| `/` | Filter skills by name (`Esc` resets) |
| `Space` | Toggle global skill on/off or toggle MCP server (confirms `y/n`) |
| `!` | Pin or unpin item in the always-on whitelist |
| `a` / `d` | Attach / detach skill in the current repository |
| `Enter` | Apply selected profile (or focus main panel from sidebar) |
| `q` | Quit |

### Non-interactive CLI & JSON output

Great for shell scripts, status bars, and AI agents:

```bash
# Print any view without a TTY (add --color to keep truecolor ANSI)
skilldeck --print skills
skilldeck --print mcp --color

# Machine-readable JSON
skilldeck --json --print skills
skilldeck --json --print profiles
skilldeck --json --print mcp
skilldeck --json --print usage
```

### Direct engine commands

```bash
ENGINE=~/.agents/library/skills/skill-manager-engine/skill_manager.py

python3 "$ENGINE" scan --managed
python3 "$ENGINE" global rust-testing on
python3 "$ENGINE" attach spec-driven-development ~/project/my-app
python3 "$ENGINE" detach spec-driven-development ~/project/my-app
python3 "$ENGINE" profiles
python3 "$ENGINE" profile coding --repo ~/project/my-app
python3 "$ENGINE" whitelist list
python3 "$ENGINE" whitelist add skill async-rust
python3 "$ENGINE" whitelist add mcp teable
python3 "$ENGINE" whitelist remove skill async-rust
python3 "$ENGINE" mcp list
python3 "$ENGINE" mcp measure
python3 "$ENGINE" mcp off DoopDesign
python3 "$ENGINE" usage --since 30 --repo ~/project/my-app
python3 "$ENGINE" audit
```

---

## How to use skilldeck

### Activate a skill globally

A global skill loads in every session of the agent it is linked into.

    skilldeck                     # press 1 for Skills, move with j/k
    space                         # toggle global on/off (asks y/n)

Or from a shell:

    ENGINE=~/.agents/library/skills/skill-manager-engine/skill_manager.py
    python3 "$ENGINE" global rust-testing on
    python3 "$ENGINE" global rust-testing off

Global writes a symlink into every agent home it supports: \`~/.dsh/skills\`, \`~/.claude/skills\`, \`~/.config/opencode/skills\`, \`~/.omp/agent/skills\`, \`.pi/agent/skills\`, \`~/.codex/skills\`. The skill stays off until you turn it on again.

### Activate a skill for one project only

A project skill loads only when the agent runs inside that repository.

    cd ~/project/my-app
    skilldeck                      # press a on a skill to attach
    skilldeck --repo ~/project/my-app

Or:

    python3 "$ENGINE" attach spec-driven-development ~/project/my-app
    python3 "$ENGINE" detach spec-driven-development ~/project/my-app

Attach writes \`.agents/skills/<name>\` and \`.claude/skills/<name>\` in that repo. Detach removes only symlinks the engine owns; it never deletes a real directory. Repos that already have \`.opencode/skills\`, \`.omp/skills\`, \`.pi/skills\`, or \`.codex/skills\` are linked too.

### Use a profile instead of toggling one by one

A profile is a named set of globals and project skills.

    skilldeck --profile coding
    python3 "$ENGINE" profile coding --repo ~/project/my-app
    python3 "$ENGINE" profiles

Applying a profile replaces the active global set: skills not listed stop loading. Whitelisted skills survive that replacement.

### MCP servers

    skilldeck                      # press 3 for MCP, space toggles (asks y/n)
    python3 "$ENGINE" mcp list
    python3 "$ENGINE" mcp measure
    python3 "$ENGINE" mcp off DoopDesign

A toggle writes \`~/.dsh/storages/mcp_manager.json\`. Restart DSH to apply it, because the running process mounted the old server set.

\`mcp measure\` reads the newest DSH transcript, counts each server's tools, and caches the exact schema cost. Run it after adding or removing a server.

### Estimated cost per session

Press 5 for Session. Each row is one agent and the tokens it sends when a chat starts.

| What | When it is sent | Rough size here |
|---|---|---|
| Skill catalog line (\`- name: description\`) | Once at chat start, reused from cache | ~104 tok per skill |
| Skill body (whole SKILL.md) | Only when the skill is invoked | ~1.7k tok per skill |
| MCP tool schemas | Once at chat start, per enabled server | ~16.7k tok for 2 servers |

The Skills view now shows the catalog number, because that is what every session pays. The inspector shows both: \`CATALOG\` per session start, \`BODY\` only when invoked.

To measure from a shell:

    python3 "$ENGINE" preview --repo ~/project/franplus

    agent      skills  catalog     mcp   total  bodies
    dsh            13     1533   16652   18185   26448
    claude         16     1787       0    1787   31951
    opencode       40     4770       0    4770  151207

Read it as: DSH sends 1,533 tokens of skill lines plus 16,652 tokens of MCP schemas, so ~18k before the first message. Claude sends 1,787. Bodies are the cost you would pay only if every listed skill were loaded in full.

### Continuous chat

The catalog and MCP schemas are part of the prompt prefix, sent once and then reused from the provider cache. A long conversation does not re-pay the catalog on every turn; it pays cache reads. What grows during a chat is the transcript, not the skill catalog.

Two things still cost on every step:

- A cache miss. Adding a server, changing the catalog, or switching model clears the prefix and the whole prefix is re-sent.
- A body load. Invoking a skill inserts its full text into the transcript, and that text stays for the rest of the session.

So the lever is what is enabled globally, not how long you talk.

### Preview at session start

Press 5. The list shows per agent: skill count, catalog cost, and MCP cost. Selecting an agent lists the exact skills it would see and where each one comes from (\`user:.dsh/skills\`, \`repo:.claude/skills\`). Agents differ: Claude reads \`~/.claude/skills\`, DSH reads \`~/.dsh/skills\` plus \`~/.agents/skills\`, OpenCode reads its own tree. The preview measures each file the agent would actually read, so the numbers are comparable.

### Is a skill up to date?

Press 6 for Versions. Every library skill is compared with the repository it was installed from.

| Status | Meaning |
|---|---|
| \`current\` | Local file matches upstream at the pinned commit or HEAD |
| \`outdated\` | Upstream moved, or the content hash differs |
| \`unpinned\` | Installed without a commit and the lock has no repo path |
| \`local\` | Not installed from a repository |
| \`unknown\` | Upstream not reachable |

    python3 "$ENGINE" versions
    python3 "$ENGINE" versions --refresh
    python3 "$ENGINE" versions --json

Checks use the GitHub API against the recorded source and are cached for 6 hours, so opening the panel is instant after the first run. Press \`r\` to force a recheck.
---


The list is a tree grouped by the collection each skill came from, so you can see
at a glance that twelve skills belong to `addyosmani/agent-skills` and five to
`rewrite-rs/skills`.

```
◉ addyosmani/agent-skills                                        12
  ON global ├─ code-review-and-quality             ━────  189
  ON global ├─ debugging-and-error-recovery        ━────  201
  ON global ╰─ security-and-hardening              ━─────  244
◉ rewrite-rs/skills                                               5
  ON global ├─ async-rust                          ━────  104
  ON global ╰─ rust-testing                        ━────   97
```

`Enter` folds the selected collection, `t` switches to a flat list. The group name
comes from the `source` field in `~/.agents/.skill-lock.json`, so it is the repo the
skill was installed from, not the agent that loads it. Hand-written skills land in
`local (hand-written)`. Two sources carry a friendlier label on purpose:
`tersio/pstack` shows as `pstack (Lauren)`.

The tab strip hides itself when the terminal is wide enough for the `workspace`
rail, since the rail already lists every view. Narrow terminals drop the rail and
bring the tabs back.

### Which skills are actually loading

Every row starts with one icon and a colour. No pills, no `ON`/`OFF` prefix:
the icon shape carries that meaning.

| Icon | Scope | Meaning |
|---|---|---|
| `◉` | `both` | linked globally and in this repository |
| `●` | `global` | linked into the user-level roots, so every session of that agent pays for it |
| `○` | `project` | linked only into a skill root that exists in this repository |
| `◇` | `pool` | staged in `~/.dsh/skills-ondemand`, not linked yet |
| `·` | `off` | sits in `~/.agents/library/skills` and is linked nowhere, so it never loads |
| `✕` | `broken` | a link points at a directory that no longer exists |
| `▣` | `archived` | moved to `~/.dsh/skill-archive` |

A filled shape means the skill loads right now; hollow or tiny means it does not.
The worst state to have is a skill you believe is loading and is not: that is `off`.

### Grouping

The list is grouped by scope by default, so the first thing you read is how many
skills are global, project-only, and idle:

```
◉ both                                                          2
  ├─ find-skills                       ━─────────     81
  ╰─ impeccable                        ━─────────    152
● global                                                       51
  ├─ agent-canvas                      ━─────────     42
  ╰─ async-rust                        ━─────────    104
○ project                                                       4
· off                                                          11
```

Press `t` to cycle the grouping: **scope**, then **collection** (the repo a skill
was installed from, such as `addyosmani/agent-skills` or `pstack (Lauren)`), then
**flat**. Press `Enter` to fold the group under the cursor. Inside a group the
scope cell is dropped, because the header already names it.

The tab strip hides itself when the terminal is wide enough for the `workspace`
rail, since the rail already lists every view. Narrow terminals drop the rail and
bring the tabs back.

### What the overview panel shows

Press `o` to switch the right panel.

**budget** (default) is the prompt cost: total catalog tokens, MCP schema tokens,
and an activity sparkline.

**connect** answers what is wired into this repository right now:

```
MCP CONNECTED 2
● DoopDesign 74 tools
● teable 13 tools
config ~/.dsh/storages/mcp_manager.json
─────────────────────────
PROJECT SKILLS 12
◉ .agents/skills
├─ documentation-and-adrs
├─ planning-and-task-breakdown
╰─ spec-driven-development
◉ .claude/skills
├─ find-skills
╰─ impeccable
```

Only enabled MCP servers and skills attached to this repo are listed. Library-only
skills stay out, because they cost nothing here. Each skill shows the root that
links it.

Widen or narrow the column with `]` and `[`. The default is a little wider than a
quarter of the terminal, and the width clamps between 24 and 46 columns.
### Which agents are installed

Press 7 for Agents. Only agents detected on this machine appear, so the page never lists a provider you do not run.

| Column | Meaning |
|---|---|
| `AGENT` | canonical name |
| `MANAGER` | who installed the binary: `mise`, `npm`, `pnpm`, `yarn`, `bun`, `brew`, or `local` |
| `SKILLS` | skills that agent reads right now, user roots plus this repo |
| `VERSION` | first line of `<binary> --version` |

Detection combines `PATH` lookups with config directories (`~/.claude`, `~/.codex`, `~/.config/opencode`, `~/.omp`, `~/.pi`, `~/.grok`, `~/.devin`, `~/.cursor`, `~/.gemini`, `~/.dsh`). An agent with a config directory but no binary still appears, and its inspector says so. From a shell:

    python3 "$ENGINE" agents --repo ~/project/app
    python3 "$ENGINE" agents --json | jq '.agents[] | {name, manager, skills, mcp}'

### Repair links after moving the library

Moving the library leaves symlinks pointing at the old path. Audit them, then relink the ones whose skill still exists:

    python3 "$ENGINE" audit
    python3 "$ENGINE" repair          # report only
    python3 "$ENGINE" repair --yes    # relink what the library still has

Links to skills that are no longer in the library are left untouched and reported.

---

## Profiles and whitelist
## Profiles and whitelist


Profiles live in `~/.agents/skill-profiles/<name>.json`:

```json
{
  "name": "coding",
  "description": "Rust and backend work",
  "global": [
    "rust-testing",
    "rust-errors",
    "idiomatic-rust",
    "async-rust",
    "diagnose"
  ],
  "project": [
    "documentation-and-adrs",
    "spec-driven-development"
  ],
  "mcp": []
}
```

- Applying a profile validates that every skill exists in `~/.agents/library/skills` **before** writing anything.
- Switching from `coding` to `design` removes global symlinks not listed in `design`, **except** entries in the whitelist.
- Whitelisted skills and MCP servers stay active across every profile switch and refuse `global <name> off` / `mcp off <name>` until you explicitly unpin them.

---

## Hacks and workflows

### 1. Auto-switch profile when entering a repo (`direnv`)

Put this in a repo's `.envrc`:

```bash
skilldeck --profile coding --repo "$PWD" >/dev/null
```

Because `skilldeck --profile` detects non-TTY stdout and exits cleanly with status 0, entering the folder updates your skill set silently.

### 2. Shell aliases for instant context switching

```bash
alias sd="skilldeck"
alias sd-code="skilldeck --profile coding"
alias sd-design="skilldeck --profile design"
alias sd-write="skilldeck --profile writing"
alias sd-cost="skilldeck --print mcp"
```

### 3. Find dead weight you never actually invoke

Compare what you load globally against what agents actually called in the last 30 days:

```bash
ENGINE=~/.agents/library/skills/skill-manager-engine/skill_manager.py
python3 "$ENGINE" usage --since 30
python3 "$ENGINE" scan --managed
```

Any heavy global skill (>5k tokens) with 0 invocations is a strong candidate to drop from your default profile and attach per project only when needed.

### 4. Re-measure MCP prompt overhead after adding a server

```bash
python3 ~/.agents/library/skills/skill-manager-engine/skill_manager.py mcp measure
```

This parses `ToolArgsMap` and `ToolOutputMap` from your newest DSH session transcript and caches the exact tool count and token budget per MCP server in `~/.agents/skill-state.json`.

### 5. Use a custom library or test in an isolated sandbox

```bash
python3 engine/skill_manager.py --home /tmp/fake-home scan
SKILL_MANAGER_ENGINE=$PWD/engine/skill_manager.py ./skilldeck --repo /tmp/fake-repo
```

---

## Architecture & data layout

```
~/.agents/
├── library/skills/<name>/SKILL.md    # Canonical library (NOT scanned by agents)
├── skill-profiles/<name>.json        # Hand-editable profile definitions
╰── skill-state.json                  # Active profile, per-repo map, whitelist, caches (0600)

~/.dsh/storages/mcp_manager.json      # DSH MCP server enable flags (0600)

repo/
├── cmd/skilldeck/
│   ├── main.go                       # Bubble Tea state, keybindings, subprocess bridge
│   ├── ui.go                         # Palette, rounded capsule pills, panel chrome, meters
│   ├── view.go                       # 3-pane layout, sidebar, inspector, overview, tables
│   ╰── main_test.go                  # Model, keybinding, JSON, and responsive layout tests
├── engine/
│   ├── skill_manager.py              # Single writer for symlinks, profiles, MCP, usage
│   ╰── test_skill_manager.py         # Isolated temp-home unit + security regression tests
├── docs/shots/                       # Rendered screenshots
├── Makefile                          # build / test / install / clean
╰── omp-plugin/                       # Legacy OMP status-line extension
```

---

## How to develop

```bash
# 1. Run full verification (Python engine tests + go vet + Go TUI tests)
make test

# 2. Build local binary without installing globally
make build

# 3. Preview any TUI view immediately in your terminal
./skilldeck --repo . --print skills --color

# 4. Run tests against a specific Go test case
GOCACHE=$PWD/.gocache GOPATH=$PWD/.gopath GOFLAGS=-mod=mod go test -v ./cmd/skilldeck -run TestWideLayout
```

### Security model

- **Path safety:** Every skill, profile, and MCP name is validated against `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$` (rejects `..`, `/`, hidden dotfiles, and empty strings) before any filesystem join.
- **No destructive overwrites:** Real directories in global or project targets are never deleted or replaced.
- **Atomic private writes:** State and MCP storage files write via `tempfile.mkstemp` in the target directory with `0600` permissions followed by `os.replace`.
- **No shell interpolation:** Both Go (`exec.Command`) and Python (`subprocess.run`) invoke commands via argument arrays without a shell.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for architecture rules, coding style, and the PR checklist.

---

## License

[MIT](LICENSE) © 2026 cyuber