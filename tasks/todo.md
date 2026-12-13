# Task List: skilldeck Desktop V1

Plan: tasks/plan.md. Spec: SPEC.md. Design: DESIGN.md. Bar: CONSTRAINTS.md.

Rules for every task: no release, no push to main, no merge, no tag. Work happens on a local branch. Every task ends with make check-constraints, make test, pnpm -C apps/desktop check, and pnpm -C apps/desktop build. A view task also stores a screenshot in docs/shots named after its frame.

Task status is checked here. Do not mark a task done without running its verification commands.

## Phase 0: Baseline and shell

### [x] P0-T01 Commit the local baseline
ACCEPT: working tree clean on branch local/desktop-v1; the three desktop fixes (layout split, window center, versions guard), SPEC.md, DESIGN.md, CONSTRAINTS.md, the constraint script, and the app.css cleanup are committed locally. No push.
VERIFY: git status clean; git log shows one baseline commit; make test and make check-constraints pass on that commit.
DEPS: none. FILES: git only. SCOPE: XS.

### [x] P0-T02a Extract the engine bridge, types, and formatters
ACCEPT: src/engine.ts owns invoke plus typed loaders for scan, mcp, agents, versions, usage, profiles, state; src/ui/format.ts owns esc, human, tokens, short, folders; main.ts imports them and loses about 120 lines. No behavior change.
VERIFY: pnpm check; pnpm build; launch the app and confirm the five views still load real data; make check-constraints.
DEPS: P0-T01. FILES: apps/desktop/src/engine.ts, src/ui/format.ts, src/main.ts. SCOPE: S.

### [x] P0-T02b Extract the five existing views
ACCEPT: src/views/skills.ts, mcp.ts, agents.ts, versions.ts, usage.ts each export load and render; src/app.ts owns shell, rail, view switch, keyboard, theme. main.ts becomes a thin entry. No visual change.
VERIFY: pnpm check; pnpm build; cargo check; launch and click through all five views; screenshot each before and after in docs/shots/refactor-*; make check-constraints.
DEPS: P0-T02a. FILES: apps/desktop/src/app.ts, src/main.ts, five files under src/views/. SCOPE: M (7 files, foundation task).

### [x] P0-T03 Shared UI primitives and layout parity
ACCEPT: ui/table.ts renders table head and rows with body rows 36 px and head 40 px; ui/inspector.ts renders label, hairline, kv rows; ui/chips.ts renders scope and tag chips; chrome, toolbar, rail, inspector, status heights match DESIGN.md 3.3; BrandMark renders from currentColor at 22 px in chrome and 16 px where dense. No hardcoded hex outside tokens.css.
VERIFY: pnpm check; build; compare one screenshot per view against the frame; make check-constraints (design token and currency checks must stay green).
DEPS: P0-T02b. FILES: src/ui/table.ts, inspector.ts, chips.ts, styles/app.css. SCOPE: M.

### [x] P0-T04 Theme switch, persistence, window geometry
ACCEPT: theme toggle writes data-doop-theme and localStorage; restored on launch; window 1280x880 centered, min 1024x720; both themes render every existing view.
VERIFY: launch, toggle theme on each view, quit, relaunch and confirm the theme persisted; pnpm check; cargo check.
DEPS: P0-T03. FILES: src/app.ts, styles/app.css, src-tauri/tauri.conf.json. SCOPE: S.

### [x] P0-T05 Tokens sync script and drift check
ACCEPT: scripts/sync-doop-tokens.sh writes tokens.css from the Doop CSS export URL or a saved file, fails when the file would change unexpectedly; tokens.css has a header naming its source and date.
VERIFY: run the script against the current canvas export, confirm no diff; introduce a fake diff in a temp copy and confirm the check fails; make check-constraints.
DEPS: P0-T01. FILES: scripts/sync-doop-tokens.sh, src/styles/tokens.css, CONSTRAINTS.md row. SCOPE: S.

### [x] P0-T06 Constraints gate in CI Desktop Build
ACCEPT: the Desktop Build job runs make check-constraints before the frontend build and fails the job on a policy violation. No new action or dependency.
VERIFY: push a branch with a deliberate @ts-ignore in a scratch file, confirm the job fails; remove and confirm green. This is a CI change, owner approval is required before merging.
DEPS: P0-T01. FILES: .github/workflows/ci.yml. SCOPE: XS. CI CHANGE: ask first.

## Checkpoint P0 (human review)
- [ ] Five views still match their frames after the module split
- [ ] pnpm check, pnpm build, cargo check, make test, make check-constraints green
- [ ] Shell files stable enough for parallel view work
- [ ] Owner approves before Phase 2 fan out

## Phase 1: Engine API gaps

### [x] P1-T01 Engine repos command
ACCEPT: python3 packages/engine/skill_manager.py repos --json returns [{path, name, skills, lastUsed, active}] built from state profiles.perRepo and usage.perRepo plus directories that exist; --home is honored; no filesystem writes.
VERIFY: new packages/engine/test_repos.py covers empty state, one repo, missing directory, duplicate repo names; make test; the JSON feeds the repo switcher.
DEPS: none. FILES: packages/engine/skill_manager.py, test_repos.py, Makefile, .github/workflows/ci.yml. SCOPE: M.

### [x] P1-T02 Engine profile save, apply, duplicate
ACCEPT: profile save accepts name, description, selected skills split global and project, and mcp list, validates the name with the existing rules, writes 0600 atomically to ~/.agents/skill-profiles/<name>.json; profile apply writes profile.global into the global roots for every repo and profile.project into the current repo roots, records the active profile for the repo in state, and returns a warning that global links changed; profile duplicate copies under a new name. All three support --json.
VERIFY: packages/engine/test_profiles_write.py covers create, update, invalid name, duplicate name, apply for a repo, and that applying never deletes library skills; make test.
DEPS: none. FILES: skill_manager.py, test_profiles_write.py, Makefile, CI. SCOPE: M. DECISION: apply both lists, global first, with the confirmation warning in the JSON result.

### [x] P1-T03 Engine versions update and pin
ACCEPT: versions update <name> [--dry-run] pulls the upstream blob for a source-backed skill, refuses on a dirty local change, writes a backup, and reports changed files; versions pin <name> [--dry-run] holds the current upstream sha and records it in state. Both support --json.
VERIFY: packages/engine/test_versions_write.py covers dry run, dirty refusal, missing source, pin then current state, and that pin survives a refresh; make test.
DEPS: none. FILES: skill_manager.py, test_versions_write.py, Makefile, CI. SCOPE: M.

### [x] P1-T04 Import and add JSON parity for desktop
ACCEPT: import --dry-run --json and import --json return per item {name, dir, scope, action, conflict, reason}; add --dry-run --json returns {source, kind, found: [{name, path, action}], cloned: bool}. Shapes are documented in the engine docstring.
VERIFY: extend test_import.py and test_add.py with shape assertions; make test.
DEPS: none. FILES: skill_manager.py, test_import.py, test_add.py. SCOPE: S.

### [x] P1-T05 Engine config write
ACCEPT: config add global|project <path> and config remove global|project <path> update ~/.config/skilldeck/agents.json atomically, keep the relative path rules, and report problems; config --json keeps its current shape plus a write result.
VERIFY: test_custom_paths.py covers add, remove, duplicate add, absolute path rejected, parent path rejected, file created with 0600 when missing; make test.
DEPS: none. FILES: skill_manager.py, test_custom_paths.py. SCOPE: S.

### [x] P1-T06 MCP toggle result with notice
ACCEPT: mcp on|off <name> --json returns {name, enabled, changed, note} where note warns that a running agent may rewrite its configuration; the write path is unchanged otherwise.
VERIFY: test_mcp_toggle.py asserts the shape and that toggle twice returns changed false; make test.
DEPS: none. FILES: skill_manager.py, test_mcp_toggle.py. SCOPE: XS.

### [x] P1-T07 MCP detail fields
ACCEPT: mcp list --json keeps its five keys and adds endpoint (command line for stdio, url for http), toolNames (first five stored), lastUsed (stored value or null). No write path change.
VERIFY: test_mcp_toggle.py extended; real run shows the keys on stdio and http rows; make test.
DEPS: none. FILES: skill_manager.py, test_mcp_toggle.py. SCOPE: S.
NOTE: the store never persists tool names or a last used stamp, so both read empty until it does.

### [x] P1-T08 Usage depth for the desktop screen
ACCEPT: usage --json keeps counts, perRepo, note, skippedFiles, skippedLines and adds totals, days (capped 120, newest first), sessions with transcript path, and topSkills (first 10). Tokens and cache reads come from the transcript records, never estimated.
VERIFY: test_skill_manager.py usage block; real run on real transcripts; make test; make check-constraints.
DEPS: none. FILES: skill_manager.py, test_skill_manager.py. SCOPE: M.
FIXED ALONGSIDE: perRepo was empty because DSH writes cwd on the record, not under data. Cache version bumped to 3.

### [x] P1-T09 Skill body bytes and per root links
ACCEPT: scan --json rows gain bodyBytes (sum of every regular file in the skill folder); attach and detach accept --root <relative root> to change one agent root only, unknown roots fail by naming the known ones, and the no flag path is unchanged.
VERIFY: temp home suites for scan and targets; make test; make check-constraints; real scan row showing bytes next to bodyBytes.
DEPS: none. FILES: skill_manager.py, engine test suites. SCOPE: M.

### [x] P1-T10 Profile metadata for the detail screen
ACCEPT: profiles --json keeps name, description, global, project, mcp and adds updatedAt (file mtime as epoch seconds, 0 when unreadable) and skills (distinct names across both lists). No other profile command changes shape.
VERIFY: test_profiles_write.py covers updatedAt, the distinct count and the empty profile; make test; make check-constraints.
DEPS: P1-T02. FILES: skill_manager.py, test_profiles_write.py. SCOPE: XS.

### [x] P1-T11 Attach and detach for global roots
ACCEPT: --root resolves against global and project targets; a global root links under the home through the same helpers the global command uses, a project root keeps the repo behaviour; JSON adds scope; unknown roots name both sets; .agents/skills resolves global by a documented rule.
VERIFY: test_targets.py covers both scopes, the overlap rule, real dir refusal, whitelist block and the unchanged no flag path; make test; make check-constraints.
DEPS: P1-T09. FILES: skill_manager.py, test_targets.py. SCOPE: S.

## Checkpoint P1 (human review)
- [ ] Fifteen engine suites green, no skipped tests
- [ ] Every JSON shape the desktop consumes has a test
- [ ] No currency, no vendor copy, no new writer
- [ ] Owner approves the profile apply semantics before P2-T08

## Phase 2: Screen slices (parallel lanes)

### [x] P2-T01 Skills list slice
ACCEPT: skills view matches frame -IQ_miktjY (dark) and s7rAxMjRIh (light): rail with view counts, profiles list, scope legend; toolbar with title, three counts, Scope/Collection/Flat segmented control, plus button; four stat tiles with catalog cost, MCP schema, agent folders, updates; grouped list by scope with section path header, agent names in accent, row mark, name, folder count, token cost, selected indicator, favourite star, and the truncated tail line.
VERIFY: pnpm check; build; screenshot dark and light into docs/shots/skills-*; compare against the frames; keyboard up/down moves selection; make check-constraints.
DEPS: P0-T03. FILES: src/views/skills.ts, src/ui/table.ts. SCOPE: M.

### [x] P2-T02 Skills inspector slice
ACCEPT: inspector shows scope chips, catalog and body cost rows, folder list with dir or link label, ACTIVE IN count with one toggle per agent root, hint copy, Add another agent and Open folder actions. Toggling calls attach or detach, refreshes list counts, and never deletes the library copy. Favourite action works from the inspector and the row.
VERIFY: manual attach and detach on a temp home with --home; list and rail counts update; library still exists after detach; pnpm check; make check-constraints.
DEPS: P2-T01. FILES: src/views/skills.ts, src/engine.ts, src-tauri/src/lib.rs (open folder command). SCOPE: M.

### [x] P2-T03 Favourites and tags slice
ACCEPT: new view matches frame 1u76DQbTuT and bsXUJKe2Ay: filter chips row with counts (all, favourites, tag, untagged), tag column, inspector with tags and remove, add tag, remove favourite. Actions call engine favorite and tag, then refresh. View is reachable from the rail and from a filter link on Skills.
VERIFY: create a favourite and two tags on a temp home, reload, confirm counts and chips; remove one; pnpm check; screenshot both themes; make check-constraints.
DEPS: P0-T03. FILES: src/views/favourites.ts, src/engine.ts, src/app.ts. SCOPE: M.

### [x] P2-T04 MCP slice
ACCEPT: matches Cotn2KZV9C and E3ltS6qyGu: toolbar, four tiles, connected and disabled groups with counts, server rows with transport, tools, schema, toggle; inspector with endpoint, schema, last used, first five tools, tests and remove; loading state while measuring; note from P1-T06 shown as an inline row, not a toast.
VERIFY: toggle a server on a temp home; schema tile and enabled count update; the notice appears when the engine reports it; pnpm check; screenshots; make check-constraints.
DEPS: P0-T03, P1-T06. FILES: src/views/mcp.ts, src/engine.ts. SCOPE: M.

### [x] P2-T05 Agents slice
ACCEPT: matches Dp7OO7x58S and qaKYKLO50I: four tiles, table with agent, kind, skills, mcp; inspector with binary, config dir, project root, global root, roots list and detection note; Open dir and Copy path actions work on macOS without a Tauri plugin.
VERIFY: copy path reaches the clipboard; open dir opens Finder on a temp home; pnpm check; screenshots; make check-constraints.
DEPS: P0-T03. FILES: src/views/agents.ts, src/engine.ts, src-tauri/src/lib.rs. SCOPE: M.

### [x] P2-T06 Versions slice
ACCEPT: matches 0mwiHPawOZ and uUCuMkG-AV: four tiles, groups updates, up to date, pinned, state pills, change column, inspector with commits, checked time, changed files with line deltas, Update and Pin actions wired to P1-T03. Update asks for confirmation and shows the dry-run diff first.
VERIFY: pin and unpin a skill on a temp home; update dry run shows files; no network call in the default test path; pnpm check; screenshots; make check-constraints.
DEPS: P0-T03, P1-T03. FILES: src/views/versions.ts, src/engine.ts. SCOPE: M.

### [x] P2-T07 Usage slice, token only
ACCEPT: matches gkTzL9zgRZ and 0hk_k9KjAW with no currency: four tiles (calls, tokens, sessions, cache hit), table agent, when, calls, tokens, groups by day, inspector with tokens in and out, cache hit, tokens per call, top skills, Open transcript and Export CSV actions. No dollar string anywhere.
VERIFY: export writes a CSV to a chosen path or reports the path written; make check-constraints currency rule stays green; screenshots; pnpm check.
DEPS: P0-T03. FILES: src/views/usage.ts, src/engine.ts, src-tauri/src/lib.rs. SCOPE: M.

### [x] P2-T08 Profiles list slice
ACCEPT: matches mcAakdanqx and 80U8S0CwL7: four tiles, applied and saved groups, profile rows with description and counts, inspector with includes and MCP, Apply to project and Duplicate actions wired to P1-T02.
VERIFY: apply a profile to a temp home repo, confirm state perRepo changed and Skills reload reflects it; duplicate writes a new profile file; pnpm check; screenshots; make check-constraints.
DEPS: P0-T03, P1-T02. FILES: src/views/profiles.ts, src/engine.ts, src/app.ts. SCOPE: M.

### [x] P2-T09 Profile detail slice
ACCEPT: matches pIPXm_8Hjm and URZicSCqbE: toolbar with name and counts, four tiles, included skills grouped by scope with cost, inspector with file name, dates, included list, MCP servers, Edit and Apply actions; route variant of the profiles view, not the rail item.
VERIFY: open detail for an applied and for an idle profile; counts match engine JSON; pnpm check; screenshots; make check-constraints.
DEPS: P2-T08. FILES: src/views/profile-detail.ts, src/app.ts. SCOPE: S.

### [x] P2-T10 Profile edit slice
ACCEPT: matches jAPujPoudn and FQgMAWCiYj: name and description fields with validation, filter field, per skill checkbox list grouped by scope, live summary of catalog, saved tokens and MCP servers, Save and Save as new wired to P1-T02, unsaved changes indicator.
VERIFY: create a profile from scratch on a temp home; validation rejects uppercase or spaces in the name before save; save then reopen shows the same selection; pnpm check; screenshots; make check-constraints.
DEPS: P2-T09, P1-T02. FILES: src/views/profile-edit.ts, src/ui/checkbox.ts, src/engine.ts. SCOPE: M.

## Checkpoint P2 (human review)
- [ ] All view frames matched in both themes with screenshots stored
- [ ] Every write action round trips through the engine and is reversible
- [ ] Rail stays consistent: counts and active state on every view
- [ ] Owner reviews two random screens side by side with their frames

## Phase 3: New flows

### [x] P3-T01 Repo switcher
ACCEPT: matches WOMhTWYpxx and xcImdqHRU4: context chip shows PROJECT repo or GLOBAL with repo count and caret on every screen; popover with search, Global pinned first, recent, all repositories, check on active, keyboard up/down/enter, escape close, cmd+O open, choice persisted; Add repo CTA opens the Tauri dialog plugin folder picker and calls the engine, with a typed path fallback when the picker is unavailable.
VERIFY: with twelve fake repos in a temp state, search filters, Global selects global scope and every view rescans, relaunch keeps the choice; pnpm check; screenshots; make check-constraints.
DEPS: P0-T04, P1-T01, P1-T05. FILES: src/views/repo-switcher.ts, src/app.ts, src/engine.ts, src-tauri/Cargo.toml, src-tauri/capabilities/default.json. SCOPE: M. DEPENDENCY: tauri-plugin-dialog, approved.

### [x] P3-T02 Import flow
ACCEPT: matches CUOvz706qy and V5GbWiG4h9: candidate list with checkbox rows, conflict rows, dry run and run actions, backup path shown, per item outcome after run, refresh on success, conflicts left untouched. Uses import --json and import --dry-run --json from P1-T04.
VERIFY: temp home with one candidate and one conflict; dry run writes nothing; run creates the library entry and the backup and turns the agent entry into a link; conflict untouched; pnpm check; screenshots; make check-constraints.
DEPS: P1-T04, P0-T03. FILES: src/views/import.ts, src/engine.ts, src/app.ts. SCOPE: M.

### [x] P3-T03 Add source flow
ACCEPT: matches Pe44mF8_65 and rRCzvZxLHc: source input with Fetch, found and already-in-library groups, selection, add action, cloned temp note, name collision skipped. Uses add --dry-run --json and add --json.
VERIFY: local git repo fixture with two skills, one conflicting; fetch lists both, add copies only the selected one, library only, nothing attached; pnpm check; screenshots; make check-constraints.
DEPS: P1-T04, P0-T03. FILES: src/views/add-source.ts, src/engine.ts. SCOPE: M.

### [x] P3-T04 Custom agent paths screen
ACCEPT: matches RNOAs_mUMu and ql6KKKAFFa: two root groups with add and remove rows, dashed inputs, validation messages for absolute, tilde, and parent paths, Save calls P1-T05, Show config opens the file, ignored count in the status bar.
VERIFY: add a valid relative root, save, relaunch, confirm it persists and scan reads it; add an absolute path and confirm rejection before save; pnpm check; screenshots; make check-constraints.
DEPS: P1-T05, P0-T03. FILES: src/views/paths.ts, src/engine.ts. SCOPE: M.

### [x] P3-T05 Use from an agent screen
ACCEPT: matches zErPsAgJKB and 9lbdHvOeLV: tools table with read and write labels, server command row, config snippet, Copy JSON, Docs links; copy uses navigator.clipboard and confirms inline; uses the GLOBAL chip context.
VERIFY: copy JSON pastes into a scratch file and parses as JSON; the snippet matches docs output; pnpm check; screenshots; make check-constraints.
DEPS: P0-T03. FILES: src/views/agent-access.ts. SCOPE: S.

### [x] P3-T06 First run onboarding
ACCEPT: matches qKNfwK6Hc7 and _k3IH6qhp3: shown when the library is empty and no repo is known, three steps with real counts (agents found, importable links), Continue leads to Import, skip stores the choice.
VERIFY: temp empty home triggers onboarding; temp home with skills skips it; skip persists across relaunch; pnpm check; screenshots; make check-constraints.
DEPS: P3-T02, P2-T05. FILES: src/views/onboarding.ts, src/app.ts. SCOPE: M.

### [x] P3-T07 Empty states, errors, scroll, fonts
ACCEPT: every list has an empty state with one sentence and one action; engine errors show message plus retry action in the view, not only the status bar; long lists scroll with a token coloured scrollbar; one documented rule for scroll position on refresh; fonts bundled from Fontsource (inclusive-sans, jetbrains-mono), the marks that needed Nerd glyphs rendered as inline SVG icons, and the decision recorded in DESIGN.md.
VERIFY: force an engine error (bad SKILLDECK_ENGINE) and confirm each view explains it; empty home renders each empty state; pnpm check; screenshots; make check-constraints.
DEPS: P2 complete. FILES: src/ui/empty.ts, src/ui/error.ts, src/ui/icons.ts, styles/fonts.css, package.json, DESIGN.md. SCOPE: M. DEPENDENCY: @fontsource packages, approved.

## Checkpoint P3 (human review)
- [ ] Every approved frame is reachable in the app
- [ ] Import, add, paths, repo switch, profile edit and apply all tested on a temp home
- [ ] Onboarding works from an empty state
- [ ] Owner approves before hardening

## Phase 4: Hardening and release preparation (no release)

### [x] P4-T01 Frontend unit tests
ACCEPT: vitest is installed with a jsdom free node environment; pure helpers in ui/ and the grouping and filtering functions used by views have tests that fail when the function is emptied; a make target and the Desktop Build CI job run them.
VERIFY: run the new test command; deliberately break one helper and confirm a failing test; make test; make check-constraints.
DEPS: P3. FILES: package.json, vitest.config.ts, src/**/*.test.ts, Makefile, .github/workflows/ci.yml. SCOPE: M. DEPENDENCY: vitest, approved.

### [x] P4-T02 Expand Rust bridge tests
ACCEPT: tests cover engine missing, non zero exit, stderr surfaced verbatim, JSON passthrough for all view commands, and open folder argument safety.
VERIFY: cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml; break the resolver and confirm a failing test; make test.
DEPS: P2-T05, P3-T01. FILES: src-tauri/src/lib.rs. SCOPE: S.

### [ ] P4-T03 Screenshot parity review
ACCEPT: every one of the 17 screens has a dark and a light screenshot in docs/shots named by frame id; a written checklist notes differences and each is either fixed or accepted by the owner.
VERIFY: side by side review with the owner on the canvas; checklist committed in docs/shots/README.md; make check-constraints.
DEPS: P3. FILES: docs/shots, DESIGN.md change log. SCOPE: M.

### [x] P4-T04 Manual desktop verification checklist
ACCEPT: no macOS CI job. A written checklist in docs/desktop-verify.md covers cargo check, cargo test, a debug tauri build, a launch smoke test, and one screenshot per view; CI keeps only ubuntu engine and CLI checks plus frontend typecheck and build.
VERIFY: run the checklist on the owner machine end to end and record the versions and results at the bottom of the file; make check-constraints.
DEPS: P4-T02. FILES: docs/desktop-verify.md. SCOPE: S. NOTE: macOS runners cost minutes and docker cannot build a macOS app.

### [x] P4-T05 Documentation
ACCEPT: README documents the desktop app screens, keyboard map, engine discovery, and the token only rule; CONTRIBUTING names the shell against view file split and the lane rule; DESIGN.md and SPEC.md status lines updated.
VERIFY: docs read clean, no em dashes, every command in them runs; make check-constraints.
DEPS: P3. FILES: README.md, CONTRIBUTING.md, DESIGN.md, SPEC.md. SCOPE: M.

### [x] P4-T06 Delta spec for packaging
ACCEPT: SPEC-packaging.md describes installers, signing, notarization, auto update, and the engine sidecar question; status proposed; no code.
VERIFY: owner review; no product change; check-constraints unaffected.
DEPS: none. FILES: SPEC-packaging.md. SCOPE: S.

## Checkpoint P4 (owner)
- [ ] Full gate green: make test, moon run :test, check-constraints, pnpm check, pnpm build, cargo test
- [ ] Screenshot checklist approved
- [ ] Delta spec reviewed
- [ ] Release decision left to the owner, nothing pushed or tagged


### [x] M1 Adopt a real folder into the library (engine)
ACCEPT: adopt <name> [repo] --root <root> moves a real folder into the library and replaces the root with a symlink; it refuses a symlink, a folder without skill frontmatter, and an occupied library path, each with a plain message.
VERIFY: python3 packages/engine/test_manage.py covers adopt success and all three refusals on a temp home; make test; make check-constraints.
DEPS: none. FILES: packages/engine/skill_manager.py, packages/engine/test_manage.py. SCOPE: S.

### [x] M2 Archive and unarchive (engine)
ACCEPT: archive <name> --root <root> moves the library copy to .agents/library/archive/<name>, removes every symlink to it and records it in state; unarchive restores the folder and relinks the recorded roots.
VERIFY: test_manage.py asserts the folder moves, links are gone, state records it, and unarchive restores both; make test.
DEPS: none. FILES: packages/engine/skill_manager.py, packages/engine/test_manage.py. SCOPE: S.

### [x] M3 Delete with a preview (engine)
ACCEPT: delete <name> without --yes lists what would be removed and changes nothing; with --yes it removes the library copy and every symlink to it, and drops it from state.
VERIFY: test_manage.py asserts the preview leaves the tree untouched and the real run removes copy and links; make test.
DEPS: none. FILES: packages/engine/skill_manager.py, packages/engine/test_manage.py. SCOPE: S.

### [x] M4 Copy or move a skill to another agent root (engine)
ACCEPT: copy <name> --to <root> --link creates a symlink and --copy makes a real folder copy; both refuse an existing target; move removes the link in the old root after the new one exists.
VERIFY: test_manage.py covers link, real copy, existing target refusal, and move leaving exactly one root; make test.
DEPS: none. FILES: packages/engine/skill_manager.py, packages/engine/test_manage.py. SCOPE: S.

### [x] M5 Cleanup duplicated roots with one primary (engine)
ACCEPT: cleanup <name> [repo] --keep <root> [--dry-run] reports and then applies: the kept root stays primary, identical duplicate roots become symlinks, a differing root is refused unless --force.
VERIFY: test_manage.py asserts dry run changes nothing, the real run converts one duplicate, and a differing root is refused; make test.
DEPS: none. FILES: packages/engine/skill_manager.py, packages/engine/test_manage.py. SCOPE: M.

### [x] M6 Typed bridge for the management commands
ACCEPT: engine.ts exposes adoptFolder, archiveSkill, unarchiveSkill, deleteSkill, copySkill, moveSkill and cleanupSkill with result types, and each maps a refusal to a thrown Error carrying the engine message.
VERIFY: pnpm -C apps/desktop check; a small vitest for the argument shape of each wrapper, using the recorded argv; pnpm -C apps/desktop test.
DEPS: M1, M2, M3, M4, M5. FILES: apps/desktop/src/engine.ts, apps/desktop/src/engine.test.ts. SCOPE: S.

### [x] M7 Inspector management actions
ACCEPT: inspector offers Enable, Disable, Adopt, Archive, Unarchive, Copy as link, Copy as folder, Move and Cleanup with the primary root picker; Delete asks for confirmation listing the paths; every action prints the engine message or refusal in the status bar and reloads the list.
VERIFY: on a temp home click each action and read the status line; pnpm check; build; screenshots of the inspector with the actions and the confirm state.
DEPS: M6. FILES: apps/desktop/src/views/skills.ts, apps/desktop/src/app.ts, apps/desktop/src/styles/app.css. SCOPE: M.

### [x] M8 Archived and disabled states, docs, screenshots
ACCEPT: archived skills stay listed under an archived group with a state chip and one press to restore; disabled roots show the off mark; docs/desktop.md and docs/desktop-verify.md gain the management flow.
VERIFY: temp home shows the archived group and restore works; make check-constraints; screenshots both themes.
DEPS: M7. FILES: apps/desktop/src/views/skills.ts, apps/desktop/src/ui/chips.ts, docs/desktop.md, docs/desktop-verify.md. SCOPE: M.
