# Spec: skilldeck Desktop - V1

Status: proposed. Owner approval pending.
Design source of truth: https://doop.cyuber.work/c/Sy4bpYWdIF (canvas "skilldeck Desktop (Tauri)", page Design, 34 frames, all ready_for_dev).
Companion document: DESIGN.md (tokens, components, per-screen specification, flows).

## 1. Objective

skilldeck is a single control plane for AI coding-agent skills. A developer with 15 agents installed (Claude Code, Cursor, Devin, Grok, Codex, Gemini, and others) currently duplicates skill folders, forgets which agent reads which folder, and carries the prompt cost of skills and MCP servers that are not needed in the current repository.

V1 ships a Tauri desktop app on top of the existing Python engine so that one window can:

1. Show every skill, what scope it has, where it is linked, and how many tokens it costs per session.
2. Link and unlink a skill per agent and per repository without copying files.
3. Toggle MCP servers and see their schema cost.
4. Detect installed agents and show which roots each agent reads.
5. Track upstream versions per skill and pin the ones that must not move.
6. Show usage per skill and per session from agent transcripts, in tokens only.
7. Apply a profile that decides which skills and MCP servers load for the current repository.
8. Import skills that already exist in agent folders, and add new skills from a git URL or a local folder.
9. Add extra agent roots through a config file, validated at read time.
10. Expose the same operations to agents over MCP on stdio.

User: one technical owner on a single machine. No teams, no hosted service, no multi-tenant, no billing.

Success looks like: the owner opens the app, understands in one screen what is loading and what it costs, switches repository context, and changes links without touching a terminal. Every operation stays reversible and the library copy is never destroyed.

## 2. Product decisions already made in this session

| Decision | Value |
|---|---|
| Single writer | The Python engine owns every file and symlink mutation. CLI, TUI, desktop, and MCP server all call the same engine. |
| Library location | ~/.agents/library/skills, deliberately not an agent load root |
| State | ~/.agents/skill-state.json (0600), profiles in ~/.agents/skill-profiles/<name>.json |
| Custom agent roots | ~/.config/skilldeck/agents.json, relative paths only |
| Attach model | Symlink from the agent folder to the library copy, not a file copy |
| Removal | Detach removes the link only, the library copy stays |
| Import | Copy the agent folder into the library, keep the original as a backup under ~/.agents/skilldeck/backups/<stamp>/, then replace the agent entry with a link |
| Add source | Git URL (shallow clone to a temp folder) or local folder, walk 4 levels for SKILL.md |
| Cost model | Tokens only. No currency, no per-model pricing. Token count = file bytes / 4 for catalog cost; schema cost measured per server. |
| Favourites and tags | Personal metadata in skill-state.json, never changes a link |
| Repo context | One active repository plus a pinned Global scope in the switcher |
| MCP server mode | JSON-RPC over stdio, protocol 2024-11-05, 5 tools, no delete tool |
| Release policy | main is PR only, owner bypass exists but is not used. Every merge auto tags and publishes CLI tarballs plus the Homebrew formula. Desktop does not ship installers yet. |
| Repository layout | Moon monorepo: apps/cli (Go TUI), apps/desktop (Tauri 2 + Vite), apps/legacy, apps/omp-plugin, packages/engine (Python) |
| Language rules | Chat in Indonesian with English technical terms. Files, comments, commits, and docs in English. No em dashes in files. |

## 3. Capability map

Modules are the product capabilities, not the folders. Frames refer to the Design page ids in DESIGN.md.

| Module id | Responsibility | Depends on | Frames |
|---|---|---|---|
| skills | Library list, scope, folders, catalog cost, attach and detach, favourites and tags | engine | Skills, Favourites and tags |
| mcp | Server inventory, enable and disable, schema cost, per-agent config | skills | MCP, Use from an agent |
| agents | Detection, roots each agent reads, shared root count | skills | Agents, Custom agent paths |
| versions | Upstream state per skill, pin, update preview | skills | Versions |
| profiles | Named skill and MCP sets, apply to repository, detail, edit | skills, mcp | Profiles, Profile detail, Profile edit |
| usage | Calls and tokens per skill and per session from transcripts | skills | Usage |
| onboarding | First run detection and import guidance | agents, skills | First run, Import, Add source |
| navigation | Repository and Global context switching | skills | Repo switcher |
| engine-bridge | Desktop to engine command channel, engine discovery | engine | all |
| agent-access | MCP stdio server exposing tools to agents | engine | Use from an agent |

Build order inside V1: engine (shipped) → cli (shipped, TUI parity) → desktop shell and navigation → skills → mcp, agents, versions, usage → profiles → import and add → agent-access → packaging.

## 4. What is already shipped

| Capability | Version | Evidence |
|---|---|---|
| import existing skills | v0.1.30 | engine tests test_import.py, engine command import |
| add from URL or folder | v0.1.31 | test_add.py |
| favourites and tags | v0.2.0 | test_favorites.py, TUI star, scan --favorite and --tag |
| engine shipped beside binary | v0.2.1 and v0.4.1 | formula and engineCandidates fix |
| custom agent paths | v0.3.0 | test_custom_paths.py, config validation |
| MCP stdio server | v0.4.0 | test_mcp_server.py, handshake smoke test |
| moon monorepo | v0.4.2 | release built from apps/cli, archive keeps engine/ |
| Tauri shell, Skills view, five views | v0.4.3 and v0.4.4 | desktop build and CI Desktop Build job |

Desktop parity with the design is the remaining work: the app currently exposes five views (Skills, MCP, Agents, Versions, Usage) with partial fidelity and no import, add, profiles, repo switcher, or settings screens.

## 5. Requirements for V1 desktop

Each requirement below traces to frames marked ready_for_dev. Detail lives in DESIGN.md.

### 5.1 Shell and navigation
- R1.1 Window 1280x880 default, minimum 1024x720, centered on first launch.
- R1.2 Chrome bar 52 px: traffic dots, brand mark 22 px plus wordmark, context chip, Add repo CTA, MCP status pill, version pill.
- R1.3 Rail 232 px with views Skills, Profiles, MCP, Usage, Session, Versions, Agents; live counts per view; profile list with apply state; scope legend with counts.
- R1.4 Context chip shows PROJECT <repo> 12 repos or GLOBAL 12 repos with a caret, and opens the repo switcher.
- R1.5 Status bar 32 px per view with shortcuts on the left and the active totals on the right.
- R1.6 Dark and light themes, remembered per installation.

### 5.2 Skills
- R2.1 Group the list by scope: both, global, project, pool, off, broken, symlink, with per-group counts and token totals.
- R2.2 Each row shows mark, name, folder count, catalog tokens, and selection indicator.
- R2.3 Inspector shows scope chips, per-session catalog cost and body cost, the folder list with link type, per-agent toggles, and actions Add another agent and Open folder.
- R2.4 Favourites filter and tag chips in a separate view, with tag add and remove.
- R2.5 Toggle a skill per agent and per repository from the inspector without leaving the list.
- R2.6 Never delete a library copy; detach only removes a directory link.

### 5.3 MCP
- R3.1 Server table with transport, tool count, schema tokens, on/off toggle, grouped by connected and disabled.
- R3.2 Inspector with endpoint, schema cost, last used, first five tools with per-tool schema tokens, test connection and remove.
- R3.3 Toggling writes through the engine and reports when the running agent may overwrite the setting.
- R3.4 Schema cost totals for enabled servers only.

### 5.4 Agents
- R4.1 Detection requires a binary on PATH or a config directory; a repository folder alone never counts.
- R4.2 Show kind, skill count, MCP count, binary, config dir, project root, global root, and roots read.
- R4.3 Custom roots from agents.json appear in scan, attach, TUI, and desktop alike.

### 5.5 Versions
- R5.1 Status per skill: update, current, pinned, unpinned, local only.
- R5.2 Show local commit, upstream commit, commits behind, last checked, and the changed files with line deltas.
- R5.3 Update applies the upstream blob, pin holds the current version.
- R5.4 Cached checks every 6 hours by upstream blob sha.

### 5.6 Profiles
- R6.1 List profiles with applied state, skill count, MCP count, and catalog delta.
- R6.2 Detail screen with catalog, saved percentage, per-session cost, included skills by scope, and MCP servers.
- R6.3 Edit screen with name, description, per-skill selection, live summary, and save as new.
- R6.4 Apply switches what the repository loads; skills outside the profile stay in the library.

### 5.7 Usage
- R7.1 Calls and tokens per session from agent transcripts, window selector 30 days default.
- R7.2 Table without currency: agent, when, calls, tokens.
- R7.3 Inspector with tokens in and out, cache hit, tokens per call, and top skills.
- R7.4 Open transcript and export CSV.

### 5.8 Import and add
- R8.1 Import lists candidate folders not in the library, with where they live, selection, and conflict rows for existing names with different content.
- R8.2 Import copies, backs up under ~/.agents/skilldeck/backups/<stamp>, and replaces the agent entry with a link; conflict rows are left untouched.
- R8.3 Dry run shows the same result without writing.
- R8.4 Add source accepts a git URL or local folder, clones to a temp folder, finds SKILL.md up to 4 levels deep, and reports name collisions.
- R8.5 Add copies into the library only, nothing is attached until the owner links it.

### 5.9 Custom agent paths
- R9.1 Two root lists, global and project, stored in ~/.config/skilldeck/agents.json.
- R9.2 Only relative paths are accepted; absolute paths, ~, and .. are dropped and reported by skilldeck config.

### 5.10 Agent access over MCP
- R10.1 serve-mcp speaks JSON-RPC over stdio, protocol 2024-11-05.
- R10.2 Tools: scan_skills, attach_skill, detach_skill, set_favorite, check_versions. No delete tool.
- R10.3 The same engine path is used by the app and by agents, so both always agree.

### 5.11 Onboarding
- R11.1 First run explains the machine state, detects agents, and offers import.
- R11.2 Numbers shown are real: agents found, links available, library path.

## 6. Tech stack

| Layer | Choice |
|---|---|
| Engine | Python 3.11+, single file skill_manager.py plus session.py, agents.py, agent_registry.py |
| CLI and TUI | Go 1.24, Bubble Tea, Lip Gloss |
| Desktop | Tauri 2, Rust stable, Vite 6, TypeScript 5, no UI framework. Max one Tauri plugin: dialog, for the folder picker |
| Design | Doop canvas, tokens exported as CSS custom properties |
| Build | moon 2.6.9 workspace, Makefile kept as an alternative |
| Frontend tests | vitest, node environment, no browser runner |
| Fonts | Bundled from Fontsource: @fontsource/inclusive-sans and @fontsource/jetbrains-mono. Glyph marks become inline SVG icons |
| Release | GoReleaser v2, GitHub Actions, Homebrew tap cyuberpunk/homebrew-tap |

## 7. Commands

```bash
# build and test everything
make test
moon run :test

# build the CLI binary at the repo root
make build

# install CLI and engine to the home folder
make install

# desktop development
pnpm install --ignore-scripts
pnpm -C apps/desktop tauri dev

# desktop checks
pnpm -C apps/desktop check
pnpm -C apps/desktop build
cargo check --manifest-path apps/desktop/src-tauri/Cargo.toml

# engine smoke checks
python3 packages/engine/skill_manager.py scan --json
python3 packages/engine/skill_manager.py mcp list --json
python3 packages/engine/skill_manager.py agents --json
python3 packages/engine/skill_manager.py versions --json
python3 packages/engine/skill_manager.py usage --json
```

## 8. Project structure

```
apps/
  cli/skilldeck/        Go TUI: model, view, ui, tests
  desktop/              Tauri app: src (TS + CSS), src-tauri (Rust)
  legacy/               Old prototypes, reference only
  omp-plugin/           Legacy status line extension
packages/
  engine/               Python engine, single writer, ten test suites
docs/
  shots/                Rendered screenshots
.moon/workspace.yml     Workspace projects
moon.yml                Root tasks build, test, install
Makefile                Same tasks without moon
.goreleaser.yaml        Release and Homebrew formula
SPEC.md                 This document
DESIGN.md               Design system and screen specification
```

## 9. Code style

- English identifiers and comments. Comments explain why, never narrate a step.
- Engine is the only writer. Go and TypeScript read JSON and call commands, never write state.
- TS and CSS follow the design tokens. No hardcoded colour outside tokens.css.
- Python functions stay under 50 lines and files under 700 lines where practical; Go and TS files split by concern.
- No em dashes in files. No emoji in product copy.
- Formatting: gofmt, prettier defaults for TS and CSS, ruff style for Python (4 spaces, double quotes).

## 10. Testing strategy

| Level | Where | What it proves |
|---|---|---|
| Engine unit and regression | packages/engine/test_*.py, ten suites | file and symlink safety, import, add, favourites, paths, MCP server |
| CLI behaviour | apps/cli/skilldeck/main_test.go | model, keybindings, JSON parsing, responsive layout |
| Desktop frontend | pnpm -C apps/desktop check and build, vitest | type safety, unit behaviour of pure helpers, production build in CI Desktop Build |
| Desktop Rust | cargo check and cargo test on the engine bridge, part of the manual desktop checklist | engine discovery and command output |
| Release | GoReleaser snapshot locally, real run on tag | archive contains engine/ and formula installs it |

Coverage expectation: every engine behaviour that mutates the filesystem has a test that runs against a temp home. Desktop view logic gets tests once the view layer is extracted from the single main.ts.

## 11. Boundaries

Always:
- Run make test and moon run :test before proposing a merge.
- Keep the engine the only writer of skills, links, state, profiles, and MCP settings.
- Keep every destructive change reversible: backup before import, link before delete, pin before update.
- Use design tokens for colour, spacing, radius, and type.
- Record design decisions in the Doop canvas and in these documents.

Ask first:
- Changing the release policy, the PR-only ruleset, or the auto release workflow.
- Adding a dependency, a new crate, or an npm package.
- Changing the library or state file locations.
- Adding a feature that is not in this spec.
- Shipping the desktop app with installers, signing, or notarization.

Never:
- Commit secrets, tokens, or real personal data.
- Write to agent folders from the desktop frontend directly.
- Delete a library skill because a link was removed.
- Show money cost. Token cost only.
- Hardcode one agent vendor (DeepSeek, Claude, or any other) into copy or paths.
- Push to main or release without owner approval.

## 12. Success criteria

1. All 34 Design page frames are ready_for_dev. Verified on 2026-12-12: filter approval_status=ready_for_dev returns 34 of 34.
2. The desktop app implements every screen in DESIGN.md in both themes, with the data coming from engine JSON, not fixtures.
3. Every write action in the app maps to one engine command and is reversible.
4. No currency appears anywhere in the product. Usage is tokens only.
5. No vendor-specific path or label appears in the app; MCP config and transcripts are described per agent.
6. Keyboard map works as specified: view switching, search focus, row selection, favorite, tag, repo switcher, refresh.
7. Repo switcher lists Global pinned first, then recent, then all repositories, with search and keyboard selection.
8. Import dry run and real run both report per-folder outcome, backups are created, and conflicts stay untouched.
9. make test and moon run :test stay green; CI includes Test and Vet, Desktop Build, Secret Scan.
10. Release stays automatic from main with the Homebrew formula pointing at a working engine.

## 13. Delivery plan

Phase A (shipped): engine features, monorepo, CLI parity, Tauri shell with five views, release pipeline.
Phase B: design tokens and component layer in the app, dark and light, exact radii and row heights (36 px body rows, 12 px button and input, 6 px shortcut).
Phase C: Skills and inspector write actions, favourites and tags, MCP and Agents and Versions and Usage fidelity.
Phase D: Import, Add source, Custom agent paths, Profiles list plus detail plus edit, Repo switcher with Global pinned.
Phase E: First run onboarding, fonts bundled, desktop build in CI, then installer and signing as a separate delta spec.

Each phase ends with a check: typecheck, build, cargo check, make test, and a screenshot comparison against the approved frame.

## 14. Out of scope (deferred)

- Desktop installers, code signing, notarization, auto update. Deferred because V1 can run from a local build.
- Currency or per-model pricing. Deferred because token counts are model independent and the engine does not record model prices.
- Multi-user, sync, hosted service, team workspaces.
- Windows and Linux desktop builds. macOS first.
- Fine-grained token streaming per MCP tool. Schema cost only in V1.
- Editing SKILL.md content inside the app.
- Usage attribution to a specific repository beyond the project chip shown today.

## 15. Open questions

Resolved by the owner on 2026-12-12:

1. Fonts: bundled from Fontsource (inclusive-sans, jetbrains-mono). Nerd glyph marks are replaced with inline SVG icons.
2. Desktop packaging: not part of V1. A delta spec covers installers and signing later.
3. Engine path inside a bundled app: deferred to the packaging delta spec, current discovery order stays.
4. Should the app write MCP settings for all agents: V1 writes only the configuration formats the engine already knows and reports every other agent as read only.
5. Tag management: bulk tag editing is deferred. Inspector add and remove only.
6. Desktop CI: no macOS CI job. CI is GitHub Actions on ubuntu; desktop Rust and Tauri checks are manual on the owner machine.

Still open:

1. Session view in the rail (currently present with count 6) has no approved frame. Keep it hidden until designed, or add a frame?
2. Light theme small amber text contrast. Accept it or add a separate accent ink token?
