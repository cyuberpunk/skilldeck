# skilldeck desktop app

The desktop app is a native macOS window around the same Python engine the CLI
uses. This page is the reference for what it is, how to build and run it, what
each screen shows, and which limits are real today.

The app lives in `apps/desktop`. It is a Tauri 2 shell. The frontend is plain
TypeScript in `apps/desktop/src`, with no framework: `main.ts` imports the
styles and calls `start()` in `app.ts`, and Vite builds `dist/` with
`build.target` set to `safari15`.

The Python engine stays the only writer. The Rust side exposes one engine
command, `engine(args)`, which runs the engine with the argument list and
returns its stdout, plus four OS actions:

| Command | What it does |
|---|---|
| `open_path(path)` | Opens an existing path with `open`. Missing paths report an error. |
| `copy_path(text)` | Puts text on the clipboard through `pbcopy`. |
| `save_text(name, text)` | Writes a plain file name into `~/Downloads` and returns the path. |
| `pick_folder()` | Native folder picker through `osascript`, `null` on cancel. |

The frontend never touches a symlink, a profile file, or the state file. It
calls the engine, renders JSON, and asks the Rust commands for the OS work.

## Requirements

Runtime:

- Python 3.10 or newer. The app probes versioned names `python3.14` down to
  `python3.10`, then `python3`, then the usual install locations:
  `/opt/homebrew/bin`, `/usr/local/bin`, `/usr/bin`, the mise, asdf and
  pyenv shims, and `~/.local/bin`. `SKILLDECK_PYTHON` overrides the probe.
- macOS. The Rust actions call `open`, `pbcopy` and `osascript`.

Build:

- Node and pnpm for the frontend and the Tauri CLI.
- A Rust toolchain. `apps/desktop/src-tauri/Cargo.toml` declares
  `rust-version = "1.77"`.

Engine resolution order, from `apps/desktop/src-tauri/src/lib.rs`:

1. `SKILLDECK_ENGINE`, when set and not empty.
2. The repo copy, `packages/engine/skill_manager.py`, resolved from the crate
   directory at build time.
3. The installed copy,
   `~/.agents/library/skills/skill-manager-engine/skill_manager.py`.

When none is found the app reports `engine not found: set SKILLDECK_ENGINE`.
The order is a constraint: do not reorder it.

## Build

```bash
pnpm install --ignore-scripts
pnpm -C apps/desktop check     # tsc --noEmit
pnpm -C apps/desktop build     # tsc --noEmit, then vite build into dist/
pnpm -C apps/desktop test      # vitest, node environment
make desktop-app               # pnpm tauri build --debug
```

`make desktop-app` runs `pnpm tauri build --debug` from `apps/desktop` and
prints the bundle path. The bundle is a debug build, unsigned, and the only
bundle target is `app`.

## Run

```bash
open apps/desktop/src-tauri/target/debug/bundle/macos/skilldeck.app
```

Open the `.app` bundle, not the bare binary. macOS reads the Dock icon from
the bundle, so `cargo run` on its own has no Dock icon.

## Verify

The desktop bar is four gates, all from the repo root or the crate directory:

```bash
make check-constraints
make test
cd apps/desktop/src-tauri && cargo test
pnpm -C apps/desktop test
```

`make check-constraints` is the fast policy gate: suppression comments, stubs,
skipped tests, currency, hardcoded colours, vendor copy, secrets. `make test`
runs the Python engine suites, `go vet`, and the Go tests. The Rust bridge
suite covers engine discovery, the engine call, the save_text path guard,
the open_path check, and the folder picker parser. The frontend suite is vitest
in the node environment: 8 files, 66 tests, covering engine response guards,
scope and collection grouping, the Skill tree panel, whitelist protection,
profile edit flow, and per-agent MCP grouping and read-only rules.

The visual pass that a script cannot do is in
[desktop-verify.md](desktop-verify.md): window chrome, the scope switcher,
screens, error states, fonts and icons, in both themes.

## Screens

The router is the `routes` object in `apps/desktop/src/app.ts`. The rail shows
seven of these views. The rest open from links inside other views or from the
first run path.

| Route | Screen | What it shows |
|---|---|---|
| `skills` | Skills | Loop control: a 360px search plus Scope, Collection and Flat, rows with link and source marks, rounded tree connectors, Inspector or Skill tree panel, Protected whitelist, Repair duplicates, staged Sync and Add Skill. |
| `favourites` | Favourites | Starred and tagged skills with filter chips, add or remove a tag, the same inspector. |
| `profiles` | Profiles | Saved profiles with description, skill and MCP counts, dark and light yellow Edit button, Apply to project, Apply with global, duplicate, detail pane. |
| `profile-edit` | Profile edit | New profile starts empty, with a general description and no skills or MCP selected; add only what the task needs, Save returns to profile detail. |
| `import` | Import | Dry run of skills that sit in agent folders and are missing from the library, conflicts and already linked entries, tick and adopt with a backup. |
| `add-source` | Add source | Fetch a local folder or git URL, list found and skipped skills, tick and copy into the library. |
| `paths` | Custom paths | Extra global and project agent roots, add or remove one, show the config path. |
| `access` | Agent access | The MCP tools an agent can call with their access level, the server command, and the JSON config block to copy. |
| `mcp` | MCP servers | User-level server configs grouped per agent. DSH rows are switchable and carry tool and schema cost; other agents are read-only with a path to their config. Measure schemas covers DSH sessions. |
| `agents` | Agents | Detected agents with kind, skill and per-agent MCP counts, roots they read, copy path and open folder. |
| `versions` | Versions | Tracked sources with upstream status and pinned state, preview and apply update, pin. |
| `usage` | Usage | Session transcripts with calls and tokens per skill, Export CSV, open transcript. |
| `onboarding` | Onboarding | First run when the library, repos and profiles are empty: counts agents and importable folders, Continue to import or Skip for now. |

## Assets and licences

- `DESIGN.md` and the Doop canvas are the design truth. The canvas is the
  visual source of truth and `DESIGN.md` is the behaviour reference. Canvas:
  https://doop.cyuber.work/c/Sy4bpYWdIF. Tokens live in
  `apps/desktop/src/styles/tokens.css` and are checked against the canvas
  export by `scripts/sync-doop-tokens.sh --check`.
- Fonts: Inclusive Sans (400, 600) and JetBrains Mono (400, 500), bundled as
  woff2 in `apps/desktop/src/styles/fonts` so the app never depends on a system
  font. Both are OFL licensed, as noted at the top of
  `apps/desktop/src/styles/fonts.css`. The faces came from Fontsource.
- Icons: Reicon marks, MIT licensed, copied into
  `apps/desktop/src/ui/icons.ts` as SVG path data and rendered in
  `currentColor`. There is no icon package dependency; the only runtime
  dependency in `package.json` is `@tauri-apps/api`.
- App icon and bundle icons: `apps/desktop/src-tauri/icons`, generated from the
  brand mark with the amber tile.
- Screenshots: `docs/shots`, dark and light.


## Managing skills

The inspector of a selected skill carries the management actions, all of them
engine commands:

| Action | What happens |
|---|---|
| Archive | archives the library copy to `.agents/library/archive`, removes its links |
| Adopt real folder | moves a real agent folder into the library and leaves a symlink |
| Copy as link, Copy as folder | writes the skill into the configured target root |
| Cleanup | keeps the configured root as primary and turns identical duplicates into symlinks |
| Turn off everywhere | removes every link to the skill; the library copy stays |

The archived group lists every archived skill with Enable and Purge. Enable is
`unarchive`, so nothing is reinstalled; the roots recorded at archive time are
relinked and any root that no longer exists is reported as skipped. Purge asks a
second time and then removes the archived copy for good.

The target root for new skills lives in the inspector as well: it defaults to
`.agents/skills` and the last value the user saved is remembered.

## MCP servers across agents

The MCP screen reads user-level config from every installed agent and groups the
rows by agent and config file. A server listed by two agents appears twice and
each copy has its own state. DSH rows come from its MCP manager and are the only
rows that can be toggled in the app. Other rows are read-only; the inspector shows
the config path to edit in that agent. Only DSH sessions are measured for tool
count and schema token cost. See the README section for the config paths of the
15 installed agents.

Profiles open an empty draft: no skills, no MCP servers, and a free text description.
After Save the app returns to the profile detail. Apply to project replaces only
the repo scope; Apply with global replaces the global set as well.

## Known limits

- The app is not signed and has no installer yet. `make desktop-app` produces a
  local unsigned `.app`; do not present it as a distributable release.
- macOS only. The four OS actions use macOS commands, and Windows and Linux
  builds are deferred.
- CI builds only the frontend. The `Desktop Build` job on ubuntu runs
  `pnpm install`, `make check-constraints`, and
  `pnpm -C apps/desktop build`; the Rust and Tauri checks are manual on a Mac.
- No notarization, no auto update. Both are a later delta, not part of V1.
