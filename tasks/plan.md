# Implementation Plan: skilldeck Desktop V1

Source spec: SPEC.md
Design reference: DESIGN.md (Doop canvas https://doop.cyuber.work/c/Sy4bpYWdIF, 34 frames ready_for_dev)
Quality bar: CONSTRAINTS.md (make check-constraints)

## Overview

The engine, CLI, monorepo, and release pipeline are shipped (v0.4.4). The desktop app exists as a Tauri shell with five views in a single 470 line main.ts and a 138 line stylesheet. This plan takes the app from partial parity to the 17 approved screens, adds the engine commands those screens need, and keeps every slice verifiable against the design.

Work is ordered so that the frontend is split into shared modules first (otherwise parallel agents collide in one file), then engine API gaps (single writer stays single), then one vertical slice per screen, then the new flows, then hardening. No product code is written under this plan until the owner approves it.

## Architecture decisions

1. Frontend becomes modules, not one file. src/app.ts (shell, routing, state), src/engine.ts (typed invoke bridge and loaders), src/views/<view>.ts (one file per screen), src/ui/ (formatters, table head, kv rows, chips). Two agents can then own two views without conflicts.
2. Engine stays the only writer. Every desktop write maps to an engine CLI command with --json output. No filesystem writes from TypeScript.
3. One vertical slice per screen. A task ships the whole screen (route, load, render, actions, empty and error states), not layers of it.
4. Shared visual primitives are TypeScript functions, not duplicated CSS. Row heights, radii, and labels come from tokens.css and a small ui/ module.
5. Rust side stays thin. One command runs the engine; adding a second command is allowed only for OS actions (open folder, open transcript, copy path) implemented with std::process::Command to avoid new Tauri plugins.
6. No new dependency without approval. Clipboard uses navigator.clipboard, tests use the existing toolchains until the owner approves a JS test runner.
7. Design truth is the canvas. A screen is done when it matches its dark and light frame for structure, copy, and states, with screenshots in docs/shots.
8. Release remains manual approval. All commits stay on a local branch until the owner asks for a PR, and no merge or tag happens without explicit approval.

## Dependency graph

```
P0 desktop shell modules --+--> P2 view slices --+
P1 engine API gaps --------+                     +--> P3 flows --> P4 hardening
P0 tokens and layout ------> P2 polish          |
```

P1 runs in parallel with P0 because they touch different trees (packages/engine vs apps/desktop). P2 view slices fan out after P0-T02 and P0-T03. P3 flows need P1-T01 (repos), P1-T02 (profiles), P1-T04 (import shapes), P1-T05 (config write). P4 needs everything.

## Task list

Full acceptance criteria, verification commands, dependencies, and files are in tasks/todo.md. This section is the ordered index.

### Phase 0: Baseline and shell (2 lanes, sequential inside the lane)

- P0-T01 Commit the current local fixes and documents on a local branch
- P0-T02a Extract engine bridge, types, and formatters from main.ts
- P0-T02b Extract the five existing views into src/views modules
- P0-T03 Shared UI primitives and layout parity (rows 36, radii 12 and 6, chrome, toolbar, rail, inspector, status)
- P0-T04 Theme switch and persistence, window geometry
- P0-T05 Tokens sync script and token drift check
- P0-T06 Wire make check-constraints into CI Desktop Build

Checkpoint P0: pnpm check, pnpm build, cargo check, make test, make check-constraints all green; app launches and renders all five views from modules with no visual regression.

### Phase 1: Engine API gaps (single lane, sequential)

- P1-T01 Engine repos command with per repo counts and last use
- P1-T02 Engine profile save, apply, duplicate
- P1-T03 Engine versions update and pin
- P1-T04 Import and add JSON parity for the desktop shapes
- P1-T05 Engine config write (add and remove root)
- P1-T06 MCP toggle result with running agent notice

Checkpoint P1: ten existing engine suites plus five new suites green; every JSON shape the app consumes is covered by a test; no currency, no vendor copy introduced.

### Phase 2: Screen slices (parallel per view)

- P2-T01 Skills list slice (rail, toolbar, stats, grouped list, selection, keyboard)
- P2-T02 Skills inspector slice (costs, folders, per agent toggles, actions)
- P2-T03 Favourites and tags slice
- P2-T04 MCP slice with toggle and notice
- P2-T05 Agents slice with roots and OS actions
- P2-T06 Versions slice with update and pin
- P2-T07 Usage slice, tokens only, export
- P2-T08 Profiles list slice with apply
- P2-T09 Profile detail slice
- P2-T10 Profile edit slice

Checkpoint P2: every view matches its dark and light frame; write actions round trip through the engine; screenshots stored; gates green.

### Phase 3: New flows

- P3-T01 Repo switcher with Global pinned, search, keyboard, persistence
- P3-T02 Import flow with dry run, conflicts, run and refresh
- P3-T03 Add source flow with fetch preview and add
- P3-T04 Custom agent paths screen with validation and save
- P3-T05 Use from an agent screen with copy config
- P3-T06 First run onboarding
- P3-T07 Empty states, error surface, scroll behaviour, fonts decision

Checkpoint P3: all 17 screens reachable; navigation covers Global and project context; no screen shows a raw engine error string without context.

### Phase 4: Hardening and release preparation (no release)

- P4-T01 Frontend unit tests, test runner decision first
- P4-T02 Expand Rust bridge tests
- P4-T03 Screenshot parity review pass and fixes
- P4-T04 Manual desktop verification checklist, no macOS CI job
- P4-T05 README, CONTRIBUTING, and keyboard map documentation
- P4-T06 Delta spec for installers and signing (document only)

Checkpoint P4: full gate green, screenshots approved by owner, delta spec reviewed. Release stays blocked until the owner says so.

## Parallelization lanes for subagents

| Lane | Owns | Tasks | Notes |
|---|---|---|---|
| Engine | packages/engine | P1-T01 to P1-T06 | Strictly sequential, one writer |
| Shell | apps/desktop/src/app.ts, engine.ts, ui/, styles | P0-T01 to P0-T06 | Blocks every view task until T02b is merged into the branch |
| Views A | src/views/skills.ts, favourites.ts | P2-T01 to P2-T03 | Starts after shell |
| Views B | src/views/mcp.ts, agents.ts | P2-T04, P2-T05 | Starts after shell |
| Views C | src/views/versions.ts, usage.ts | P2-T06, P2-T07 | Starts after shell |
| Views D | src/views/profiles.ts, profile-detail.ts, profile-edit.ts | P2-T08 to P2-T10 | Needs P1-T02 |
| Flows | src/views/import.ts, add-source.ts, paths.ts, agent-access.ts, onboarding.ts, repo-switcher.ts | P3-T01 to P3-T06 | Needs P1-T01, T04, T05 |
| QA | docs/shots, .github, docs | P4-T01 to P4-T06 | After P3 |

Write scopes are disjoint per lane. The shell lane owns shared files; views never edit them, they extend ui/ helpers through a small reviewed change to the shell lane.

## Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Shell refactor regresses existing five views | High | P0-T02a and T02b are behavior preserving; screenshot five views before and after |
| Engine changes break the TUI or release | High | Every engine task adds a suite and runs make test; no release in this plan |
| Parallel views collide in shared CSS | Medium | Only shell lane edits tokens.css and app.css; views use ui/ helpers |
| Profile save and versions update semantics are underspecified | Medium | Write the engine behavior in the task acceptance first, tests before UI |
| Tauri plugins needed for dialogs or clipboard | Medium | Custom Rust commands with std process first; ask before any plugin |
| Design drift while building | Medium | Each view task ends with a screenshot comparison in docs/shots against the frame id |
| Font bundling decision changes layout | Low | P3-T07 measures both, owner decides, tokens unchanged |
| Test coverage arrives late | Medium | vitest is approved; P4-T01 lands first tests. Pure helpers were extracted in P0 so tests can target them |
| Release accidentally triggered | High | No push to main, no tag, no merge; CONSTRAINTS.md caution 5 |

## Decisions resolved by the owner

| Question | Decision |
|---|---|
| Frontend test runner | vitest, approved. Add tooling in P4-T01 and wire it into the desktop check. |
| Fonts | Bundle from Fontsource: inclusive-sans and jetbrains-mono. Nerd glyph marks move to inline SVG icons so the app never needs a patched font. |
| Profile apply semantics | Recommendation accepted: apply writes profile.global into the global roots for every repo and profile.project into the current repo roots, with an explicit confirmation that global links change for all repos. |
| Versions update scope | One skill at a time first. Batch update is deferred. |
| Add repo interaction | Tauri dialog plugin folder picker, approved as a dependency. Keep a typed path fallback if the picker is unavailable. |
| Desktop CI | No macOS CI job. CI stays GitHub Actions on ubuntu for engine, CLI, frontend typecheck and build. Desktop Rust and Tauri builds are verified manually on the owner machine. Docker on cyulinux cannot produce a macOS app; at most it can run linux cargo checks later. P4-T04 becomes a manual checklist. |

## Open questions

1. Session rail item has no frame. Plan hides it behind the feature flag until designed.
2. Light theme small amber text contrast. Either accept it or add --color-accent-ink.
3. Engine packaging inside a bundled app: sidecar or current discovery order. Deferred to the packaging delta spec.


## Phase 5: Skill management (owner request, 2026-12-12)

The app currently reads state and can only detach an existing symlink, so a skill whose
agent root holds a real folder cannot be managed at all. This phase makes the desktop a
management surface while keeping the engine the only writer.

Architecture decisions for this phase:

1. Every management action is one engine command with --json, a dry run where it is
   destructive, and a plain refusal message. TypeScript never touches a symlink or a folder.
2. Disable is archive, not delete: the library copy moves to .agents/library/archive/<name>
   and the links are removed, so enabling again is unarchive and never a reinstall.
3. A real folder is adopted, never silently deleted: the folder moves into the library and
   its place becomes a symlink. The engine refuses a folder it did not create.
4. Delete is the only hard delete and requires --yes from the CLI and a confirm step in the UI.
5. Cleanup treats one root as primary and converts the other identical roots into symlinks.
   A root whose content differs is refused unless --force.
6. Archived and disabled skills stay listed with a state chip, so management is reversible
   from the same screen.

Dependency graph:

```
M1 adopt --+
M2 archive +--> M6 bridge wrappers --> M7 inspector actions --> M8 states, docs, shots
M3 delete  +
M4 copy    +
M5 cleanup +
```

M1 to M5 are independent engine commands and can be built in parallel by separate agents
because each owns one subparser and one test function. M6 to M8 are sequential.

### Checkpoint after M1 to M5
- [ ] python3 packages/engine/test_manage.py passes on a temp home
- [ ] make test and make check-constraints pass
- [ ] No command writes outside the given home

### Checkpoint after M7
- [ ] Every action reports the engine message in the status bar
- [ ] Delete asks for confirmation and lists what it will remove

Risks:

| Risk | Impact | Mitigation |
|---|---|---|
| A real folder with local edits is adopted and the user expected a copy | High | adopt refuses when the destination exists; the message names both paths |
| Archive hides a skill the user still relies on | Medium | archived skills stay listed with a chip and one press restores them |
| Cleanup converts a root the user wanted as a real copy | Medium | --dry-run first, and the UI shows the planned actions before applying |
| Delete removes data the CLI cannot restore | High | preview list plus --yes plus UI confirm; no trash mode in this phase |

Open questions for the owner:

1. Should delete move to the macOS Trash instead of unlinking, so it stays recoverable?
2. Where should the archive live: ~/.agents/library/archive (proposed) or a sibling of the library?
3. Should cleanup convert duplicates into symlinks (proposed) or remove them outright?
4. Does move mean relink (link removed from the old root) or keep both roots linked?


### Owner answers (2026-12-12)

1. Delete keeps a confirmation step before it runs, and the action is presented as uninstall:
   it removes the library copy and every agent root entry, with the paths listed in the confirm.
2. Archive location confirmed: ~/.agents/library/archive/<name>.
3. Move removes the source entry, so the skill exists only in the target root afterwards.
4. Cleanup cases are recorded below; a root whose content differs is only touched with --force.

Cleanup cases to implement and show in the confirm step:

| Case | Tree before | Rule |
|---|---|---|
| A | library copy plus symlinks in two agent roots | nothing to do, report kept |
| B | identical real folders in three agent roots, library empty | adopt the primary into the library, back up and replace the others with symlinks |
| C | library copy plus identical real folders in agent roots | back up the folders and replace them with symlinks |
| D | one root differs from the library copy | skip and report, only --force replaces it |
| E | dangling link after an archive | remove the dangling entry |
| F | identical copy in a global root and a project root | keep the chosen root, the other becomes a symlink |
