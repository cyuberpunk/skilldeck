BIN := $(HOME)/.local/bin/skill-mgr
ENGINE_DST := $(HOME)/.agents/library/skills/skill-manager-engine/skill_manager.py
GOENV := GOCACHE=$(CURDIR)/.gocache GOPATH=$(CURDIR)/.gopath GOFLAGS=-mod=mod

build:
	$(GOENV) go build -o skill-mgr ./cmd/skill-mgr

test:
	python3 engine/test_skill_manager.py
	$(GOENV) go vet ./...
	$(GOENV) go test ./...

install: build
	install -m 0755 skill-mgr $(BIN)
	mkdir -p $(dir $(ENGINE_DST))
	install -m 0600 engine/skill_manager.py $(ENGINE_DST)
	install -m 0600 engine/test_skill_manager.py $(dir $(ENGINE_DST))/test_skill_manager.py

clean:
	rm -rf .gocache .gopath skill-mgr

.PHONY: build test install clean
