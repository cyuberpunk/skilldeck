# Desktop verification checklist

Run this by hand on the owner's Mac before a desktop release candidate. Automated
gates are in CONSTRAINTS.md; this file covers what a script cannot see.

## Before you start

1. `make check-constraints` passes.
2. `make test` passes.
3. `pnpm -C apps/desktop check` and `pnpm -C apps/desktop test` pass.
4. `cargo test --offline --manifest-path apps/desktop/src-tauri/Cargo.toml` passes.
5. `make desktop-app` builds the bundle, then open
   `apps/desktop/src-tauri/target/debug/bundle/macos/skilldeck.app`.

Use a throwaway home for the write paths so the real state is never touched:

```sh
T=$(mktemp -d); mkdir -p "$T/.agents/library/skills"
HOME="$T" open -n apps/desktop/src-tauri/target/debug/bundle/macos/skilldeck.app
```

## Window and chrome

- [ ] Window opens at 1280 x 880, centered, and can shrink to 1024 x 720.
- [ ] The Dock shows the amber mark, not the generic executable icon.
- [ ] The scope chip reads the remembered scope and its repo count.
- [ ] Toggle the theme, quit, relaunch: the theme is remembered.
- [ ] Every rail item shows a count that matches its view.

## Scope switcher

- [ ] Chip opens the popover with Global pinned first.
- [ ] Typing filters by repo name and by path.
- [ ] Arrow keys move the highlight, Enter picks it, Escape closes.
- [ ] Picking a repo closes the popover and the views reload.
- [ ] cmd+O opens the popover.
- [ ] Choose folder opens the native picker; cancel leaves the list unchanged.
- [ ] Typing a path and pressing Add registers the repo.
- [ ] A path that is not a folder reports an error, not a silent failure.

## Skills

- [ ] Rows are 36 px, the head is 40 px, section headers name the root and its agents.
- [ ] The favourite mark is a heart, the linked mark a link circle, global an earth.
- [ ] Search matches name, tag and owner.
- [ ] Scope, Collection and Flat regroup the list.
- [ ] Arrow up and down move the selection and the inspector follows.
- [ ] A root toggle links or unlinks that one root and the library copy stays.
- [ ] Inspector shows catalog and body cost, folders, active in X of Y.
- [ ] Import and Add another agent open their screens.

## Import and add source

- [ ] Import dry run lists candidates, conflicts and already linked folders.
- [ ] Ticking one candidate and pressing Import selected adopts only that folder.
- [ ] The adopted folder becomes a symlink and the library gains the entry.
- [ ] The backup folder exists under the import backup root.
- [ ] Add source Fetch lists found and skipped; Add copies only ticked folders.
- [ ] A name already in the library is reported as skipped.

## MCP, agents, versions, usage

- [ ] Toggling a server updates the schema tile and shows the agent warning row.
- [ ] Measure schemas shows the measuring label while it runs.
- [ ] Agents: copy path reaches the clipboard, open dir opens Finder.
- [ ] Versions: preview lists changed files, apply is offered only after preview.
- [ ] Versions: pin moves the row to the pinned group.
- [ ] Usage: tiles show calls, tokens, sessions and cache ratio from real transcripts.
- [ ] Usage: Export CSV writes a file and the status bar names the path.
- [ ] No currency appears anywhere.

## Profiles

- [ ] New profile opens an empty draft; Edit seeds it from a profile.
- [ ] An uppercase or spaced name is rejected before the engine runs.
- [ ] Save creates the file with mode 0600 and reopens with the same selection.
- [ ] Duplicate creates a copy and the list refreshes.
- [ ] Apply to project reports the repo it wrote in the status bar.

## Errors and empty states

- [ ] Launch with `SKILLDECK_ENGINE=/nope` and confirm the in view error banner with Retry.
- [ ] Every list shows one sentence and one action when it is empty.
- [ ] Long lists scroll smoothly and the scrollbar uses the line colour.
- [ ] Scrolling a list and pressing r returns to the top of the refreshed list.

## Fonts and icons

- [ ] Text renders in Inclusive Sans and numbers, paths and labels in JetBrains Mono,
      with no system font fallback visible.
- [ ] No glyph boxes appear where a mark is expected; all marks are SVG.
- [ ] Legend rows explain their scope in a tooltip on hover and on keyboard focus.

## Wrap up

- [ ] Screenshots for both themes are stored in docs/shots named by frame id.
- [ ] Anything accepted with a known difference is written down in docs/shots/README.md.
