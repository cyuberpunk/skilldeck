# Packaging: current state and delta

Status: proposed. Nothing here is built, signed, or shipped. The owner has not
answered the decisions below, so each one is a PROPOSED default that needs
confirmation. This is the delta spec between today's local bundle and a
distributable build.

## Current state

What `make desktop-app` produces today:

- A debug bundle at `apps/desktop/src-tauri/target/debug/bundle/macos/skilldeck.app`.
  The Makefile runs `cd apps/desktop && pnpm tauri build --debug` and prints that path.
- `apps/desktop/src-tauri/tauri.conf.json` sets `productName` `skilldeck`,
  `identifier` `work.cyuber.skilldeck`, version `0.1.0`, `bundle.active` true,
  `bundle.targets` `["app"]`, and five icon entries. `apps/desktop/src-tauri/icons`
  holds the generated set, including `icon.icns` and `icon.png`.
- The crate is `skilldeck-desktop` (Tauri 2, `rust-version = "1.77"`). The
  installed Tauri CLI is 2.13.0.

What it is not:

- Not signed. No signing identity appears anywhere in the repo and no
  notarization step exists. `docs/desktop.md` and `CONSTRAINTS.md` caution 10
  both forbid presenting a local build as a release.
- No installer. `targets` is `app` only, so no DMG is produced.
- arm64 only, the build machine's architecture. No universal target is configured.
- No engine and no Python inside the bundle. `apps/desktop/src-tauri/src/lib.rs`
  resolves the repo engine from `env!("CARGO_MANIFEST_DIR")`, an absolute build
  machine path, then the installed copy in `~/.agents/library/skills`.

What CI builds: the `Desktop Build` job in `.github/workflows/ci.yml` runs on
`ubuntu-latest` and does `pnpm install --ignore-scripts`, `make check-constraints`,
and `pnpm -C apps/desktop build`. Frontend only: no cargo check, no tauri build,
no artifact.

What the release pipeline covers: `.github/workflows/release.yml` on push to main
computes a semver tag, then `.goreleaser.yaml` builds the CLI for darwin and linux,
amd64 and arm64, tar.gz archives including the engine Python files, with
checksums and a Homebrew formula update in `cyuberpunk/homebrew-tap`. No desktop
artifact, and the tap installs the CLI only.

## Gaps

| Gap | Why it matters | Work needed | Blocked on |
|---|---|---|---|
| Bundle target is `app` only | A .app folder is not a normal download | Add a DMG bundle and confirm the invocation | Decision 4 |
| No signing identity | Gatekeeper blocks or warns on every download | Developer ID Application certificate, keychain import | Decision 3 |
| No notarization | Even a signed app warns until Apple has seen it | Notarize, staple the ticket, verify with Gatekeeper | Signing first |
| Desktop app absent from the release pipeline | Releases cannot be reproduced from a tag | A macOS build job separate from goreleaser | Decisions 3, 4 |
| No macOS runner in CI | Rust and Tauri checks stay manual, so do builds | macOS runner job, minutes cost accepted by owner | Owner cost decision |
| Engine and Python 3.10+ not bundled | On another Mac the app finds no engine | Document the CLI install as a prerequisite, or bundle engine and runtime | Open question 5 |
| arm64 only | Intel Macs need Rosetta or cannot run it | Universal build, needs both Rust targets | Open question 6 |
| App version not tied to CLI tags | `0.1.0` drifts from release tags | Decide the version source | Open question 2 |
| No auto update | Users reinstall by hand | Tauri updater plus a signed update feed, explicitly later | Signing first |

## Proposed decisions

| # | Decision | Proposed default | Needs confirmation |
|---|---|---|---|
| 1 | Product name | `skilldeck`, matching `productName` today and the CLI name | Yes. Owner to confirm this is the shipped name, not a codename |
| 2 | Bundle identifier | `work.cyuber.skilldeck`, the current value | Yes. It must be final before the first signed build, since changing it later breaks app identity |
| 3 | Signing | Unsigned local build for now. Developer ID plus notarization as the documented next step. Cost is an Apple Developer Program membership, listed at 99 USD per year at the last check (verify the current price), plus Developer ID credentials held as CI secrets | Yes. Owner must accept the account and the credential handling |
| 4 | Distribution | A DMG built locally by hand first. A GitHub release download later. A Homebrew cask only after signing, so no cask ever serves an unsigned app | Yes. Confirm the order, and whether a cask is wanted at all |

## Commands that would change

### Local DMG build

The only invocation in the repo today is `make desktop-app`, which is
`cd apps/desktop && pnpm tauri build --debug`. A distributable build is a release
build with the DMG bundle added. Both flags exist in the installed Tauri CLI
2.13.0: `--bundles` accepts `app` and `dmg`, and omitting `--debug` gives a
release build.

```bash
cd apps/desktop
pnpm tauri build --bundles dmg
```

Expected output, not yet produced by this repo:
`apps/desktop/src-tauri/target/release/bundle/dmg/<name>.dmg`. The exact file
name, and whether the DMG needs a background image, icon layout, or an
Applications symlink, is unconfirmed because no DMG has been built here.

A universal build would add `--target universal-apple-darwin` and needs both
`aarch64-apple-darwin` and `x86_64-apple-darwin` installed. Not attempted.

### Notarization, as prose

1. Join the Apple Developer Program and create a Developer ID Application
   certificate in a keychain the build can read.
2. Build the app and the DMG with signing enabled, so both are signed by that
   identity.
3. Submit the DMG with `xcrun notarytool submit`, wait, then staple the ticket
   with `xcrun stapler staple`. Neither has been run in this repo.
4. Verify with `spctl --assess` and by opening the DMG on a clean Mac.
5. In CI the certificate and the notary credentials become repository secrets.
   The variable names the Tauri CLI reads for signing and notarization are
   documented upstream and are not yet verified against this repo.

### CI job sketch

No CI file is edited by this task. The shape, for review:

- A separate workflow file, triggered on a tag or on workflow_dispatch only, so
  pull requests never run a macOS build.
- Runner `macos-latest`. Steps: checkout, Node 22, pnpm install `--ignore-scripts`,
  Rust toolchain, `cargo check` for the crate, the DMG build above, then signing
  and notarization once decisions 3 and 4 are confirmed, then upload and attach
  the DMG to the release.
- Secrets: the Developer ID certificate as base64 plus its password, and the
  notary credentials. Names fixed when decision 3 is confirmed.

## Risks

- An unsigned app shows the "cannot be opened because the developer cannot be
  verified" dialog, and the owner has to right click and Open once. A downloaded
  copy also carries the quarantine attribute, so the block lands on first launch
  even though the local build runs. That is why the cask waits for signing.
- Architecture. Today's bundle is arm64 only because the build machine is arm64.
  Intel Macs need Rosetta or cannot run it, and a universal build doubles build
  time.
- The Python dependency is not bundled. A Mac without Python 3.10 or newer and
  without the installed engine reports `engine not found: set SKILLDECK_ENGINE`.
  A DMG alone does not make the app usable.
- The compiled-in repo engine path points at the build machine's home directory.
  Harmless there, useless elsewhere, so the installed engine fallback is the only
  real path for a user. Do not reorder the resolution order (caution 7).
- Version drift. The bundle says `0.1.0` while the CLI releases on its own tags.
- A release is a publish. Caution 5 holds: no tag, no artifact upload, and no
  cask bump without the owner's approval.

## Open questions for the owner

1. Is `skilldeck` the name for the Dock, the DMG filename, and any future cask?
2. Should the desktop app follow the CLI tags, or keep its own version line?
3. Do you accept the Apple Developer Program cost and Developer ID credentials in
   CI secrets, or should signing stay local and manual for now?
4. Should the first DMG be a hand build only, or should the macOS CI job land in
   the same change as the DMG build?
5. Is "install the CLI first, then the app uses its engine" acceptable, or must
   the app carry its own engine and Python?
6. Is Intel support needed, or is arm64 only acceptable for a first distributable?
7. Is a Homebrew cask wanted after signing, or is a GitHub release download
   enough?
8. Should a DMG build be gated on the manual verification in
   `docs/desktop-verify.md` passing for the exact build being shipped?
