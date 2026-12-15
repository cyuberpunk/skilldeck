# Changelog

All notable changes to skilldeck. Releases are newest first. CLI builds use
`vX.Y.Z` tags. From 0.6.0 the desktop app shares the same version line.
Older notes and assets are on the [releases page](https://github.com/cyuberpunk/skilldeck/releases).

## 0.6.0 - 2026-12-15

The desktop UX overhaul. Includes the CLI release and the first Apple Silicon
DMG in the shared 0.6.0 line.

### Added

- **Rebuilt desktop Skills page.** Scope, Collection, and Flat groupings; a
  360px search; project folder headers and rounded elbow tree connectors;
  alphabetical Flat list with scope marks and a four line legend; right-edge
  scope marks on each row; and the selected row pin.
- **Skills Inspector and Skill tree tabs.** The Inspector merges active roots
  with stored location and per-root toggles. The Skill tree mirrors the main
  list and legend, including duplicate data, linked-from-global, and symlink
  marks.
- **Staged Sync.** Link toggles and Turn off everywhere stage changes until
  Sync is pressed. Discard clears the queue. Archive remains a separate action.
- **Whitelist protection.** Protected skills are visible on the Skills page,
  with Protect and Unprotect actions. Bulk off skips them.
- **Repair panel.** Finds dangling links, duplicate data, real folders, and
  global links, with Audit, Repair, Import, relink, and protected actions.
- **MCP inventory for every agent.** Reads user-level MCP configuration for
  all registered agents. DSH rows remain switchable; other agents are shown
  read-only with their config path. Shows measured schema token and tool
  counts from DSH session history, a cached total, and an "if all on" lower
  bound.
- **Interactive onboarding.** A four step guide, shown once, with a machine
  scan, project setup, and the daily workflow.
- **Usage and Versions controls.** Usage gets 7, 30, and 90 day windows, top
  skills, and CSV export. Versions gets Check now, Preview update, Apply
  update, and Pin at head.
- **Unified Add Skill.** URL, folder, and local agent import share one tabbed
  flow.

### Changed

- **Profiles.** New profiles start with an empty skill set and a general
  description prompt. The Edit button is highlighted. Save returns to the
  profile detail. Apply distinguishes project scope from global scope and no
  longer touches the global whitelist.
- **Desktop shell.** Global-first landing is the default. The titlebar uses a
  custom chrome with centered traffic lights, wider brand spacing, Reicon sun
  and moon theme buttons, a refresh icon for reload, and a light-mode accent
  of #14161B. The dock icon and macOS 26 layered AppIcon were refreshed.
- **Engine and agent discovery.** The registry now covers all supported
  agents. Attach, detach, adopt, and copy use explicit scope roots, so a
  project root and the home root no longer collide. Off only removes symlinks
  and never a real directory. Relink and project import are available. MCP
  inventory and history are merged, and the desktop IPC bridge waits on cold
  start.
- **TUI parity.** Visible list order drives keyboard movement and selection
  scroll, and the TUI mirrors the desktop view.
- **Docs and screenshots.** README, README in Indonesian, and desktop docs
  were rewritten. All screenshots were recaptured.

### Fixed

- Duplicate data can be resolved with one Resolve action, keeping the global
  root and preserving a backup of the old copy. Different content is skipped.
- MCP row layout no longer lets a nested switch button close the row, so the
  switch stays in its own grid column.
- Destructive desktop actions use a two-click Confirm state because
  `window.confirm` is a no-op in the Tauri WKWebView.
- The Scope and Collection groupings now draw the same tree connectors as
  Flat.
- The scope popover and tooltips now use the accurate meaning for `pool`.

### Desktop download

- `skilldeck_0.6.0_aarch64.dmg` for Apple Silicon. Ad-hoc signed, not notarized,
  and macOS may require the first-launch Gatekeeper step.
- Size: 6,329,361 bytes.
- SHA-256:

```text
f5a28e9680a4cd1e2ffc28891f083355eddbbce148f5aeacae8b163137d36812
```

Requirements: macOS, Apple Silicon, and the skilldeck CLI plus Python 3.10 or
newer installed first. The app does not bundle the engine or Python.

## Previous releases

- [desktop-v0.1.0](https://github.com/cyuberpunk/skilldeck/releases/tag/desktop-v0.1.0) - initial Apple Silicon desktop DMG.
- [v0.5.0](https://github.com/cyuberpunk/skilldeck/releases/tag/v0.5.0) - CLI release before the desktop UX overhaul.
