# Contributing to skilldeck

Contributions are welcome. Keep changes small, tested, and faithful to the single-writer design.

## Architecture rules

1. **One writer:** `packages/engine/skill_manager.py` owns every file and symlink mutation. The Go TUI (`apps/cli/skilldeck/`) only reads JSON from the engine and dispatches commands via subprocess. Do not write to symlinks, profiles, or state directly from Go.
2. **Never touch real user directories in tests:** Every engine function accepts `home: Path`. Write tests against `tempfile.TemporaryDirectory()` so `make test` never touches `~`.
3. **Never overwrite real directories:** If a target skill path is a real folder (not a symlink), `attach` and `set_global` must refuse or skip, never delete.
4. **Validate all names at the boundary:** Every skill, profile, and server name passes through `validate_name` before any path join.
5. **Keep state private:** State and MCP storage files are written atomically via temp file + `os.replace` with mode `0600`.

## Local development loop

```bash
# Run Python + Go test suites and go vet
make test

# Build the Go binary locally
make build

# Install binary (~/.local/bin/skilldeck) and engine (~/.agents/library/skills/skill-manager-engine/)
make install

# Render non-interactive TUI views without a TTY
./skilldeck --repo /path/to/repo --print skills --color
./skilldeck --repo /path/to/repo --print mcp --json
```

Note: `Makefile` sets `GOCACHE` and `GOPATH` inside the repo directory so builds work inside sandboxed environments where `~/go` is read-only.

**Desktop changes.** Run all four desktop gates before you report done: `make check-constraints`, `make test`, `cargo test` in `apps/desktop/src-tauri`, and `pnpm -C apps/desktop test`. Add a screenshot under `docs/shots` for any visual change, in both themes when colour or layout moves. The engine stays the only writer: the Rust bridge gets one engine command and four OS actions (`open_path`, `copy_path`, `save_text`, `pick_folder`), so do not add a second writer in Rust or TypeScript. Build and run notes are in [docs/desktop.md](docs/desktop.md).

## Branch & release workflow

- Direct pushes to `main` are blocked by branch protection. Every change goes through a feature branch and Pull Request into `main`.
- Required CI checks (`Test & Vet`, `Secret Scan`) must be green before merging.
- Merging a PR into `main` automatically triggers `.github/workflows/release.yml`: computes the next SemVer tag from Conventional Commits (`feat:` -> minor, `BREAKING CHANGE` / `!:` -> major, others -> patch), publishes cross-platform binaries via GoReleaser, and updates `cyuberpunk/homebrew-tap`.

## Pull request checklist

- `make test` passes (Python engine tests + `go vet` + Go unit/layout tests).
- No secrets, personal paths, or binaries are staged.
- New CLI flags, keybindings, or profile fields are documented in `README.md`.
- Commit messages follow Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`).

## Reporting security issues

Do not open a public issue for a path traversal, symlink escape, or credential exposure bug. Contact the maintainer privately or send a minimal reproduction patch with an isolated test in `engine/test_skill_manager.py`.
