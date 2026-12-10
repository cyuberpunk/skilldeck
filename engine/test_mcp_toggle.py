import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm


def run_toggle_warning():
    """A toggle reports the restart, and warns when DSH owns the store."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        store = home / sm.MCP_STORE
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text('{"tables": {"servers": {"srv": {"enabled": false}}}}')

        done = sm.mcp_toggle(home, "srv", True)
        assert any("restart DSH to apply" in d for d in done), done

        # While DSH runs it rewrites this file, so the toggle must say so.
        original = sm.dsh_running
        try:
            sm.dsh_running = lambda: True
            warned = sm.mcp_toggle(home, "srv", False)
        finally:
            sm.dsh_running = original
        text = " ".join(warned)
        assert "may not survive" in text, warned
        assert "MCP manager" in text, warned

        # No warning when nothing owns the file.
        try:
            sm.dsh_running = lambda: False
            quiet = sm.mcp_toggle(home, "srv", True)
        finally:
            sm.dsh_running = original
        assert not any("may not survive" in d for d in quiet), quiet


if __name__ == "__main__":
    run_toggle_warning()
    print("ok: all mcp toggle tests passed")
