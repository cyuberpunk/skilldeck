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
</table>

---

## Features

- **3-pane adaptive workspace:** Left `workspace` navigation rail, center tabular list with rounded capsule pills, right stacked `inspector` + `overview` telemetry (degrades cleanly to 2-pane and 1-pane on narrow terminals).
- **Multi-agent symlink sync:** Manages global and per-project skill links for **DSH**, **Claude Code**, **OpenCode**, **OMP**, **Pi**, and **Codex** from one place.
- **Profiles that cleanly swap globals:** Applying a profile replaces the active global set so yesterday's skills do not leak into today's task.
- **Always-on whitelist (`!`):** Pin critical skills and MCP servers so they survive every profile switch and refuse accidental disable.
- **MCP cost visibility:** Reads `~/.dsh/storages/mcp_manager.json` and measures exact per-server tool counts and prompt token costs from recent DSH transcripts (`mcp measure`).
- **Real usage tracking:** Scans DSH (`.jsonl.zstd`), Claude Code (`.jsonl`), and OMP (`.jsonl`) transcripts with incremental per-file caching (~0.2s warm).
- **Scriptable & agent-friendly:** Non-interactive `--print`, `--json`, `--color`, and `--profile` flags work without a TTY.
- **Safe by default:** Never deletes or overwrites real directories, rejects path traversal names, and writes state files atomically with `0600` permissions.

---

## Supported agents

| Agent | Global target | Project target |
|---|---|---|
| **DSH** | `~/.dsh/skills` | `.agents/skills` (default) |
| **Claude Code** | `~/.claude/skills` | `.claude/skills` (default) |
| **OpenCode** | `~/.config/opencode/skills` | `.opencode/skills` (if present) |
| **OMP** | `~/.omp/agent/skills` | `.omp/skills` (if present) |
| **Pi** | `~/.pi/agent/skills` | `.pi/skills` (if present) |
| **Codex** | `~/.codex/skills` | `.codex/skills` (if present) |

Project targets only create `.agents/skills` and `.claude/skills` by default; the remaining four are linked automatically if your repository already has those directories.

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
| `1`–`5` or `s` `p` `m` `u` `?` | Jump directly to Skills, Profiles, MCP, Usage, Help |
| `h` / `l` or `←` / `→` | Switch focus between left `workspace` rail and main panel |
| `/` | Live filter skills by name or status (`Esc` resets) |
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
└── skill-state.json                  # Active profile, per-repo map, whitelist, caches (0600)

~/.dsh/storages/mcp_manager.json      # DSH MCP server enable flags (0600)

repo/
├── cmd/skilldeck/
│   ├── main.go                       # Bubble Tea state, keybindings, subprocess bridge
│   ├── ui.go                         # Palette, rounded capsule pills, panel chrome, meters
│   ├── view.go                       # 3-pane layout, sidebar, inspector, overview, tables
│   └── main_test.go                  # Model, keybinding, JSON, and responsive layout tests
├── engine/
│   ├── skill_manager.py              # Single writer for symlinks, profiles, MCP, usage
│   └── test_skill_manager.py         # Isolated temp-home unit + security regression tests
├── docs/shots/                       # Rendered screenshots
├── Makefile                          # build / test / install / clean
└── omp-plugin/                       # Legacy OMP status-line extension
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
