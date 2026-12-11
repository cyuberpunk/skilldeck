BIN := $(HOME)/.local/bin/skilldeck
ENGINE_DIR := $(HOME)/.agents/library/skills/skill-manager-engine
GOENV := GOCACHE=$(CURDIR)/.gocache GOPATH=$(CURDIR)/.gopath GOFLAGS=-mod=mod

build:
	$(GOENV) go build -o skilldeck ./cmd/skilldeck

test:
	python3 engine/test_skill_manager.py
	python3 engine/test_agents.py
	python3 engine/test_repair.py
	python3 engine/test_targets.py
	python3 engine/test_mcp_toggle.py
	python3 engine/test_import.py
	python3 engine/test_add.py
	python3 engine/test_favorites.py
	python3 engine/test_custom_paths.py
	python3 engine/test_mcp_server.py
	$(GOENV) go vet ./...
	$(GOENV) go test ./...

install: build
	install -m 0755 skilldeck $(BIN)
	mkdir -p $(ENGINE_DIR)
	install -m 0600 engine/skill_manager.py $(ENGINE_DIR)/skill_manager.py
	install -m 0600 engine/session.py $(ENGINE_DIR)/session.py
	install -m 0600 engine/agents.py $(ENGINE_DIR)/agents.py
	install -m 0600 engine/agent_registry.py $(ENGINE_DIR)/agent_registry.py
	install -m 0600 engine/test_skill_manager.py $(ENGINE_DIR)/test_skill_manager.py
	install -m 0600 engine/test_agents.py $(ENGINE_DIR)/test_agents.py
	install -m 0600 engine/test_repair.py $(ENGINE_DIR)/test_repair.py
	install -m 0600 engine/test_targets.py $(ENGINE_DIR)/test_targets.py
	install -m 0600 engine/test_mcp_toggle.py $(ENGINE_DIR)/test_mcp_toggle.py
	install -m 0600 engine/test_import.py $(ENGINE_DIR)/test_import.py
	install -m 0600 engine/test_add.py $(ENGINE_DIR)/test_add.py
	install -m 0600 engine/test_favorites.py $(ENGINE_DIR)/test_favorites.py
	install -m 0600 engine/test_custom_paths.py $(ENGINE_DIR)/test_custom_paths.py
	install -m 0600 engine/test_mcp_server.py $(ENGINE_DIR)/test_mcp_server.py

clean:
	rm -rf .gocache .gopath skilldeck

.PHONY: build test install clean
