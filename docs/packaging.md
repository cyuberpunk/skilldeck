# Desktop packaging

Status as of 2026-12-15: desktop 0.6.0 ships as an ad-hoc signed, not notarized
Apple Silicon DMG attached to the v0.6.0 GitHub release. The DMG is built
manually on this Mac and uploaded alongside the CLI assets; no CI job builds
the desktop app.

## Build the DMG

From the repository root on Apple Silicon:

```bash
make desktop-dmg
```

The target runs `cd apps/desktop && pnpm tauri build --bundles dmg`, which runs
`pnpm build` (TypeScript check plus Vite), a release Rust build, and Tauri's
DMG bundler. `apps/desktop/src-tauri/tauri.conf.json` keeps `bundle.targets` as
`["app"]`; the `--bundles dmg` flag adds the disk image for this invocation.
The debug bundle is still `make desktop-app`.

Output:

- `apps/desktop/src-tauri/target/release/bundle/dmg/skilldeck_0.6.0_aarch64.dmg`
  (6,329,361 bytes).
- `apps/desktop/src-tauri/target/release/bundle/dmg/skilldeck_0.6.0_aarch64.dmg.sha256`
  created for the release with `shasum -a 256`.
- The `.app` used to build the image is cleaned up by Tauri after bundling.

The image is HFS, UDZO compressed. `hdiutil verify` reports a valid checksum.
It mounts read-only and contains `skilldeck.app` with
`CFBundleShortVersionString` 0.6.0, the Applications shortcut, and the volume
icon. Drag `skilldeck` to Applications to install.

## Fix the bundle signature before upload

Tauri leaves the app linker-signed only (`flags=0x20002(adhoc,linker-signed)`).
`codesign --verify --deep --strict` rejects that bundle because the signature
does not seal its resources. After `make desktop-dmg`, copy the app out of the
image, ad-hoc sign it, and rebuild the image:

```bash
hdiutil attach -nobrowse -readonly -mountpoint /tmp/skilldeck-dmg-mount \
  apps/desktop/src-tauri/target/release/bundle/dmg/skilldeck_0.6.0_aarch64.dmg
mkdir -p /tmp/skilldeck-dmg-signed-stage
cp -R /tmp/skilldeck-dmg-mount/skilldeck.app /tmp/skilldeck-dmg-signed-stage/
cp /tmp/skilldeck-dmg-mount/.DS_Store /tmp/skilldeck-dmg-signed-stage/
cp /tmp/skilldeck-dmg-mount/.VolumeIcon.icns /tmp/skilldeck-dmg-signed-stage/
ln -s /Applications /tmp/skilldeck-dmg-signed-stage/Applications
hdiutil detach /tmp/skilldeck-dmg-mount
codesign --force --deep --sign - /tmp/skilldeck-dmg-signed-stage/skilldeck.app
codesign --verify --deep --strict \
  /tmp/skilldeck-dmg-signed-stage/skilldeck.app
hdiutil create -volname skilldeck -srcfolder /tmp/skilldeck-dmg-signed-stage \
  -ov -format UDZO \
  apps/desktop/src-tauri/target/release/bundle/dmg/skilldeck_0.6.0_aarch64.dmg
```

Then regenerate the `.sha256` sidecar with `shasum -a 256`. The resulting
bundle reports `flags=0x2(adhoc)` and passes `codesign --verify --deep
--strict`; `spctl --assess --type execute` still rejects it without a
Developer ID and notarization. A candidate for automating this step is
`bundle.macOS.signingIdentity` in `tauri.conf.json` or
`APPLE_SIGNING_IDENTITY=-`; it was not tested for 0.6.0.

## Version and release checklist

The desktop version is aligned with the CLI tag for this release. For 0.6.0
the same version is set in `apps/desktop/package.json`,
`apps/desktop/src-tauri/tauri.conf.json`, `apps/desktop/src-tauri/Cargo.toml`,
and the `skilldeck-desktop` entry in `apps/desktop/src-tauri/Cargo.lock`.

1. Update those four manifests and add the version section to `CHANGELOG.md`.
2. Run `make desktop-dmg` before committing, then apply the ad-hoc sign and
   DMG rebuild above. Record byte count and SHA-256.
3. Run the gates: `make test`, `pnpm -C apps/desktop check`,
   `pnpm -C apps/desktop test`, `make check-constraints`, and
   `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --locked`.
4. Commit and push `main` once. The `Release` workflow reads commits since the
   last `v*` tag, creates the next tag, and publishes the CLI archives through
   GoReleaser.
5. After the tag exists, do not push another commit to `main` for this release.
   The same workflow would compute another patch tag from that commit.
6. Upload `skilldeck_0.6.0_aarch64.dmg` and its `.sha256` to the created
   release with `gh release upload v0.6.0 <files> --clobber`, then replace the
   generated release notes with the changelog, checksum, install steps, and
   the ad-hoc signing and Gatekeeper warning.

The 0.6.0 SHA-256 is
`f5a28e9680a4cd1e2ffc28891f083355eddbbce148f5aeacae8b163137d36812`.
The `.sha256` file uses the `shasum -a 256` format:
`<hash>  skilldeck_0.6.0_aarch64.dmg`.

## Current limits

- Ad-hoc signed, not notarized. macOS blocks the first
  launch with a Gatekeeper warning; use right click > Open on macOS 14 or
  older, or System Settings > Privacy & Security > Open Anyway on macOS 15
  or newer. Only remove the quarantine flag after checking the SHA-256.
- Apple Silicon only. No universal build was made or tested.
- The engine and Python are not bundled. Install the CLI first
  (`brew install cyuberpunk/tap/skilldeck`) and have Python 3.10 or newer.
  The app looks for the repo engine path compiled at build time, then the
  installed engine under `~/.agents/library/skills`. Without both it reports
  `engine not found: set SKILLDECK_ENGINE`.
- No auto update, no Homebrew cask, and no macOS CI build job.
- The CLI and desktop share a version string, but the release workflow still
  publishes CLI assets only. The DMG upload is manual.

## Work not done

- Developer ID signing and notarization: needs an Apple Developer Program
  membership and credentials in CI. Not attempted here; no signing identity
  exists in this repository.
- Universal (arm64 plus x86_64) build.
- Tauri updater and an update feed.
- A macOS CI job to replace the manual build and upload.
