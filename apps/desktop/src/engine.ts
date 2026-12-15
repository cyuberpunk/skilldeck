import { invoke } from "@tauri-apps/api/core";

export type View = "skills" | "favourites" | "profiles" | "profile-edit" | "import" | "add-source" | "paths" | "access" | "onboarding" | "mcp" | "agents" | "versions" | "usage";

export type LinkScope = "global" | "project";

export type LinkTarget = {
  root: string;
  scope: LinkScope;
  kind: "link" | "dir";
  path: string;
};

export type Skill = {
  name: string;
  scope: string;
  loaded: boolean;
  library?: boolean;
  global: string[];
  project: string[];
  owner: string;
  owners: string[];
  favorite: boolean;
  tags: string[];
  bytes: number;
  source: string;
  bodyBytes: number;
  links: Record<string, string>;
  targets?: LinkTarget[];
};

export type McpServer = {
  id: string;
  name: string;
  agent: string;
  agentName: string;
  writable: boolean;
  scope: string;
  configPath: string;
  configLabel: string;
  enabled: boolean;
  transport: string;
  tools: number | null;
  tokens: number | null;
  endpoint: string | null;
  toolNames: string[];
  measuredAt: number | null;
  lastUsed: number | null;
};

export type McpToggle = {
  name: string;
  enabled: boolean;
  changed: boolean;
  note: string | null;
};

export type Agent = {
  key: string;
  name: string;
  installed: boolean;
  binary: string;
  manager: string;
  version: string;
  home: string;
  skillRoots: string[];
  skills: number;
  mcp: number;
  globalPath: string;
  projectPath: string;
};

export type VersionItem = {
  head: string;
  note: string;
  pinned: string;
  source: string | null;
  status: string;
};

export type VersionsData = {
  checkedAt: number;
  counts: Record<string, number>;
  items: Record<string, VersionItem>;
};

export type VersionDiff = {
  name: string;
  source: string;
  dryRun: boolean;
  fromSha: string;
  toSha: string;
  changed: string[];
  backup: string | null;
  updated: boolean;
};

export type VersionPin = {
  name: string;
  source: string;
  dryRun: boolean;
  sha: string;
  previous: string | null;
  changed: boolean;
  recorded: boolean;
};

export type UsageTotals = {
  sessions: number;
  calls: number;
  tokensIn: number;
  tokensOut: number;
  cacheHits: number;
  cacheRead: number;
};

export type UsageSession = {
  id: string;
  when: number;
  calls: number;
  tokensIn: number;
  tokensOut: number;
  cacheHit: number | null;
  transcript: string;
};

export type UsageDay = { date: string; calls: number; tokens: number };

export type UsageData = {
  window: string;
  counts: Record<string, number>;
  totals: UsageTotals;
  days: UsageDay[];
  sessions: UsageSession[];
  topSkills: Array<{ name: string; calls: number }>;
};

export type Profile = {
  name: string;
  description: string;
  global: string[];
  project: string[];
  mcp: string[];
  skills: number;
  updatedAt: number;
};

export type Group = "scope" | "collection" | "flat";

export type State = {
  view: View;
  group: Group;
  scopeFilter: string;
  usageWindow: 7 | 30 | 90;
  collapsed: string[];
  archived: ArchivedSkill[];
  theme: "dark" | "light";
  query: string;
  error: string;
  skills: Skill[];
  mcp: McpServer[];
  agents: Agent[];
  versions: VersionsData | null;
  usage: UsageData | null;
  profiles: Profile[];
  activeProfile: string;
  protectedSkills: string[];
  repos: Repo[];
  scope: Scope;
  scopeOpen: boolean;
  profileDetail: boolean;
  notice: string;
  selected: Record<View, string>;
};

export const state: State = {
  view: "skills",
  group: "scope",
  scopeFilter: "",
  usageWindow: 30,
  collapsed: [],
  archived: [],
  theme: (localStorage.getItem("skilldeck-theme") as State["theme"]) || "dark",
  query: "",
  error: "",
  skills: [],
  mcp: [],
  agents: [],
  versions: null,
  usage: null,
  profiles: [],
  activeProfile: "",
  protectedSkills: [],
  repos: [],
  scope: localStorage.getItem("skilldeck-scope") ?? "global",
  scopeOpen: false,
  profileDetail: false,
  notice: "",
  selected: { skills: "", favourites: "", profiles: "", "profile-edit": "", import: "", "add-source": "", paths: "", access: "", onboarding: "", mcp: "", agents: "", versions: "", usage: "" },
};

export const root = document.getElementById("app")!;
export const scopeRank: Record<string, number> = { both: 0, global: 1, project: 2, off: 3, pool: 4, orphan: 5, archived: 6, broken: 7 };
export const scopeMark: Record<string, string> = { both: "◉", global: "●", project: "○", off: "·", pool: "◇", broken: "✕" };

// Tauri installs the IPC bridge before the app module in a normal launch, but a
// cold webview can run the first engine call a tick earlier. Wait for it so the
// repos and profiles load do not fail with a missing __TAURI_INTERNALS__.
let bridge: Promise<void> | null = null;

function hasBridge(): boolean {
  return typeof window !== "undefined" && Boolean((window as unknown as { __TAURI_INTERNALS__?: unknown }).__TAURI_INTERNALS__);
}

function waitForBridge(): Promise<void> {
  if (hasBridge()) return Promise.resolve();
  bridge ??= new Promise((resolve) => {
    const started = Date.now();
    const tick = (): void => {
      if (hasBridge() || Date.now() - started > 2000) {
        resolve();
      } else {
        setTimeout(tick, 20);
      }
    };
    tick();
  });
  return bridge;
}

export async function engine(args: string[]): Promise<string> {
  await waitForBridge();
  return invoke<string>("engine", { args });
}

export async function loadSkills(): Promise<void> {
  // The chosen scope only changes the project side of the scan.
  const args = ["scan", "--json"];
  if (state.scope !== "global") args.push("--repo", state.scope);
  const rows = JSON.parse(await engine(args)) as Skill[];
  state.skills = rows;
  if (!state.selected.skills && rows.length > 0) state.selected.skills = sortedSkills()[0]?.name ?? "";
}

export async function toggleMcpServer(name: string, on: boolean): Promise<McpToggle> {
  return JSON.parse(await engine(["mcp", on ? "on" : "off", name, "--json"])) as McpToggle;
}

export async function loadWhitelist(): Promise<void> {
  const raw = JSON.parse(await engine(["whitelist", "list", "--json"])) as { skills?: string[] };
  state.protectedSkills = raw.skills ?? [];
}

// Protection is engine state, not a link change, so it writes immediately.
export async function setWhitelistSkill(name: string, on: boolean): Promise<void> {
  await engine(["whitelist", on ? "add" : "remove", "skill", name]);
  await loadWhitelist();
}

export async function openPath(path: string): Promise<void> {
  await invoke("open_path", { path });
}

export async function copyPath(text: string): Promise<void> {
  await invoke("copy_path", { text });
}

export async function saveText(name: string, text: string): Promise<string> {
  return invoke<string>("save_text", { name, text });
}

export async function measureMcp(): Promise<void> {
  await engine(["mcp", "measure"]);
}

export async function loadMcp(): Promise<void> {
  state.mcp = JSON.parse(await engine(["mcp", "list", "--json"])) as McpServer[];
  const id = state.selected.mcp;
  if (!state.mcp.some((m) => m.id === id)) {
    state.selected.mcp = state.mcp.find((m) => m.writable)?.id ?? state.mcp[0]?.id ?? "";
  }
}

export async function loadAgents(): Promise<void> {
  const data = JSON.parse(await engine(["agents", "--json"])) as { agents: Agent[] };
  state.agents = data.agents.filter((a) => a.installed);
  if (!state.selected.agents && state.agents.length > 0) state.selected.agents = state.agents[0].key;
}

export async function loadVersions(refresh = false): Promise<void> {
  const args = ["versions", "--json"];
  if (refresh) args.push("--refresh");
  state.versions = JSON.parse(await engine(args)) as VersionsData;
}

export async function loadUsage(since: 7 | 30 | 90 = state.usageWindow): Promise<void> {
  state.usageWindow = since;
  const args = ["usage", "--since", String(since), "--json"];
  if (state.scope !== "global") args.push("--repo", state.scope);
  state.usage = JSON.parse(await engine(args)) as UsageData;
}

export async function versionUpdate(name: string, dryRun: boolean): Promise<VersionDiff> {
  const args = ["versions", "update", name, "--json"];
  if (dryRun) args.splice(3, 0, "--dry-run");
  return JSON.parse(await engine(args)) as VersionDiff;
}

export async function versionPin(name: string, dryRun = false): Promise<VersionPin> {
  const args = ["versions", "pin", name, "--json"];
  if (dryRun) args.splice(3, 0, "--dry-run");
  return JSON.parse(await engine(args)) as VersionPin;
}

export type ProfileApply = {
  profile: string;
  repo: string | null;
  active: string | null;
  actions: string[];
  warning: string | null;
};

export async function applyProfile(name: string, includeGlobal = false): Promise<ProfileApply> {
  const args = ["profile", "apply", name, "--json"];
  if (!includeGlobal) args.push("--no-global");
  return JSON.parse(await engine(args)) as ProfileApply;
}

export function applyImpact(name: string): string {
  const profile = state.profiles.find((item) => item.name === name);
  if (!profile) return "profile not found";
  const current = new Set(state.skills.filter((skill) => skill.scope === "global").map((skill) => skill.name));
  const keep = new Set([...profile.global, ...state.protectedSkills]);
  const on = profile.global.filter((skill) => !current.has(skill)).length;
  const off = [...current].filter((skill) => !keep.has(skill)).length;
  return `global apply: turns on ${on}, turns off ${off}`;
}

export async function duplicateProfile(name: string, newName: string): Promise<void> {
  await engine(["profile", "duplicate", name, newName, "--json"]);
}

export type ProfileSave = { profile: string; path: string; created: boolean };

export type ProfileInput = {
  name: string;
  description?: string;
  global?: string[];
  project?: string[];
  mcp?: string[];
};

export async function saveProfile(input: ProfileInput): Promise<ProfileSave> {
  const args = ["profile", "save", input.name, "--json"];
  if (input.description) args.push("--description", input.description);
  for (const skill of input.global ?? []) args.push("--global", skill);
  for (const skill of input.project ?? []) args.push("--project", skill);
  for (const server of input.mcp ?? []) args.push("--mcp", server);
  return JSON.parse(await engine(args)) as ProfileSave;
}

export type ConfigWrite = { scope: string; entry: string; change: string; path: string };

export type ConfigData = {
  path: string;
  global: string[];
  project: string[];
  problems: string[];
  write?: ConfigWrite;
};

export async function configRead(): Promise<ConfigData> {
  return JSON.parse(await engine(["config", "--json"])) as ConfigData;
}

export async function configWrite(action: "add" | "remove", scope: "global" | "project", entry: string): Promise<ConfigData> {
  return JSON.parse(await engine(["config", action, scope, entry, "--json"])) as ConfigData;
}

export type Repo = {
  path: string;
  name: string;
  skills: number;
  lastUsed: Record<string, number> | null;
  active: boolean;
};

export type Scope = "global" | string;

export async function pickFolder(): Promise<string | null> {
  return invoke<string | null>("pick_folder");
}

export async function addRepo(path: string): Promise<void> {
  await engine(["repos", "add", path, "--json"]);
}

export async function loadRepos(): Promise<void> {
  state.repos = JSON.parse(await engine(["repos", "--json"])) as Repo[];
}

// The chosen scope is either the literal "global" or a repo path. It is kept in
// localStorage so a relaunch lands on the same repo.
export function setScope(scope: Scope): void {
  state.scope = scope;
  localStorage.setItem("skilldeck-scope", scope);
}

export function scopeLabel(): string {
  if (state.scope === "global") return "global";
  return state.repos.find((r) => r.path === state.scope)?.name ?? "no repo";
}

export type ImportItem = {
  name: string;
  dir: string;
  scope: string;
  action: string;
  conflict: boolean;
  reason: string | null;
};

export type AddFound = { name: string; path: string; action: string };

export type AddResult = {
  source: string;
  kind: string;
  found: AddFound[];
  cloned: boolean;
};

export async function importItems(dryRun: boolean, repo = ".", only?: string[], projectOnly = false): Promise<ImportItem[]> {
  const args = ["import", "--repo", repo];
  if (projectOnly) args.push("--project-only");
  if (dryRun) args.push("--dry-run");
  for (const name of only ?? []) args.push("--only", name);
  args.push("--json");
  return JSON.parse(await engine(args)) as ImportItem[];
}

export type RelinkItem = { root: string; name: string; reason?: string; from?: string; to?: string };
export type RelinkResult = { root: string | null; relinked: RelinkItem[]; skipped: RelinkItem[]; dryRun: boolean; count: number };

export async function relinkProject(repo = ".", dryRun = false): Promise<RelinkResult> {
  const args = ["relink", "--repo", repo, "--json"];
  if (dryRun) args.push("--dry-run");
  return JSON.parse(await engine(args)) as RelinkResult;
}

export async function addSource(source: string, dryRun: boolean, only?: string[]): Promise<AddResult> {
  const args = ["add", source];
  if (dryRun) args.push("--dry-run");
  for (const name of only ?? []) args.push("--only", name);
  args.push("--json");
  return JSON.parse(await engine(args)) as AddResult;
}

export type LinkResult = { name: string; root: string | null; scope?: LinkScope | null; actions: string[] };

export async function attachSkill(name: string, root: string, scope: LinkScope, repo = "."): Promise<LinkResult> {
  const args = ["attach", name, repo, "--json", "--root", root, "--scope", scope];
  return JSON.parse(await engine(args)) as LinkResult;
}

export type ManageResult = { name: string; root?: string | null; moved?: boolean; linked?: boolean; path?: string; links?: string[]; skipped?: string[]; removed?: string[]; dryRun?: boolean; action?: string; purged?: boolean };
export type CleanupChange = { root: string; action: string };
export type CleanupResult = { name: string; kept: string; changed: CleanupChange[] };
export type ArchivedSkill = { name: string; path: string; roots: string[]; when: string | null; exists: boolean };

export type PruneResult = { root: string | null; removed: { root: string; name: string; target: string }[]; dryRun: boolean; count: number };

/** Remove skill links whose target is gone. Nothing else is touched. */
export async function pruneLinks(root?: string, dryRun = false, repo?: string): Promise<PruneResult> {
  const args = ["prune-links", "--json"];
  if (root) args.push("--root", root);
  if (repo) args.push("--repo", repo);
  if (dryRun) args.push("--dry-run");
  return JSON.parse(await engine(args)) as PruneResult;
}

/** Every dangling link the engine can see, one absolute path per line. */
export async function auditLinks(): Promise<string[]> {
  const text = (await engine(["audit"])).trim();
  return !text || text === "no dangling links" ? [] : text.split("\n");
}

/** Relink old ~/.agents/skills targets to the library; leave names with no copy. */
export async function repairLinks(): Promise<string[]> {
  const text = (await engine(["repair", "--yes"])).trim();
  return text ? text.split("\n") : [];
}

export async function loadArchived(): Promise<void> {
  state.archived = JSON.parse(await engine(["archived", "--json"])) as ArchivedSkill[];
}

/** Adopt a real agent folder into the library and leave a symlink behind. */
export async function adoptFolder(name: string, root: string, repo = ".", scope?: LinkScope): Promise<ManageResult> {
  const args = ["adopt", name, repo, "--root", root, "--json"];
  if (scope) args.push("--scope", scope);
  return JSON.parse(await engine(args)) as ManageResult;
}

/** Disable: library copy to the archive, links removed. */
export async function archiveSkill(name: string, repo?: string): Promise<ManageResult> {
  const args = ["archive", name, "--json"];
  if (repo) args.push("--repo", repo);
  return JSON.parse(await engine(args)) as ManageResult;
}

/** Enable: archive copy back to the library, recorded roots relinked. */
export async function unarchiveSkill(name: string, repo?: string): Promise<ManageResult> {
  const args = ["unarchive", name, "--json"];
  if (repo) args.push("--repo", repo);
  return JSON.parse(await engine(args)) as ManageResult;
}

/** Hard delete of the archived copy, the second step of uninstall. */
export async function purgeSkill(name: string, yes = false): Promise<ManageResult> {
  const args = ["purge", name, "--json"];
  if (yes) args.push("--yes");
  return JSON.parse(await engine(args)) as ManageResult;
}

/** Hard delete of a live skill. The UI only calls this with yes. */
export async function deleteSkill(name: string, yes = false): Promise<ManageResult> {
  const args = ["delete", name, "--json"];
  if (yes) args.push("--yes");
  return JSON.parse(await engine(args)) as ManageResult;
}

/** Copy a skill into another root as a symlink or as a real folder. */
export async function copySkill(name: string, to: string, mode: "link" | "copy", repo = ".", scope?: LinkScope): Promise<ManageResult> {
  const args = ["copy", name, repo, "--to", to, mode === "copy" ? "--copy" : "--link", "--json"];
  if (scope) args.push("--scope", scope);
  return JSON.parse(await engine(args)) as ManageResult;
}

/** Move: the new root is created first, the old one is detached after. */
export async function moveSkill(name: string, from: string, to: string, repo = "."): Promise<ManageResult> {
  await copySkill(name, to, "link", repo);
  const detached = await detachSkill(name, from, "global", repo);
  return { name, root: from, action: detached.actions[0] ?? "moved" };
}

/** Keep one primary root and turn identical duplicates into symlinks. */
export async function cleanupSkill(name: string, keep: string, repo = ".", dryRun = false): Promise<CleanupResult> {
  const args = ["cleanup", name, repo, "--keep", keep, "--json"];
  if (dryRun) args.push("--dry-run");
  return JSON.parse(await engine(args)) as CleanupResult;
}

export async function detachSkill(name: string, root: string, scope: LinkScope, repo = "."): Promise<LinkResult> {
  const args = ["detach", name, repo, "--json", "--root", root, "--scope", scope];
  return JSON.parse(await engine(args)) as LinkResult;
}

export async function loadProfiles(): Promise<void> {
  const map = JSON.parse(await engine(["profiles", "--json"])) as Record<string, Profile>;
  state.profiles = Object.values(map).sort((a, b) => a.name.localeCompare(b.name));
  const raw = JSON.parse(await engine(["state", "--json"])) as {
    profiles?: { active?: string | null };
    whitelist?: { skills?: string[] };
  };
  state.activeProfile = raw.profiles?.active ?? "";
  state.protectedSkills = raw.whitelist?.skills ?? [];
}

export function sortedSkills(): Skill[] {
  const q = state.query.toLowerCase();
  const hit = (s: Skill): boolean =>
    s.name.toLowerCase().includes(q) ||
    s.owner.toLowerCase().includes(q) ||
    s.tags.some((tag) => tag.includes(q));
  return [...state.skills]
    .filter((s) => (q ? hit(s) : true))
    .sort((a, b) => ((scopeRank[a.scope] ?? 9) - (scopeRank[b.scope] ?? 9)) || a.name.localeCompare(b.name));
}
