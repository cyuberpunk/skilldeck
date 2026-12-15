import { state } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { esc } from "../ui/format";
import { hair, label } from "../ui/inspector";
import { tableHead } from "../ui/table";

// The engine path comes from the app state when a build exposes it; the
// installed location is the fallback so the copy block is still usable.
const FALLBACK_ENGINE = "~/.agents/library/skills/skill-manager-engine/skill_manager.py";

type EngineState = { enginePath?: string };

function engineFile(): string {
  return (state as unknown as EngineState).enginePath ?? FALLBACK_ENGINE;
}

function command(): string {
  return "python3 " + engineFile() + " serve-mcp";
}

function config(): string {
  return JSON.stringify({
    mcpServers: {
      skilldeck: {
        command: "python3",
        args: [engineFile(), "serve-mcp"],
      },
    },
  }, null, 2);
}

// The .endpoint class carries no white-space rule, so the two space indent and
// the line breaks are painted with entities and <br>.
function pretty(text: string): string {
  return esc(text).replace(/ {2}/g, "&nbsp;&nbsp;").replace(/\n/g, "<br>");
}

type Copied = "" | "command" | "json";

let copied: Copied = "";
let timer = 0;

export async function copy(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
  } catch (err) {
    state.error = String(err);
    return false;
  }
  state.error = "";
  copied = text === command() ? "command" : text === config() ? "json" : "";
  window.clearTimeout(timer);
  // shortcut: the hint clears in module state, so it disappears on the next render
  timer = window.setTimeout(() => { copied = ""; }, 1600);
  return true;
}

type Access = { tool: string; access: "read" | "read and write"; does: string };

const TOOLS: Access[] = [
  { tool: "list_skills", access: "read", does: "Lists the skills in the library with scope and owner." },
  { tool: "attach_skill", access: "read and write", does: "Links one skill into one agent root." },
  { tool: "detach_skill", access: "read and write", does: "Removes that link and keeps the library copy." },
];

function toolbar(): string {
  return `<div class="toolbar"><button class="pill" data-back="agents">← Agents</button><h1>Use from an agent</h1><span class="counts"><b>global scope</b></span><span class="spacer"></span><button class="pill" id="access-docs">Docs</button></div>`;
}

function tiles(): string {
  return `<div class="stats">
      <div class="stat"><span class="label">server command</span><span class="value">1</span><span class="hint">${esc(command())}</span></div>
      <div class="stat"><span class="label">transports</span><span class="value">stdio</span><span class="hint">no port, no socket</span></div>
      <div class="stat"><span class="label">tools</span><span class="value">${TOOLS.length}</span><span class="hint">exposed to the agent</span></div>
      <div class="stat"><span class="label">write access</span><span class="value">read and write</span><span class="hint">two of three tools write</span></div>
    </div>`;
}

function accessCell(access: Access["access"]): string {
  return access === "read" ? chip("read") : chip("read and write", "accent");
}

function table(): string {
  const rows = TOOLS.map((tool) =>
    `<div class="row access"><span class="path">${esc(tool.tool)}</span><span>${accessCell(tool.access)}</span><span class="meta">${esc(tool.does)}</span></div>`,
  ).join("");
  return `<div class="list">${tableHead("list-head", ["tool", "access", "what it does"])}<div class="rows">${rows}</div></div>`;
}

function serverBlock(): string {
  const hint = copied === "command" ? '<span class="hint" id="copy-command-hint">copied</span>' : '<span class="hint" id="copy-command-hint"></span>';
  return `<div class="group">
    ${label("server command")}
    <div class="endpoint">${esc(command())}</div>
    <div class="insp-actions">
      <button class="pill" id="copy-command" data-command="${esc(command())}">Copy command</button>
      ${hint}
    </div>
  </div>`;
}

function configBlock(): string {
  const hint = copied === "json" ? '<span class="hint" id="copy-json-hint">copied</span>' : '<span class="hint" id="copy-json-hint"></span>';
  return `<div class="group">
    ${label("mcp config")}
    <div class="endpoint">${pretty(config())}</div>
    <div class="insp-actions">
      <button class="pill" id="copy-json" data-json="${esc(config())}">Copy JSON</button>
      ${hint}
    </div>
  </div>`;
}

function notes(): string {
  const items = [
    "the server reads the same state file as this app",
    "it never writes skills itself",
    "detaching only removes a link, never the skill",
    "the library copy always stays",
  ].map((note) => `<div class="folder"><span class="m">·</span><span class="p">${esc(note)}</span></div>`).join("");
  return `<aside class="insp">
    ${label("notes")}
    <div class="insp-list">${items}</div>
    ${hair()}
    ${chipRow([chip("stdio", "accent"), chip("json-rpc"), chip(TOOLS.length + " tools")])}
    <p class="hint">Point an agent at the command or the config block. Every call reaches the same engine the app uses, so nothing is written twice.</p>
  </aside>`;
}

export function render(): string {
  return `${toolbar()}
    ${tiles()}
    ${table()}
    ${serverBlock()}
    ${configBlock()}
    ${notes()}`;
}
