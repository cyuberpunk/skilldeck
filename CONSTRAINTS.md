# Constraints

Last reviewed: 2026-12-12 by lead.
Product spec: SPEC.md. Design reference: DESIGN.md. Do not weaken this file to make a change pass.

This is the bar for shipping skilldeck. It is deliberately small: a floor that needs no tooling, a handful of checks that run today, and a caution list for the operations that can hurt the owner's machine.

## Floor (always on, no setup)

1. No new suppression comments: @ts-ignore, @ts-expect-error, eslint-disable, # noqa, # type: ignore, //nolint.
2. No stubs or placeholders in shipped paths: "Not implemented", empty catch, TODO where the behaviour should be.
3. No skipped or deleted tests unless the commit message gives the reason.
4. The Python engine stays the only writer of skills, links, state, profiles, and MCP settings. Do not add a second writer in Go, Rust, or TypeScript.
5. No secrets, tokens, or real personal data in source, tests, screenshots, or docs.
6. No currency in the product. Token counts only. This is a product decision in SPEC.md section 2.
7. No vendor hardcoded into app copy. MCP configuration and transcripts are described per agent, not as one vendor file.
8. Every destructive action is reversible: backup before import, link instead of copy, pin before update.
9. This file gets tightened silently and loosened loudly, with an exception row.

## Enforced with numbers

All commands run from the repo root. The fast gate is the only one that must stay under five seconds.

| Dimension | Rule | Checked by | Runs at | Today |
|---|---|---|---|---|
| Floor and policy | Zero violations of the floor, currency, hardcoded colour, vendor copy, secrets | `make check-constraints` | every task end, CI | pass, under 2 s |
| Compile Go | No vet or build error | `go vet ./...` then `go build -o /tmp/skilldeck-check ./apps/cli/skilldeck` | every task end, CI | pass |
| Compile Rust | `cargo check` clean | `cargo check --manifest-path apps/desktop/src-tauri/Cargo.toml` | every task end | pass |
| Types TypeScript | Zero type errors | `pnpm -C apps/desktop check` | every task end, CI Desktop Build | pass |
| Framework tests | All suites green | `make test` | every task end, CI Test and Vet | pass, about 1.1 s locally with warm Go cache |
| Secrets | No leaked credential | `gitleaks git --redact --no-banner .` | every task end, CI Secret Scan | clean |
| Release shape | Archive contains engine/ and the binary; formula installs the engine | `goreleaser release --snapshot --clean --skip=publish` then `tar tzf dist/skilldeck_darwin_arm64.tar.gz` | before a release, or by hand when the config changes | last checked pass at v0.4.4 |
| Desktop build | Frontend builds for production | `pnpm -C apps/desktop build` | every desktop task end, CI Desktop Build | pass, 44 KB dist |
| Token drift | tokens.css matches the Doop canvas export; a changed existing token needs `--accept` | `sh scripts/sync-doop-tokens.sh --check` | before a styles change, and when the canvas tokens move | drift open: missing --color-brand pair, light block differs from the canvas, owner decision pending |

Numbers that are stated but not yet machine checked, so they stay in review:

- Body rows in the app are 36 px, table heads 40 px. Button and input radius 12 px, shortcut radius 6 px, checkbox 18 px radius 6 px. Enforced by reading DESIGN.md section 3.3 during review, not by a script.
- Engine discovery order stays env, repo, installed copy. Enforced by the Rust test in apps/desktop/src-tauri/src/lib.rs.
- A profile apply changes what loads and never deletes a library copy. Enforced by engine tests.

## Measured, not yet enforced

Ratchet rule: these numbers may improve freely, and must not get worse without a stated reason in the PR.

| Metric | Today | Direction |
|---|---|---|
| make test duration (warm cache) | 1.1 s | must not grow past 5 s |
| moon run :test | under 2 s | must not grow past 10 s |
| Engine test suites | 10 | must not decrease |
| Desktop dist size | 44 KB | must not grow past 120 KB |
| Tracked files | 88 | not a target, context only |
| Gitleaks findings | 0 | must stay 0 |

## Exceptions

Every exception has an owner and an expiry. Review removes it or renews it, never silently.

| ID | Rule | Where | Reason | Owner | Expires |
|---|---|---|---|---|---|
| E1 | No suppression comments | packages/engine/skill_manager.py import fallback | The engine has to import session.py when run as a script and as a module; the directive is load bearing and covered by tests | lead | 2027-03-01 |
| E2 | Vendor neutral copy | apps/cli/skilldeck/view.go DSH MCP storage text | The CLI still prints the real DSH storage path it manages. The desktop app copy is already generic. Removing it needs a per agent config layer | lead | 2027-03-01 |

## Cautions

These are the operations that can damage the owner's setup or mislead them. Read before touching them.

1. Import moves real folders. It copies the agent folder into the library, writes a backup under ~/.agents/skilldeck/backups/<stamp>/, then replaces the agent entry with a symlink. Run dry run first when the owner's data is involved. A name collision with different content is reported and left untouched, never merged.
2. A running agent can rewrite its own MCP configuration. Toggling a server while that agent runs may be reverted by the agent. Tell the owner, do not retry silently.
3. Version update replaces skill content. Pin first when the loaded version matters. The diff preview describes what will change.
4. Detach is not delete. Never remove a library skill because a link was removed. Never delete real directories in an agent root; the engine must report skip real dir.
5. Release is a publish. Merging to main auto tags, publishes tarballs, and bumps the Homebrew tap. The owner's standing instruction is no release without approval. main is PR only, and force push is never allowed.
6. ~/.agents/skills is a live DSH load root. Do not put the library there or add files to it. The library is ~/.agents/library/skills on purpose.
7. Engine resolution order matters. env SKILLDECK_ENGINE, then the engine beside the binary, then the installed copy. A stale engine in the home folder has already shipped one broken release; do not reorder this.
8. Gitleaks must always run with --redact. A finding reported with its value leaks the secret into a transcript or log.
9. Do not commit generated output: dist, target, node_modules, .gocache, .gopath, HOMEBREW cache.
10. The desktop app is not signed and has no installer yet. Do not present a local build as a distributable release.
11. macOS only for now. Do not claim Windows or Linux support.
12. Test homes live under a temp directory. Never run a destructive engine command against the real home as part of a test.

## How to run it

```bash
make check-constraints    # fast policy gate, under 5 seconds
make test                 # engine suites plus Go tests
moon run :test            # same through the moon workspace
```

The script is scripts/check-constraints.sh. It reads this file as the source of truth; when a rule changes here, the script and the Makefile target change with it.

## Changing this file

Tightening is silent. Loosening, deleting a rule, or extending an exception needs a row in Exceptions with an owner and an expiry inside 90 days, and the reason in the commit message. A change that relaxes a rule in the same commit that fails it is rejected.