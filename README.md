<div align="center">

# skilldeck

**A terminal workspace for AI coding-agent skills, profiles, MCP servers, and session telemetry.**

[![Go 1.24+](https://img.shields.io/badge/Go-1.24+-7AA2F7?style=flat-square&logo=go&logoColor=white)](https://go.dev)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-6EE7B7?style=flat-square&logo=python&logoColor=11141D)](https://www.python.org)
[![Bubble Tea](https://img.shields.io/badge/TUI-Bubble%20Tea%20%2B%20Lip%20Gloss-C4B5FD?style=flat-square)](https://github.com/charmbracelet/bubbletea)
[![License: MIT](https://img.shields.io/badge/License-MIT-FCD34D?style=flat-square)](LICENSE)

*Stop paying 20k+ prompt tokens for idle skills and unused MCP tool schemas on every turn.*

[Bahasa Indonesia](README-id.md) · [Install](#install) · [Usage](#usage) · [Profiles & Whitelist](#profiles-and-whitelist) · [Power Hacks](#hacks-and-workflows) · [Development](#how-to-develop) · [Contributing](CONTRIBUTING.md)

<br/>

<img src="docs/shots/skills.png" alt="skilldeck workspace" width="900"/>

</div>

---

## Why skilldeck exists

Every coding agent loads its global skill catalog and connected MCP tool schemas into the system prompt on **every single turn**. When you collect 30+ skills and 5+ MCP servers across DSH, Claude Code, Codex, OpenCode, OMP, Pi, and Grok, your prompt balloons before you even type a message.

Worse, storing your canonical skill library directly inside `~/.agents/skills` means agents that scan `~/.agents/skills` as a global root load **everything**, making "global off" a no-op.

**skilldeck** fixes this with two simple ideas:

1. **Keep the library out of load paths:** Canonical skills live in `~/.agents/library/skills`. Nothing loads that folder automatically.
2. **Manage active sets via symlinks and profiles:** Switch between `coding`, `design`, `writing`, `ops`, or custom profiles from any directory, pin must-have skills/MCPs to an **always-on whitelist**, and inspect real invocation counts from your session transcripts.

## The seamless loop

One fact shapes the whole design: DSH re-scans skill directories as it runs, but it mounts MCP servers once at startup. So skills can change mid-session, while a new MCP server needs a restart.

So skilldeck is used at two boundaries, not in the middle of work:

```
┌─ before ──────────────────────────────────────────────────────────┐
│ skilldeck --profile coding --repo ~/app   pick the set once       │
│ or open the TUI:  a attach   space toggle   ! pin                 │
└───────────────────────────────────────────────────────────────────┘
                              │
                              ▼  start the agent session; the catalog now reflects it
┌─ during ──────────────────────────────────────────────────────────┐
│ edits here do not affect the running session, by design           │
└───────────────────────────────────────────────────────────────────┘
                              │
                              ▼  finish, review, close
┌─ after ───────────────────────────────────────────────────────────┐
│ skilldeck           press 4 usage, press 6 stale versions         │
│ detach what was only for this task                                │
└───────────────────────────────────────────────────────────────────┘
```

### What takes effect when

Measured on DSH 0.2.1-rc.5, not assumed:

| Change | Applies at | Cost |
|---|---|---|
| Skill attached, detached, global on/off | the next agent step, while the session keeps running | free |
| Profile applied | the next agent step | free |
| Whitelist edited | the next agent step | free |
| MCP server toggled, through DSH's own MCP manager | immediately, the tool mounts without a restart | the prompt prefix changes, provider cache is lost |
| MCP server toggled, through skilldeck | after a DSH restart | same, plus a restart |

How the skill result was measured: a probe skill was written into `~/.dsh/skills`, then loaded through the `skill` tool in the same session. The first call failed, the next step loaded it. Removed again, it disappeared on the next step. So a running session does pick up skill changes; it just does not pay for them until the step after.

MCP is different: DSH mounts servers at startup and keeps them in memory. Writing `mcp_manager.json` behind its back only takes effect at the next launch, and while DSH runs it can rewrite that file from memory, so the toggle may silently revert. Doing the same toggle inside DSH's MCP manager mounts the server immediately and needs no restart.
That asymmetry is the reason the loop exists. Skill changes are cheap enough to make per step. MCP changes rebuild the prompt prefix, so collect them and pay one rebuild.

### Practical rules

1. **Toggle skills per task.** Attach what the task needs, detach after. A detached skill costs zero tokens in sessions that do not need it.
2. **Profiles instead of toggling ten skills.** One command replaces the whole global set.
3. **Whitelist what must never be off.** Whitelisted skills survive every profile switch and refuse the off path.
4. **Batch MCP edits.** Decide the server set once, restart once. Do not toggle a server mid-day for one query.
5. **Check cost before a long session.** Panel 5 shows what each agent will send, so a 20k-token catalog never surprises you on turn three.

### What it cannot do

skilldeck writes links and config. It does not hot-reload a running agent, because no agent exposes a reload hook. If a change has to land mid-session, that is a limitation shared by every tool in this space.

---
## Screenshots

<table>
  <tr>
    <td align="center">
      <b>Skills grouped by scope</b><br/>
      <img src="docs/shots/skills.png" alt="Skills by scope" width="440"/>
    </td>
    <td align="center">
      <b>Skills grouped by collection</b><br/>
      <img src="docs/shots/collection.png" alt="Skills by collection" width="440"/>
    </td>
  </tr>
  <tr>
    <td align="center">
      <b>Overview: prompt budget</b><br/>
      <img src="docs/shots/skills.png" alt="Overview budget" width="440"/>
    </td>
    <td align="center">
      <b>Overview: what is connected</b><br/>
      <img src="docs/shots/overview-connect.png" alt="Overview connect" width="440"/>
    </td>
  </tr>
  <tr>
    <td align="center">
      <b>Profiles</b><br/>
      <img src="docs/shots/profiles.png" alt="Profiles" width="440"/>
    </td>
    <td align="center">
      <b>MCP servers and schema cost</b><br/>
      <img src="docs/shots/mcp.png" alt="MCP servers" width="440"/>
    </td>
  </tr>
  <tr>
    <td align="center">
      <b>Session cost preview</b><br/>
      <img src="docs/shots/session.png" alt="Session preview" width="440"/>
    </td>
    <td align="center">
      <b>Upstream version check</b><br/>
      <img src="docs/shots/versions.png" alt="Versions" width="440"/>
    </td>
  </tr>
  <tr>
    <td align="center">
      <b>Installed agents</b><br/>
      <img src="docs/shots/agents.png" alt="Agents" width="440"/>
    </td>
    <td align="center">
      <b>Skills that never load</b><br/>
      <img src="docs/shots/idle.png" alt="Off scope" width="440"/>
    </td>
  </tr>
  <tr>
    <td align="center">
      <b>Transcript usage (30d)</b><br/>
      <img src="docs/shots/usage.png" alt="Usage" width="440"/>
    </td>
    <td align="center">
      <b>Every key</b><br/>
      <img src="docs/shots/help.png" alt="Help" width="440"/>
    </td>
  </tr>
</table>

---

## Features

- **Adaptive workspace:** `workspace` rail on the left, the skills list and `overview` on top of the remaining area, and an `inspector` band under both. The tab strip hides itself when the rail is visible; the rail hides when the terminal is narrow.
- **Grouped tree by default:** the list groups by scope (`both`, `global`, `project`, `pool`, `off`), or by the collection a skill came from (`addyosmani/agent-skills`, `pstack (Lauren)`). `t` cycles the grouping, `Enter` folds a group.
- **Icons instead of pills:** a filled shape means the skill loads right now, a hollow or tiny one means it does not, each with its own colour.
- **Parent rows carry weight:** a group header reads `12 skills (1.4k)`, so a group's prompt cost is visible without opening it.
- **Switchable overview (`o`):** prompt budget and activity sparkline, or what is actually connected here: enabled MCP servers with tool counts, and the skills attached to this repository grouped by root.
- **Agent coverage from the spec:** all 78 agents in the Agent Skills table, DSH and OMP included. Detection decides which roots receive links, so a skill global-on writes only into agents you actually run.
- **Profiles that swap the whole global set:** applying a profile replaces the active globals, so yesterday's skills do not leak into today's task.
- **Always-on whitelist (`!`):** pinned skills and MCP servers survive every profile switch, and refuse accidental disable.
- **MCP cost visibility:** reads `~/.dsh/storages/mcp_manager.json` and measures exact per-server tool counts and prompt tokens from recent DSH transcripts (`mcp measure`).
- **Session cost preview:** what every agent sends at chat start (catalog lines plus MCP schemas), kept separate from skill bodies that load only on invocation.
- **Upstream version check:** compares each library skill with the repository it came from, cached six hours.
- **Installed agents only:** detects from `PATH` plus config directories, reports the manager that owns each binary, and never lists an agent you do not run.
- **Scriptable:** `--print`, `--json`, `--color`, `--profile`, `--scope`, `--group`, `--overview`, and `--rail-width` all work without a TTY.
- **Safe by default:** never deletes or overwrites a real directory, rejects path traversal names, writes state atomically with `0600`.

---

## Supported agents

skilldeck covers every agent in the [Agent Skills specification](https://agentskills.io) table, DSH and OMP included. Each row names the project root inside a repository and the global root under your home directory.

**Links are only written into the roots of agents detected on this machine.** A repository root such as `.agents/skills` is shared by thirteen agents, so writing sixty-five global roots for every skill would be noise: skilldeck detects first, then writes.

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
| Zed | `zed` | `.agents/skills/` | `.zed/skills` |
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

Adding an agent is one row in `engine/agent_registry.py`: name, the CLI ids it answers to, the project skill root, and the global skill root. Detection, the Agents page, and link writes all read that table.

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

### Custom agent paths

An agent that is not in the built-in registry can still be managed by naming its
skill folders in `~/.config/skilldeck/agents.json`:

```json
{"global": [".myskills/skills"], "project": [".myskills/skills"]}
```

Paths are relative to the home folder for `global` and to the repository for
`project`. Absolute paths, `~` and `..` are ignored, and `skilldeck` reports which
entries were dropped through `config`. The roots behave like any other agent
root: attach, detach, scan and the TUI all see them.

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
python3 "$ENGINE" add ~/Downloads/my-skills   # copy a folder into the library
python3 "$ENGINE" favorite ui-taste on       # star a skill, no links change
python3 "$ENGINE" tag add ui-taste review   # personal tag, local only
python3 "$ENGINE" scan --favorite           # only starred
python3 "$ENGINE" scan --tag review         # only tagged review
python3 "$ENGINE" config                    # custom agent roots, if any
python3 "$ENGINE" add https://github.com/owner/skills   # shallow clone, copy skills
python3 "$ENGINE" import --dry-run            # what would be adopted
python3 "$ENGINE" import                      # adopt, link back, keep a backup
```

`import` takes skills that already sit in agent folders and are missing from the
library, copies each into `~/.agents/library/skills`, keeps the original under
`~/.dsh/import-backup/<timestamp>/`, then replaces the agent entry with a symlink.
Nothing is deleted, and a library skill with the same name but different content
is reported as a conflict and left untouched. Run it with `--dry-run` first.

It also works for a project: `python3 "$ENGINE" import --repo ~/project/my-app`.

`add` copies skills from a local folder or a git URL into the library. It finds every
folder holding a `SKILL.md` (four levels deep), skips names the library already has, and
does not attach anything: the skills show up as `off` until you attach them.

---

## Use skilldeck from an agent (MCP)

The engine can speak MCP over stdio, so an agent can read and change skill state
itself. Point any MCP client at the engine and add `serve-mcp`:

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

Tools it exposes: `scan_skills`, `attach_skill`, `detach_skill`, `set_favorite`,
`check_versions`. Every call runs through the same engine as the TUI, so the two
never disagree. Destructive operations stay out: nothing here deletes a skill.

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
◉ addyosmani/agent-skills                        12 skills (1.9k)
  ON global ├─ code-review-and-quality             ━────  189
  ON global ├─ debugging-and-error-recovery        ━────  201
  ON global ╰─ security-and-hardening              ━─────  244
◉ rewrite-rs/skills                                 5 skills (0.6k)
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

The list is grouped by scope, and a repository panel puts the project first. Inside
a repo, `both` folds into the project section, because a skill that is global and
project is still attached here:

```
   /project/franplus/agents,claude,devin,grok/skills
  ├─ find-skills                    ◉ 2 agents     81
  ├─ impeccable                     ◉ 4 agents    152
  ├─ documentation-and-adrs            4 agents    120
  ╰─ ui-taste                          1 agent      73
     global                            52 skills (15.3k)
  ├─ agent-canvas                      1 agent      42
  ╰─ async-rust                      ↪ 5 agents    104
```

Read one row as a sentence: the name, an optional mark, how many agent folders
carry it, and what it costs. Two marks exist and both sit after the name so the
names stay aligned:

| Mark | Meaning |
|---|---|
| `◉` | the skill is both global and attached to this repository |
| `↪` | the entry in its root is a symlink into the library, not a copied directory |

`AGENTS` counts distinct agent folders, not agents that read the skill:
`.agents/skills` is one folder even though thirteen agents read it. The inspector
lists every folder with `↪ link` or `▣ dir` and whether it is project or global.

The left rail carries the legend, including how many skills are symlinks, and the
tab strip hides itself when the rail is visible.

Press `t` to cycle the grouping: **scope**, **collection** (the repo a skill came
from, such as `addyosmani/agent-skills` or `pstack (Lauren)`), or **flat**. `Enter`
folds the group under the cursor.

### Grouping by collection

Press `t` twice for the collection view. It keeps the scope sections and adds the
source repository as a third level, so the tree answers where a skill came from
inside the question of whether it loads here:

```
❯ /project/franplus/agents,claude,devin,grok/skills
  ├─ local (hand-written)
  │  ├─ documentation-and-adrs          4 agents    120
  │  ├─ planning-and-task-breakdown     4 agents     68
  │  ╰─ spec-driven-development         4 agents    152
  ├─ pbakaus/impeccable
  │  ╰─ impeccable                    ◉ 4 agents    152
  ╰─ vercel-labs/skills
     ╰─ find-skills                   ◉ 2 agents     81
     global                                52 skills (15.3k)
  ├─ Agents365-ai/mermaid-skill
  │  ╰─ mermaid-skill                   1 agent     127
  ╰─ Docsbook-io/docs-skills
     ├─ docs-automate                   1 agent     198
     ╰─ docs-manage                     1 agent     235
```

Level one is the scope, the same projection the project header already uses. Level
two is the collection, with the vertical guide kept while more collections follow.
Level three is the skill. A scope header still totals its skills and their catalog
cost; a collection header stays bare so the row is not crowded.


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
### Why one skill appears in several roots

Each agent reads its own project root. That is the point of the layout:

- `.claude/skills` is read by Claude Code only.
- `.devin/skills` is read by Devin for Terminal only.
- `.grok/skills` is read by Grok Build only.
- `.agents/skills` is the shared root that thirteen agents read, including Amp, Cline, Codex, Cursor, Gemini CLI, and Copilot.

So a skill attached to a repository can appear four times because four agents were attached, not because skilldeck counted it four times. The connect overview labels each root with the agents it serves:

```
ATTACHED HERE 6 · 2 also global · 15 links
◉ .agents/skills  (5 agents)
◉ .claude/skills  (Claude)
◉ .devin/skills   (Devin)
◉ .grok/skills    (Grok)
```

`ATTACHED HERE` counts unique skills, `links` counts the symlinks. The shipped installers use symlinks here too, so `.devin/skills/foo` and `.grok/skills/foo` point back at `.agents/skills/foo` rather than duplicating the files.

### What a single agent actually reads

The list is an aggregate across every root. To see one agent's view, select it on the Agents panel and press `s`, or run `skilldeck --print skills --agent claude`.

Checked against each project's own documentation, not only the spec table:

| Agent | Reads | Notes |
|---|---|---|
| Claude Code | `.claude/skills`, `~/.claude/skills` | does not read `.agents/skills` on its own |
| Grok Build | `.grok/skills` and `.agents/skills` at every tier, plus `.claude/skills` and `.cursor/skills` as compatibility | first match wins: working directory, repo, then user; deduplicated by name |
| Devin for Terminal | `.agents/skills`, `.devin/skills`, `.windsurf/skills`, `.kiro/skills` | also imports `.claude/skills`, `.github/skills`, and `.codex/skills` |
| Codex, Gemini CLI, Cline, Cursor, and eight more | `.agents/skills` | the shared root |

That is why `.agents/skills` is the portable place for a canonical skill: most agents read it natively. Claude Code is the notable exception, which is why a link into `.claude/skills` exists too.

skilldeck models each agent's primary roots. Compatibility paths such as Grok reading `.claude/skills` are not modelled, so the per-agent view can under-report for those agents.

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
python3 packages/engine/skill_manager.py --home /tmp/fake-home scan
SKILL_MANAGER_ENGINE=$PWD/packages/engine/skill_manager.py ./skilldeck --repo /tmp/fake-repo
```

---

## Where disabled skills go

"Disabled" is not one state. Nothing is deleted, and each state has a different reason to exist:

```
~/.agents/library/skills/        the library: everything you own, nothing loads it
        │
        ├─ symlink into ~/.dsh/skills, ~/.claude/skills, ...      → loads globally
        ├─ symlink into <repo>/.agents/skills, <repo>/.claude/skills → loads in that repo
        │
        ├─ ~/.dsh/skills-ondemand/    pool: staged for a later profile, not linked
        └─ ~/.dsh/skill-archive/      archived: out of the way, still on disk
```

| State | Where the files are | Loads? | How to get there |
|---|---|---|---|
| `off` | `~/.agents/library/skills/<name>` | no | default state; `space` to turn off |
| `pool` | `~/.dsh/skills-ondemand/<name>` | no | engine `archive`/`pool` staging |
| `archived` | `~/.dsh/skill-archive/<name>` | no | `archive <name>` |
| `project` | library, linked into `<repo>/.agents/skills` etc. | only in that repo | `a` or `attach` |
| `global` | library, linked into the user roots | every session | `space` or `global <name> on` |
| `both` | both of the above | everywhere | attach a global skill |

Turning a skill off **removes only symlinks**. The library copy is untouched, so the next `space` is instant and cannot lose edits.

Detaching from a repo removes only the repo link. Archiving moves the library folder, which is the only operation that changes where the files are; `restore` puts them back.

Nothing is removed from `~/.agents/library/skills` by skilldeck itself. That is deliberate: a skill manager that loses your work once is not a tool you use twice.

---
## Notes and tradeoffs

Every design choice here has a cost. These are the ones that will actually bite:

| Decision | What you pay for it |
|---|---|
| The library lives outside every load path | one indirection: nothing is active until skilldeck or the engine links it. A fresh skill is invisible until you enable it. |
| Activation means a symlink, not a flag | an agent that reads a skill from its own private config cannot be overridden. skilldeck reports what it can see, not what every agent might do internally. |
| Changes land at the next session boundary | no hot reload. Long sessions do not see edits made after they started. |
| MCP toggles need a DSH restart | the prompt prefix is rebuilt, so provider cache is lost. Batch the toggles. |
| A profile replaces the whole global set | skills not listed stop loading. The whitelist is the escape hatch, and the reason to keep it small. |
| Catalog cost is measured per file | if an agent truncates or rewrites descriptions, the real prompt cost differs from the number here. |
| Usage counts only explicit `skill` tool calls | a skill loaded from the catalog but never invoked leaves no trace, so a zero is "never called", not "never loaded". |
| Version checks call the GitHub API | needs authenticated `gh`, and is cached six hours. Offline you get `unknown`, not a guess. |
| Only the DSH MCP store is editable | other agents keep MCP servers in their own formats; skilldeck lists their skill roots but does not rewrite their MCP config. |

### Known limits

- Windows is not exercised. Paths assume a Unix home layout.
- `usage` reads DSH, Claude Code, and OMP transcripts. Other agents' logs are not parsed.
- A moved library needs `repair` to relink old paths; links to skills you no longer own are reported, not deleted.
- Two skills with the same folder name cannot coexist. The library is keyed by name, like the agent roots it writes into.

---
## Architecture & data layout

```
~/.agents/
├── library/skills/<name>/SKILL.md    # Canonical library (NOT scanned by agents)
├── skill-profiles/<name>.json        # Hand-editable profile definitions
╰── skill-state.json                  # Active profile, per-repo map, whitelist, caches (0600)

~/.dsh/storages/mcp_manager.json      # DSH MCP server enable flags (0600)

repo/
├── apps/
│   ├── cli/skilldeck/                # Go TUI: Bubble Tea state, rail, tree list, inspector
│   │   ├── main.go                   # Model, keybindings, engine subprocess bridge
│   │   ├── ui.go                     # Palette, pills, panel chrome, meters
│   │   ├── view.go                   # Layout, rail, tree list, inspector, overview
│   │   ╰── main_test.go              # Model, keybinding, JSON and layout tests
│   ├── legacy/                       # Old skillmgr prototypes, kept for reference
│   ╰── omp-plugin/                   # Legacy OMP status-line extension
├── packages/
│   ╰── engine/
│       ├── skill_manager.py          # Single writer for symlinks, profiles, MCP, usage
│       ├── session.py                # Catalog preview and upstream version checks
│       ├── agents.py                 # Agent detection from binaries and config dirs
│       ├── agent_registry.py         # 78 agent definitions
│       ╰── run-tests.sh              # Runs every engine suite
├── docs/shots/                       # Rendered screenshots
├── .moon/workspace.yml               # Moon workspace: apps/* and packages/*
├── moon.yml                          # Root tasks: build, test, install
├── Makefile                          # Same tasks, usable without moon
╰── .goreleaser.yaml                  # Archives with engine/ inside, Homebrew formula

Moon runs each project:

```bash
moon run :test        # cli:test and engine:test in parallel
moon run cli:build    # binary at the repo root
moon run :install     # make install
```
```

---

## Desktop app (Tauri)

`apps/desktop` is a Tauri 2 shell with a Vite frontend, built from the Doop
design: the same tokens, the same three panes, dark and light. It reads and
writes through the Python engine, so it never touches symlinks itself.

Five views: **Skills** (favorite, inspect, filter), **MCP** (toggle a server,
see its schema cost), **Agents** (detected agents and the roots they read), **Versions**
(upstream status per skill) and **Usage** (calls per skill from session transcripts).
Numbers 1 to 5 switch, r reloads, f stars the selected skill.

```bash
# once, from the repo root
pnpm install --ignore-scripts   # esbuild ships a platform binary, no postinstall needed

# run the app with hot reload
pnpm -C apps/desktop tauri dev

# typecheck and build the frontend only
pnpm -C apps/desktop build
cargo check --manifest-path apps/desktop/src-tauri/Cargo.toml
```

The shell finds the engine the same way the binary does: `SKILLDECK_ENGINE`
first, then `packages/engine/skill_manager.py` in the repo, then the copy under
`~/.agents/library`. Bundling is off for now (`bundle.active: false`), so `tauri
build` produces an unsigned app without an installer.

Design tokens come from the Doop canvas and live in
`apps/desktop/src/styles/tokens.css`; change them there, not in frame CSS.

## How to develop

```bash
# 1. Run full verification (Python engine tests + go vet + Go TUI tests)
make test

# 2. Build local binary without installing globally
make build

# 3. Preview any TUI view immediately in your terminal
./skilldeck --repo . --print skills --color

# 4. Run tests against a specific Go test case
GOCACHE=$PWD/.gocache GOPATH=$PWD/.gopath GOFLAGS=-mod=mod go test -v ./apps/cli/skilldeck -run TestWideLayout
```

### Security model

- **Path safety:** Every skill, profile, and MCP name is validated against `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$` (rejects `..`, `/`, hidden dotfiles, and empty strings) before any filesystem join.
- **No destructive overwrites:** Real directories in global or project targets are never deleted or replaced.
- **Atomic private writes:** State and MCP storage files write via `tempfile.mkstemp` in the target directory with `0600` permissions followed by `os.replace`.
- **No shell interpolation:** Both Go (`exec.Command`) and Python (`subprocess.run`) invoke commands via argument arrays without a shell.

---

## Branch protection

`main` is locked by a GitHub ruleset named **lock main: PR only, owner bypass**:

| Rule | Setting |
|---|---|
| Merge path | pull request only, review threads must be resolved |
| Required checks | `Test & Vet` and `Secret Scan`, and the branch must be up to date |
| Deletion | blocked |
| Force push | blocked |
| Bypass | repository admin only, which is the owner |

Pull requests may be merged with merge, squash, or rebase. Direct pushes to `main` are rejected for everyone except the repository admin, so automation must open a PR like a person does.

The ruleset replaces the older classic branch protection. One mechanism, one place to look.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for architecture rules, coding style, and the PR checklist.

---

## License

[MIT](LICENSE) © 2026 cyuberpunk