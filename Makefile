BIN := $(HOME)/.local/bin/skilldeck
ENGINE_DIR := $(HOME)/.agents/library/skills/skill-manager-engine
ENGINE := packages/engine
CLI := apps/cli/skilldeck
GOENV := GOCACHE=$(CURDIR)/.gocache GOPATH=$(CURDIR)/.gopath GOFLAGS=-mod=mod

build:
	$(GOENV) go build -o skilldeck ./$(CLI)

test:
	python3 $(ENGINE)/test_skill_manager.py
	python3 $(ENGINE)/test_manage.py
	python3 $(ENGINE)/test_agents.py
	python3 $(ENGINE)/test_repair.py
	python3 $(ENGINE)/test_targets.py
	python3 $(ENGINE)/test_mcp_toggle.py
	python3 $(ENGINE)/test_mcp_inventory.py
	python3 $(ENGINE)/test_import.py
	python3 $(ENGINE)/test_add.py
	python3 $(ENGINE)/test_favorites.py
	python3 $(ENGINE)/test_custom_paths.py
	python3 $(ENGINE)/test_repos.py
	python3 $(ENGINE)/test_profiles_write.py
	python3 $(ENGINE)/test_versions_write.py
	python3 $(ENGINE)/test_mcp_server.py
	$(GOENV) go vet ./...
	$(GOENV) go test ./...

install: build
	install -m 0755 skilldeck $(BIN)
	mkdir -p $(ENGINE_DIR)
	install -m 0600 $(ENGINE)/skill_manager.py $(ENGINE_DIR)/skill_manager.py
	install -m 0600 $(ENGINE)/session.py $(ENGINE_DIR)/session.py
	install -m 0600 $(ENGINE)/agents.py $(ENGINE_DIR)/agents.py
	install -m 0600 $(ENGINE)/agent_registry.py $(ENGINE_DIR)/agent_registry.py
	install -m 0600 $(ENGINE)/mcp_inventory.py $(ENGINE_DIR)/mcp_inventory.py
	for f in $(ENGINE)/test_*.py; do install -m 0600 $$f $(ENGINE_DIR)/$$(basename $$f); done

desktop-test:
	pnpm -C apps/desktop test

desktop-app:
	cd apps/desktop && pnpm tauri build --debug
	@printf 'app: %s\n' "apps/desktop/src-tauri/target/debug/bundle/macos/skilldeck.app"

desktop-dmg:
	cd apps/desktop && pnpm tauri build --bundles dmg
	@printf 'dmg: %s\n' "apps/desktop/src-tauri/target/release/bundle/dmg"
	@printf 'next: ad-hoc sign the app and rebuild the image; see docs/packaging.md\n'

check-constraints:
	sh scripts/check-constraints.sh

clean:
	rm -rf .gocache .gopath skilldeck

.PHONY: build test install clean check-constraints desktop-test desktop-app desktop-dmg
