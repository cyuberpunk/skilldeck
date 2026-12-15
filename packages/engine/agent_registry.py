"""Agent registry: the agents the Agent Skills specification supports.

Generated from https://github.com/vercel-labs/skills/blob/main/docs/agents.md.
Every agent lists the ids it answers to, the project skill path, and the global
skill path. Detection and link management both read this table, so adding an
agent is one row.

Links are only ever written into the roots of agents detected on this machine.
Writing sixty-five roots for every global skill would be noise, and most of them
do not exist.
"""
import os
import shutil
from pathlib import Path

# (name, ids, project path, global path). An empty global path means the agent
# only reads project skills.
AGENTS = [
    ("AiderDesk", ["aider-desk"], ".aider-desk/skills", ".aider-desk/skills"),
    ("Amp", ["amp"], ".agents/skills", ".config/agents/skills"),
    ("Antigravity", ["antigravity"], ".agents/skills", ".gemini/config/skills"),
    ("AstrBot", ["astrbot"], "data/skills", ".astrbot/data/skills"),
    ("Autohand Code CLI", ["autohand-code"], ".autohand/skills", ".autohand/skills"),
    ("Augment", ["augment"], ".augment/skills", ".augment/skills"),
    ("IBM Bob", ["bob"], ".bob/skills", ".bob/skills"),
    ("Claude Code", ["claude", "claude-code"], ".claude/skills", ".claude/skills"),
    ("OpenClaw", ["openclaw"], "skills", ".openclaw/skills"),
    ("Cline", ["cline"], ".agents/skills", ".cline/skills"),
    ("Codex", ["codex"], ".agents/skills", ".codex/skills"),
    ("Dexto", ["dexto"], ".agents/skills", ".dexto/skills"),
    ("fx", ["fx"], ".agents/skills", ".fx/skills"),
    ("Kimi Code CLI", ["kimi-code-cli", "kimi"], ".agents/skills", ".kimi/skills"),
    ("Loaf", ["loaf"], ".agents/skills", ".loaf/skills"),
    ("Pi", ["pi"], ".agents/skills", ".pi/agent/skills"),
    ("Sarvam Code", ["sarvam-code"], ".agents/skills", ".sarvam/skills"),
    ("Warp", ["warp"], ".agents/skills", ".warp/skills"),
    ("Zed", ["zed"], ".agents/skills", ".agents/skills"),
    ("Zencoder", ["zencoder"], ".agents/skills", ".zencoder/skills"),
    ("CodeArts Agent", ["codearts-agent"], ".codeartsdoer/skills", ".codeartsdoer/skills"),
    ("CodeBuddy", ["codebuddy"], ".codebuddy/skills", ".codebuddy/skills"),
    ("Codemaker", ["codemaker"], ".codemaker/skills", ".codemaker/skills"),
    ("Code Studio", ["codestudio"], ".codestudio/skills", ".codestudio/skills"),
    ("Command Code", ["command-code"], ".commandcode/skills", ".commandcode/skills"),
    ("Continue", ["continue"], ".continue/skills", ".continue/skills"),
    ("Cortex Code", ["cortex"], ".cortex/skills", ".snowflake/cortex/skills"),
    ("Crush", ["crush"], ".crush/skills", ".config/crush/skills"),
    ("Cursor", ["cursor"], ".agents/skills", ".cursor/skills"),
    ("Deep Agents", ["deepagents"], ".agents/skills", ".deepagents/agent/skills"),
    ("Devin for Terminal", ["devin"], ".devin/skills", ".config/devin/skills"),
    ("Droid", ["droid"], ".agents/skills", ".factory/skills"),
    ("Eve", ["eve"], "agent/skills", ""),
    ("Firebender", ["firebender"], ".agents/skills", ".firebender/skills"),
    ("ForgeCode", ["forgecode"], ".forge/skills", ".forge/skills"),
    ("Gemini CLI", ["gemini", "gemini-cli"], ".agents/skills", ".gemini/skills"),
    ("GitHub Copilot", ["github-copilot", "copilot"], ".agents/skills", ".copilot/skills"),
    ("Goose", ["goose"], ".agents/skills", ".config/goose/skills"),
    ("Grok Build", ["grok"], ".grok/skills", ".grok/skills"),
    ("Hermes Agent", ["hermes-agent"], ".hermes/skills", ".hermes/skills"),
    ("inference.sh", ["inference-sh"], ".inferencesh/skills", ".inferencesh/skills"),
    ("Jazz", ["jazz"], ".jazz/skills", ".jazz/skills"),
    ("Junie", ["junie"], ".junie/skills", ".junie/skills"),
    ("iFlow CLI", ["iflow-cli"], ".iflow/skills", ".iflow/skills"),
    ("Kilo Code", ["kilo"], ".agents/skills", ".kilo/skills"),
    ("Kimchi", ["kimchi"], ".kimchi/skills", ".config/kimchi/harness/skills"),
    ("Kiro CLI", ["kiro-cli", "kiro"], ".kiro/skills", ".kiro/skills"),
    ("Kode", ["kode"], ".kode/skills", ".kode/skills"),
    ("Lingma", ["lingma"], ".lingma/skills", ".lingma/skills"),
    ("MCPJam", ["mcpjam"], ".mcpjam/skills", ".mcpjam/skills"),
    ("MiniMax Code", ["minimax-code"], ".minimax/skills", ".minimax/skills"),
    ("Mistral Vibe", ["mistral-vibe"], ".vibe/skills", ".vibe/skills"),
    ("Moxby", ["moxby"], ".moxby/skills", ".moxby/skills"),
    ("Mux", ["mux"], ".mux/skills", ".mux/skills"),
    ("OpenCode", ["opencode"], ".agents/skills", ".config/opencode/skills"),
    ("OpenHands", ["openhands"], ".openhands/skills", ".openhands/skills"),
    ("Ona", ["ona"], ".ona/skills", ".ona/skills"),
    ("Posit Assistant", ["posit-assistant"], ".posit/assistant/skills", ".posit/assistant/skills"),
    ("Qoder", ["qoder"], ".qoder/skills", ".qoder/skills"),
    ("Qoder CN", ["qoder-cn"], ".qoder/skills", ".qoder-cn/skills"),
    ("Qwen Code", ["qwen-code", "qwen"], ".qwen/skills", ".qwen/skills"),
    ("Reasonix", ["reasonix"], ".reasonix/skills", ".reasonix/skills"),
    ("Rovo Dev", ["rovodev"], ".rovodev/skills", ".rovodev/skills"),
    ("Roo Code", ["roo"], ".roo/skills", ".roo/skills"),
    ("Tabnine CLI", ["tabnine-cli"], ".tabnine/agent/skills", ".tabnine/agent/skills"),
    ("Terramind", ["terramind"], ".terramind/skills", ".terramind/skills"),
    ("Tinycloud", ["tinycloud"], ".tinycloud/skills", ".tinycloud/skills"),
    ("Trae", ["trae"], ".trae/skills", ".trae/skills"),
    ("Trae CN", ["trae-cn"], ".trae/skills", ".trae-cn/skills"),
    ("Windsurf", ["windsurf"], ".windsurf/skills", ".codeium/windsurf/skills"),
    ("ZCode", ["zcode"], ".zcode/skills", ".zcode/skills"),
    ("Zenflow", ["zenflow"], ".zencoder/skills", ".zencoder/skills"),
    ("Neovate", ["neovate"], ".neovate/skills", ".neovate/skills"),
    ("Pochi", ["pochi"], ".pochi/skills", ".pochi/skills"),
    ("PromptScript", ["promptscript"], ".agents/skills", ""),
    ("AdaL", ["adal"], ".adal/skills", ".adal/skills"),
    # Agents outside the spec table that skilldeck already managed.
    ("DSH", ["dsh"], ".dsh/skills", ".dsh/skills"),
    ("OMP", ["omp"], ".omp/skills", ".omp/agent/skills"),
]


def entry(row):
    name, ids, project, glob = row
    return {"name": name, "ids": list(ids), "project": project, "global": glob}


def binary_of(row, which=None):
    """First id that resolves on PATH, or empty."""
    which = which or shutil.which
    for ident in row[1]:
        if which(ident):
            return which(ident) or ""
    return ""


def home_of(row, home):
    """The config directory a global skill path implies, or None."""
    glob = row[3]
    if not glob:
        return None
    parts = glob.split("/")
    # ~/.claude/skills -> .claude ; ~/.config/opencode/skills -> .config/opencode
    base = "/".join(parts[:-1])
    return home / base
