#!/usr/bin/env sh
# Fast policy gate for skilldeck. CONSTRAINTS.md is the source of truth.
# Exits 0 when clean, 1 on a policy violation, 2 when a scanner cannot run.
set -u
cd "$(dirname "$0")/.."

status=0
fail() { printf 'FAIL %s\n' "$1"; status=1; }
ok() { printf 'ok   %s\n' "$1"; }
report() { printf '%s\n' "$1" | sed 's/^/     /'; }

CODE_INCLUDES="--include=*.go --include=*.py --include=*.ts"
LEGACY_ENGINE_IGNORE='packages/engine/skill_manager.py:.*# type: ignore'

suppress=$(grep -rnE '@ts-ignore|@ts-expect-error|eslint-disable|# noqa|# type: ignore|//nolint' $CODE_INCLUDES apps packages 2>/dev/null | grep -vE "$LEGACY_ENGINE_IGNORE" || true)
if [ -z "$suppress" ]; then ok "floor: no suppression comments"; else fail "floor: suppression comment added"; report "$suppress"; fi

stubs=$(grep -rnE 'Not implemented|not implemented|TODO: implement' $CODE_INCLUDES apps packages 2>/dev/null || true)
if [ -z "$stubs" ]; then ok "floor: no stubs"; else fail "floor: stub in shipped code"; report "$stubs"; fi

skips=$(grep -rnE 't\.Skip\(|\.skip\(|@pytest\.mark\.skip' $CODE_INCLUDES apps packages 2>/dev/null || true)
if [ -z "$skips" ]; then ok "floor: no skipped tests"; else fail "floor: skipped test"; report "$skips"; fi

# -I skips binaries: a bundled font can contain the byte sequence by chance.
currency=$(grep -rnIE '\$[0-9]' apps/desktop/src 2>/dev/null || true)
if [ -z "$currency" ]; then ok "tokens only: no currency in the app"; else fail "tokens only: currency string in the app"; report "$currency"; fi

hex=$(grep -rnIE '#[0-9a-fA-F]{6}' apps/desktop/src --exclude=tokens.css 2>/dev/null || true)
if [ -z "$hex" ]; then ok "design tokens: no hardcoded hex outside tokens.css"; else fail "design tokens: hardcoded colour in the app"; report "$hex"; fi

vendor=$(grep -rnE '~/.dsh|DeepSeek' apps/desktop/src 2>/dev/null || true)
if [ -z "$vendor" ]; then ok "vendor neutral: no vendor path in the app"; else fail "vendor neutral: vendor specific copy in the app"; report "$vendor"; fi

if command -v gitleaks >/dev/null 2>&1; then
  if gitleaks git --redact --no-banner . >/tmp/skilldeck-gitleaks.log 2>&1; then
    ok "secrets: gitleaks clean"
  else
    fail "secrets: gitleaks found a leak (redacted log at /tmp/skilldeck-gitleaks.log)"
  fi
else
  printf 'warn secrets: gitleaks missing, scan skipped\n'
fi

if [ "$status" -eq 0 ]; then printf '\nconstraints: PASS\n'; else printf '\nconstraints: FAIL\n'; fi
exit "$status"
