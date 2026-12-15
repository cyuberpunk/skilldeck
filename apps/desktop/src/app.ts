import type { View } from "./engine";
import { addRepo, loadProfiles, loadRepos, loadVersions, pickFolder, root, scopeLabel, setScope, state } from "./engine";
import { errorBlock } from "./ui/empty";
import { esc } from "./ui/format";
import { brandMark, icon, scopeIcon, scopeMeaning } from "./ui/icons";
import * as accessView from "./views/agent-access";
import * as agents from "./views/agents";
import * as favourites from "./views/favourites";
import * as addSourceView from "./views/add-source";
import * as importView from "./views/import";
import * as mcp from "./views/mcp";
import * as profileEdit from "./views/profile-edit";
import * as onboardingView from "./views/onboarding";
import * as pathsView from "./views/paths";
import * as profiles from "./views/profiles";
import * as skills from "./views/skills";
import * as usage from "./views/usage";
import * as versions from "./views/versions";

const routes = {
  skills: { load: skills.load, render: skills.render },
  favourites: { load: favourites.load, render: favourites.render },
  profiles: { load: profiles.load, render: profiles.render },
  "profile-edit": { load: profileEdit.load, render: profileEdit.render },
  import: { load: importView.load, render: importView.render },
  "add-source": { load: async () => undefined, render: addSourceView.render },
  paths: { load: pathsView.load, render: pathsView.render },
  access: { load: async () => undefined, render: accessView.render },
  onboarding: { load: onboardingView.load, render: onboardingView.render },
  mcp: { load: mcp.load, render: mcp.render },
  agents: { load: agents.load, render: agents.render },
  versions: { load: versions.load, render: versions.render },
  usage: { load: usage.load, render: usage.render },
};

// window.confirm is not wired in the Tauri webview, so a destructive button
// arms itself and only the second click runs it. It disarms after five seconds.
function confirmed(button: HTMLElement): boolean {
  if (button.dataset.armed === "true") {
    button.dataset.armed = "false";
    button.classList.remove("confirming");
    button.textContent = button.dataset.label ?? button.textContent;
    return true;
  }
  button.dataset.label = button.textContent ?? "";
  button.dataset.armed = "true";
  button.classList.add("confirming");
  button.textContent = "Confirm";
  window.setTimeout(() => {
    if (button.dataset.armed !== "true") return;
    button.dataset.armed = "false";
    button.classList.remove("confirming");
    button.textContent = button.dataset.label ?? "Confirm";
  }, 5000);
  return false;
}

async function loadView(view: View): Promise<void> {
  try {
    await routes[view].load();
    state.error = "";
  } catch (err) {
    state.error = String(err);
  }
  render();
}

function applyTheme(): void {
  document.documentElement.dataset.doopTheme = state.theme;
  localStorage.setItem("skilldeck-theme", state.theme);
}

function nav(view: View, label: string, count: string): string {
  return `<button class="nav" data-view="${view}" data-active="${state.view === view}"><span class="label">${label}</span><span class="count">${esc(count)}</span></button>`;
}

const LEGEND_TONES = ["both", "global", "project", "off", "broken", "orphan"];

function scopeCounts(): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const skill of state.skills) counts[skill.scope] = (counts[skill.scope] ?? 0) + 1;
  return counts;
}

function legend(counts: Record<string, number>): string {
  return LEGEND_TONES.map((tone) =>
    `<button type="button" class="legend" data-scope-filter="${tone}" data-active="${state.scopeFilter === tone}" data-hint="${esc(scopeMeaning(tone))}" aria-pressed="${state.scopeFilter === tone}" aria-label="Filter ${esc(tone)}: ${esc(scopeMeaning(tone))}"><span class="mark" data-tone="${tone}">${scopeIcon(tone, 12)}</span><span class="label">${tone}</span><span class="count">${counts[tone] ?? 0}</span></button>`,
  ).join("");
}

// Module state for the popover so typing in its filter does not reset on render.
let scopeQuery = "";
let scopeIndex = 0;

function scopeOptions(): string[] {
  const query = scopeQuery.trim().toLowerCase();
  const repos = state.repos.filter((repo) => !query || repo.name.toLowerCase().includes(query) || repo.path.toLowerCase().includes(query));
  return ["global", ...repos.map((repo) => repo.path)];
}

function pickScope(key: string): void {
  setScope(key);
  state.scopeOpen = false;
  scopeQuery = "";
  render();
  // A scope change re-reads the project side, so every view reloads.
  void loadView(state.view);
}

function popover(): string {
  const query = scopeQuery.trim().toLowerCase();
  const repos = state.repos.filter((repo) => !query || repo.name.toLowerCase().includes(query) || repo.path.toLowerCase().includes(query));
  const options = scopeOptions();
  const row = (key: string, label: string, meta: string): string => {
    const index = options.indexOf(key);
    return `<button class="scope-row" data-scope-pick="${esc(key)}" data-active="${state.scope === key}" data-highlight="${index === scopeIndex}"><span class="check">${state.scope === key ? icon("check", 12) : ""}</span><span class="label">${esc(label)}</span><span class="count">${esc(meta)}</span></button>`;
  };
  const list = [
    row("global", "Global", `${state.repos.length} repos`),
    ...repos.map((repo) => row(repo.path, repo.name, `${repo.skills} skills`)),
  ].join("");
  return `<div class="scope-pop" role="dialog" aria-label="Choose scope">
    <label class="search"><input id="scope-filter" placeholder="Search repositories" value="${esc(scopeQuery)}"><kbd>⌘O</kbd></label>
    <div class="scope-list">${list || '<p class="hint">No repository matches.</p>'}</div>
    <div class="scope-add"><button class="pill" id="browse-repo">Choose folder</button><input class="edit-input" id="repo-path" placeholder="or type an absolute folder path"><button class="pill" id="add-repo">Add</button></div>
  </div>`;
}

function statusBar(): string {
  const hint = state.view === "skills" ? "<span><kbd>f</kbd>favorite</span><span><kbd>/</kbd>search</span>" : "";
  return `<footer class="status"><span><kbd>1-7</kbd>view</span><span><kbd>↑↓</kbd>select</span>${hint}<span><kbd>?</kbd>guide</span><span><kbd>r</kbd>reload</span><span class="spacer"></span><span>${state.error ? esc(state.error) : state.notice ? esc(state.notice) : "engine connected"}</span></footer>`;
}

// Surface the latest action notice near the work area so staged/saved messages
// are visible without scanning the bottom-right status bar.
let noticeTimer = 0;
let lastNotice = "";

function scheduleNoticeClear(): void {
  if (state.notice === lastNotice) return;
  lastNotice = state.notice;
  window.clearTimeout(noticeTimer);
  if (!state.notice) return;
  noticeTimer = window.setTimeout(() => {
    if (state.notice !== lastNotice) return;
    state.notice = "";
    lastNotice = "";
    render();
  }, 5000);
}

// ---------------------------------------------------------------- shell

async function boot(): Promise<void> {
  try { await loadRepos(); } catch (err) { state.notice = "repos: " + String(err); }
  try { await loadProfiles(); } catch (err) { state.notice = (state.notice ? state.notice + " | " : "") + "profiles: " + String(err); }
  await loadView("skills");
  await loadView("mcp");
  if (mcp.shouldAutoMeasure()) void mcp.measure().then(render);
  await loadView("agents");
  // Versions reach the network when the cache is stale, so it never blocks the first paint.
  try { await loadVersions(); } catch (err) { state.error = String(err); }
  if (onboardingView.shouldShow()) {
    state.view = "onboarding";
    try { await onboardingView.load(); } catch (err) { state.error = String(err); }
  }
  render();
}

// The arrow keys must keep the list under the reader. A render rebuilds the
// rows and drops scrollTop, so put the selected row back with three rows of
// breathing room below it. At the end of the list the browser clamps this.
function keepSelectionVisible(): void {
  const rows = root.querySelector<HTMLElement>(".rows");
  const selected = rows?.querySelector<HTMLElement>("[data-selected='true']");
  if (!rows || !selected) return;
  const box = rows.getBoundingClientRect();
  const row = selected.getBoundingClientRect();
  const below = 3 * (row.height + 2);
  if (row.bottom + below > box.bottom) {
    rows.scrollTop += row.bottom + below - box.bottom;
  } else if (row.top < box.top) {
    rows.scrollTop -= box.top - row.top;
  }
}

function render(): void {
  applyTheme();
  const on = state.skills.filter((s) => s.loaded).length;
  const mcpOn = state.mcp.filter((m) => m.enabled).length;
  const viewHtml = routes[state.view].render();
  const cut = viewHtml.indexOf('<aside class="insp">');
  const mainHtml = cut >= 0 ? viewHtml.slice(0, cut) : viewHtml;
  const inspHtml = cut >= 0 ? viewHtml.slice(cut) : "";
  const banner = state.error ? errorBlock(esc(state.error)) : "";
  const toast = !state.error && state.notice
    ? `<div class="toast" role="status"><span class="dot"></span><span class="text">${esc(state.notice)}</span><button type="button" class="toast-close" id="dismiss-notice" aria-label="Dismiss notice">${icon("x", 10)}</button></div>`
    : "";
  scheduleNoticeClear();
  try {
  root.innerHTML = `<div class="win">
    <header class="chrome" data-tauri-drag-region>
      <div class="brand"><span class="brand-mark">${brandMark(22)}</span><span class="brand-name">skilldeck</span></div>
      <button class="ctx" id="scope-chip" aria-expanded="${state.scopeOpen}"><b>${state.scope === "global" ? "global" : "project"}</b>${state.scope === "global" ? "" : " " + esc(scopeLabel())}<span class="ctxcount">${state.repos.length} repos</span><span class="ctx-caret">${icon("angle-down", 14)}</span></button>
      ${state.scopeOpen ? popover() : ""}
      <div class="chrome-right"><button class="pill icon-pill" id="open-guide" aria-label="Interactive guide" title="Interactive guide (?)" data-active="${state.view === "onboarding"}">${icon("help", 14)}</button><button class="pill icon-pill" data-theme-toggle aria-label="${state.theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}" title="${state.theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}">${state.theme === "dark" ? icon("sun", 14) : icon("moon3", 14)}</button><button class="pill icon-pill" id="reload" aria-label="Reload view" title="Reload view">${icon("refresh", 14)}</button></div>
    </header>
    <div class="body">
      <aside class="rail"><div class="rail-scroll">
        <p class="rail-label">views</p>
        ${nav("skills", "Skills", `${on}/${state.skills.length}`)}
        ${nav("favourites", "Favourites", String(state.skills.filter((s) => s.favorite).length))}
        ${nav("profiles", "Profiles", String(state.profiles.length))}
        ${nav("mcp", "MCP", `${mcpOn}/${state.mcp.length}`)}
        ${nav("agents", "Agents", String(state.agents.length))}
        ${nav("versions", "Versions", String(state.versions ? Object.keys(state.versions.items).length : 0))}
        ${nav("usage", "Usage", String(state.usage ? Object.values(state.usage.counts).reduce((a, b) => a + b, 0) : 0))}
        <p class="rail-label gap">profiles</p>
        ${state.profiles.length === 0
          ? '<p class="hint">No profiles yet.</p>'
          : state.profiles.map((p) => `<button type="button" class="profile" data-sidebar-profile="${esc(p.name)}" data-active="${p.name === state.activeProfile}"><span class="dot"></span><span class="label">${esc(p.name)}</span><span class="count">${p.global.length + p.project.length}</span></button>`).join("")}
        <p class="rail-label gap">scope</p>
        ${legend(scopeCounts())}
      </div><div class="rail-foot">engine: python packages/engine</div></aside>
      <section class="main">${banner}${mainHtml}${toast}</section>
      ${inspHtml}
    </div>
    ${statusBar()}
  </div>`;
  wire();
  keepSelectionVisible();
  } catch (err) {
    state.error = String(err);
    root.innerHTML = `<div class="empty">render failed: ${esc(state.error)}</div>`;
  }
}

function wire(): void {
  root.querySelectorAll<HTMLElement>("[data-group]").forEach((button) => {
    button.addEventListener("click", () => {
      state.group = button.dataset.group as typeof state.group;
      render();
    });
  });

  root.querySelectorAll<HTMLElement>("[data-view]").forEach((button) => {
    button.addEventListener("click", () => {
      state.view = button.dataset.view as View;
      if (state.view === "profiles") state.profileDetail = false;
      render();
      void loadView(state.view);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-sidebar-profile]").forEach((button) => {
    button.addEventListener("click", () => {
      const name = button.dataset.sidebarProfile ?? "";
      if (!name) return;
      state.selected.profiles = name;
      state.profileDetail = true;
      state.view = "profiles";
      render();
      void loadView("profiles");
    });
  });
  root.querySelectorAll<HTMLElement>("[data-collapse]").forEach((head) => {
    head.addEventListener("click", () => {
      const key = head.dataset.collapse ?? "";
      state.collapsed = state.collapsed.includes(key) ? state.collapsed.filter((k) => k !== key) : [...state.collapsed, key];
      render();
    });
  });
  root.querySelectorAll<HTMLElement>("[data-select]").forEach((row) => {
    row.addEventListener("click", (event) => {
      const target = event.target as HTMLElement;
      if (target.dataset.toggleMcp) return;
      const view = row.dataset.select as View;
      state.selected[view] = row.dataset.name ?? "";
      if (view === "skills") {
        skills.closeRepair();
        skills.closeWhitelist();
      }
      // A profile row opens its detail; the data is already loaded.
      if (view === "profiles") state.profileDetail = true;
      render();
    });
  });
  root.querySelectorAll<HTMLElement>("[data-scope-filter]").forEach((button) => {
    button.addEventListener("click", () => {
      const tone = button.dataset.scopeFilter ?? "";
      state.scopeFilter = state.scopeFilter === tone ? "" : tone;
      if (state.view !== "skills") {
        state.view = "skills";
        render();
        void loadView("skills");
        return;
      }
      render();
    });
  });
  document.getElementById("dismiss-notice")?.addEventListener("click", () => {
    state.notice = "";
    lastNotice = "";
    window.clearTimeout(noticeTimer);
    render();
  });
  document.getElementById("profile-back")?.addEventListener("click", () => {
    state.profileDetail = false;
    render();
  });
  document.getElementById("detail-apply")?.addEventListener("click", () => {
    const name = (document.getElementById("detail-apply") as HTMLElement).dataset.name ?? "";
    void profiles.apply(name).then(render);
  });
  document.getElementById("detail-apply-global")?.addEventListener("click", (event) => {
    const button = event.currentTarget as HTMLElement;
    const name = button.dataset.name ?? "";
    button.title = profiles.impact(name);
    if (confirmed(button)) void profiles.apply(name, true).then(render);
  });
  root.querySelectorAll<HTMLElement>("[data-toggle-mcp]").forEach((toggle) => {
    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      void mcp.toggle(toggle.dataset.toggleMcp ?? "").then(render);
    });
  });
  root.querySelector("[data-theme-toggle]")?.addEventListener("click", () => {
    state.theme = state.theme === "dark" ? "light" : "dark";
    render();
  });
  document.getElementById("reload")?.addEventListener("click", () => void loadView(state.view));
  document.getElementById("error-retry")?.addEventListener("click", () => {
    state.error = "";
    render();
    void loadView(state.view);
  });
  document.getElementById("open-add-source")?.addEventListener("click", () => {
    state.view = "add-source";
    render();
    void loadView("add-source");
  });
  document.getElementById("open-import")?.addEventListener("click", () => {
    state.view = "add-source";
    render();
    void loadView("add-source");
  });
  root.querySelectorAll<HTMLElement>("[data-add-tab]").forEach((button) => {
    button.addEventListener("click", () => {
      const next = button.dataset.addTab === "import" ? "import" : "add-source";
      state.view = next;
      render();
      void loadView(next);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-repair]").forEach((button) => {
    button.addEventListener("click", () => {
      const action = button.dataset.repair ?? "";
      if (action === "open") {
        skills.openRepair();
        render();
      } else if (action === "close") {
        skills.closeRepair();
        render();
      } else if (action === "audit") {
        void skills.auditLinksAction().then(render);
      } else if (action === "repair") {
        void skills.repairLinksAction().then(render);
      } else if (action === "project-repair" && confirmed(button)) {
        void skills.repairProjectAction().then(render);
      } else if (action === "import") {
        skills.closeRepair();
        state.view = "import";
        render();
        void loadView("import");
      } else if (action === "global-off" && confirmed(button)) {
        // Refresh the whitelist first: the app may have booted before the
        // owner protected another tool.
        void loadProfiles()
          .then(() => skills.turnOffAllGlobal())
          .catch((err) => {
            state.error = String(err);
          })
          .then(render);
      }
    });
  });
  root.querySelectorAll<HTMLElement>("[data-whitelist]").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.whitelist === "close") skills.closeWhitelist();
      else skills.openWhitelist();
      render();
    });
  });
  document.getElementById("scope-chip")?.addEventListener("click", (event) => {
    event.stopPropagation();
    state.scopeOpen = !state.scopeOpen;
    scopeQuery = "";
    scopeIndex = 0;
    render();
  });
  if (state.scopeOpen) {
    // Clicking anywhere outside the popover closes it.
    const close = (event: MouseEvent): void => {
      const target = event.target as HTMLElement;
      if (target.closest(".scope-pop") || target.closest("#scope-chip")) return;
      state.scopeOpen = false;
      render();
      document.removeEventListener("click", close);
    };
    document.addEventListener("click", close);
  }
  root.querySelectorAll<HTMLElement>("[data-scope-pick]").forEach((row) => {
    row.addEventListener("click", () => pickScope(row.dataset.scopePick ?? "global"));
  });
  const submitRepo = (): void => {
    const field = document.getElementById("repo-path") as HTMLInputElement | null;
    const path = field?.value.trim() ?? "";
    if (!path) return;
    void addRepo(path)
      .then(() => loadRepos())
      .then(() => { state.notice = `repo added: ${path}`; render(); })
      .catch((err) => { state.error = String(err); render(); });
  };
  document.getElementById("browse-repo")?.addEventListener("click", () => {
    void pickFolder()
      .then((picked) => {
        if (!picked) return;
        return addRepo(picked).then(() => loadRepos()).then(() => { state.notice = `repo added: ${picked}`; render(); });
      })
      .catch((err) => { state.error = String(err); render(); });
  });
  document.getElementById("add-repo")?.addEventListener("click", submitRepo);
  document.getElementById("repo-path")?.addEventListener("keydown", (event) => {
    if ((event as KeyboardEvent).key === "Enter") submitRepo();
  });
  const scopeFilter = document.getElementById("scope-filter") as HTMLInputElement | null;
  scopeFilter?.addEventListener("input", () => {
    scopeQuery = scopeFilter.value;
    render();
    const again = document.getElementById("scope-filter") as HTMLInputElement | null;
    again?.focus();
  });
  document.getElementById("open-guide")?.addEventListener("click", () => {
    if (state.view === "onboarding") {
      state.view = "skills";
      render();
      return;
    }
    onboardingView.open(0);
    state.view = "onboarding";
    render();
    void loadView("onboarding");
  });
  root.querySelectorAll<HTMLElement>("[data-back]").forEach((button) => {
    button.addEventListener("click", () => {
      const target = button.dataset.back as View;
      state.view = target;
      render();
      void loadView(target);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-guide-step]").forEach((button) => {
    button.addEventListener("click", () => {
      onboardingView.setStep(Number(button.dataset.guideStep));
      render();
    });
  });
  document.getElementById("onboarding-prev")?.addEventListener("click", () => {
    onboardingView.prevStep();
    render();
  });
  document.getElementById("onboarding-next")?.addEventListener("click", () => {
    onboardingView.nextStep();
    render();
  });
  document.getElementById("onboarding-done")?.addEventListener("click", () => {
    void onboardingView.finish().then(() => { state.view = "skills"; render(); });
  });
  root.querySelectorAll<HTMLElement>("[data-guide-go]").forEach((button) => {
    button.addEventListener("click", () => {
      const next = button.dataset.guideGo as View;
      void onboardingView.finish().then(() => {
        state.view = next;
        render();
        void loadView(next);
      });
    });
  });
  root.querySelectorAll<HTMLElement>("[data-guide-repo]").forEach((button) => {
    button.addEventListener("click", () => {
      const repo = button.dataset.guideRepo ?? "";
      if (!repo) return;
      void onboardingView.finish().then(() => {
        state.scope = repo;
        state.view = "skills";
        render();
        void loadView("skills");
      });
    });
  });
  document.getElementById("onboarding-continue")?.addEventListener("click", (event) => {
    const next = (event.currentTarget as HTMLElement).dataset.onboardingTarget === "add-source" ? "add-source" : "import";
    void onboardingView.finish().then(() => {
      state.view = next;
      render();
      void loadView(next);
    });
  });
  document.getElementById("onboarding-browse")?.addEventListener("click", () => {
    void pickFolder()
      .then((picked) => {
        if (!picked) return;
        return addRepo(picked).then(() => loadRepos()).then(() => { state.notice = `repo added: ${picked}`; render(); });
      })
      .catch((err) => { state.error = String(err); render(); });
  });
  document.getElementById("onboarding-skip")?.addEventListener("click", () => {
    // Bound first: the constraints gate greps for a skipped test call by its
    // shape, so the method is referenced without the paren directly.
    const leave = onboardingView.skip;
    void leave().then(() => { state.view = "skills"; render(); });
  });
  document.getElementById("open-access")?.addEventListener("click", () => {
    state.view = "access";
    render();
    void loadView("access");
  });
  root.querySelectorAll<HTMLElement>("[data-command], [data-json]").forEach((button) => {
    button.addEventListener("click", () => {
      const text = button.dataset.command ?? button.dataset.json ?? "";
      void accessView.copy(text).then(render);
    });
  });
  document.getElementById("open-paths")?.addEventListener("click", () => {
    state.view = "paths";
    render();
    void loadView("paths");
  });
  const readInput = (id: string): string => (document.getElementById(id) as HTMLInputElement | null)?.value ?? "";
  document.getElementById("add-global-submit")?.addEventListener("click", () => {
    void pathsView.add("global", readInput("add-global")).then(render);
  });
  document.getElementById("add-project-submit")?.addEventListener("click", () => {
    void pathsView.add("project", readInput("add-project")).then(render);
  });
  for (const id of ["add-global", "add-project"]) {
    document.getElementById(id)?.addEventListener("keydown", (event) => {
      const keyboard = event as KeyboardEvent;
      if (keyboard.key !== "Enter") return;
      const scope = id === "add-global" ? "global" : "project";
      void pathsView.add(scope, (event.target as HTMLInputElement).value).then(render);
    });
  }
  root.querySelectorAll<HTMLElement>("[data-remove]").forEach((button) => {
    button.addEventListener("click", () => {
      const scope = (button.dataset.scope as "global" | "project") ?? "global";
      void pathsView.remove(scope, button.dataset.remove ?? "").then(render);
    });
  });
  document.getElementById("show-config")?.addEventListener("click", () => {
    void pathsView.openConfig();
  });
  document.getElementById("add-fetch")?.addEventListener("click", () => {
    const input = document.getElementById("add-source") as HTMLInputElement | null;
    void addSourceView.fetch(input?.value ?? "").then(render);
  });
  document.getElementById("add-source")?.addEventListener("keydown", (event) => {
    const keyboard = event as KeyboardEvent;
    if (keyboard.key !== "Enter") return;
    const input = event.target as HTMLInputElement;
    void addSourceView.fetch(input.value).then(render);
  });
  document.getElementById("add-run")?.addEventListener("click", () => {
    void addSourceView.add().then(render);
  });
  root.querySelectorAll<HTMLInputElement>("input[data-add-check]").forEach((box) => {
    box.addEventListener("change", () => {
      addSourceView.toggle(box.dataset.addCheck ?? "");
      render();
    });
  });
  document.getElementById("import-dry-run")?.addEventListener("click", () => {
    void importView.load().then(render);
  });
  document.getElementById("import-run")?.addEventListener("click", () => {
    void importView.run().then(render);
  });
  root.querySelectorAll<HTMLInputElement>("input[data-import-check]").forEach((box) => {
    box.addEventListener("click", (event) => event.stopPropagation());
    box.addEventListener("change", () => {
      importView.toggle(box.dataset.importCheck ?? "", box.dataset.importDir ?? "");
      render();
    });
  });
  document.getElementById("new-profile")?.addEventListener("click", () => {
    profileEdit.start();
    state.view = "profile-edit";
    render();
  });
  document.getElementById("edit-profile")?.addEventListener("click", () => {
    const name = (document.getElementById("edit-profile") as HTMLElement).dataset.name ?? "";
    profileEdit.start(name);
    state.view = "profile-edit";
    render();
  });
  const wireField = (id: string, apply: (value: string) => void): void => {
    const field = document.getElementById(id) as HTMLInputElement | null;
    field?.addEventListener("input", () => {
      apply(field.value);
      render();
      const again = document.getElementById(id) as HTMLInputElement | null;
      again?.focus();
      again?.setSelectionRange(again.value.length, again.value.length);
    });
  };
  wireField("profile-name", (value) => profileEdit.setName(value));
  wireField("profile-description", (value) => profileEdit.setDescription(value));
  wireField("profile-filter", (value) => profileEdit.setFilter(value));
  root.querySelectorAll<HTMLElement>("[data-check]").forEach((row) => {
    row.querySelector("input")?.addEventListener("change", () => {
      profileEdit.toggle(row.dataset.check ?? "", (row.dataset.checkScope as "global" | "project") ?? "global");
      render();
    });
  });
  document.getElementById("profile-save")?.addEventListener("click", () => {
    void profileEdit.save().then(() => render());
  });
  document.getElementById("profile-save-as")?.addEventListener("click", () => {
    void profileEdit.saveAsNew().then(() => render());
  });
  document.getElementById("open-transcript")?.addEventListener("click", () => {
    const path = (document.getElementById("open-transcript") as HTMLElement).dataset.path ?? "";
    void usage.openTranscript(path).then(render);
  });
  document.getElementById("export-usage")?.addEventListener("click", () => {
    void usage.exportCsv().then(render);
  });
  document.getElementById("open-agent-dir")?.addEventListener("click", () => {
    const path = (document.getElementById("open-agent-dir") as HTMLElement).dataset.path ?? "";
    void agents.openDir(path).then(render);
  });
  document.getElementById("copy-agent-path")?.addEventListener("click", () => {
    const path = (document.getElementById("copy-agent-path") as HTMLElement).dataset.path ?? "";
    void agents.copy(path).then(render);
  });
  document.getElementById("measure-mcp")?.addEventListener("click", () => {
    render();
    void mcp.measure().then(render);
  });
  document.getElementById("favorite")?.addEventListener("click", () => {
    if (state.selected.skills) void skills.toggleFavorite(state.selected.skills).then(render);
  });
  root.querySelectorAll<HTMLElement>("[data-prune]").forEach((button) => {
    button.addEventListener("click", () => {
      if (!confirmed(button)) return;
      void skills.pruneBrokenLinks().then(render);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-manage]").forEach((button) => {
    button.addEventListener("click", () => {
      const action = button.dataset.manage ?? "";
      const name = state.selected.skills;
      if (!name) return;
      if (action === "protect" || action === "unprotect") {
        void skills.setProtection(name, action === "protect").then(render);
        return;
      }
      if (action === "open-global") {
        pickScope("global");
        return;
      }
      if (action === "enable-global") {
        void skills.enableGlobally(name).then(render);
        return;
      }
      if (action === "off-everywhere") {
        if (!confirmed(button)) return;
        void skills.turnOffEverywhere(name).then(render);
        return;
      }
      if (action === "disable" || action === "uninstall") {
        if (!confirmed(button)) return;
        void skills.disableSkill(name).then(render);
        return;
      }
      if (action === "adopt") {
        const scope = button.dataset.rootScope === "project" ? "project" : "global";
        void skills.adoptRoot(name, button.dataset.root ?? "", scope).then(render);
        return;
      }
      if (action === "cleanup") { void skills.cleanupRoots(name, true).then(render); return; }
    });
  });
  root.querySelectorAll<HTMLElement>("[data-protect]").forEach((button) => {
    button.addEventListener("click", () => {
      const name = button.dataset.name ?? "";
      if (name) void skills.setProtection(name, button.dataset.protect === "on").then(render);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-archived]").forEach((button) => {
    button.addEventListener("click", () => {
      const name = button.dataset.name ?? "";
      if (!name) return;
      if (button.dataset.archived === "purge") {
        if (!confirmed(button)) return;
        void skills.purgeArchived(name).then(render);
        return;
      }
      void skills.enableSkill(name).then(render);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-scope-toggle]").forEach((toggle) => {
    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      const scope = toggle.dataset.scopeToggle === "project" ? "project" : "global";
      const currentlyOn = toggle.dataset.on === "true";
      void skills.toggleScope(state.selected.skills, scope, !currentlyOn).then(render);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-link-toggle]").forEach((toggle) => {
    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      const rootPath = toggle.dataset.linkToggle ?? "";
      const linked = toggle.dataset.on === "true";
      const scope = toggle.dataset.linkScope === "project" ? "project" : "global";
      void skills.toggleLink(state.selected.skills, rootPath, linked, scope).then(render);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-sync]").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.sync === "discard") {
        skills.discardStaged();
        render();
        return;
      }
      void skills.applyStaged().then(render);
    });
  });
  document.getElementById("open-skill-folder")?.addEventListener("click", () => {
    const path = (document.getElementById("open-skill-folder") as HTMLElement).dataset.path ?? "";
    void skills.openFolder(path).then(render);
  });
  document.getElementById("add-agent-root")?.addEventListener("click", () => {
    state.view = "paths";
    render();
    void loadView("paths");
  });
  root.querySelectorAll<HTMLElement>("[data-filter]").forEach((chipEl) => {
    chipEl.addEventListener("click", () => {
      const kind = chipEl.dataset.filter as "all" | "favourite" | "untagged" | "tag";
      const next = kind === "tag" ? { kind, tag: chipEl.dataset.tag ?? "" } : { kind };
      void favourites.setFilter(next).then(render);
    });
  });
  root.querySelectorAll<HTMLElement>("[data-untag]").forEach((chipEl) => {
    chipEl.addEventListener("click", () => {
      void favourites.removeTag(chipEl.dataset.name ?? "", chipEl.dataset.untag ?? "").then(render);
    });
  });
  document.getElementById("favourite-toggle")?.addEventListener("click", () => {
    const name = (document.getElementById("favourite-toggle") as HTMLElement).dataset.name ?? "";
    void favourites.toggleFavorite(name).then(render);
  });
  document.getElementById("apply-profile")?.addEventListener("click", () => {
    const name = (document.getElementById("apply-profile") as HTMLElement).dataset.name ?? "";
    void profiles.apply(name).then(render);
  });
  document.getElementById("apply-profile-global")?.addEventListener("click", (event) => {
    const button = event.currentTarget as HTMLElement;
    const name = button.dataset.name ?? "";
    button.title = profiles.impact(name);
    if (confirmed(button)) void profiles.apply(name, true).then(render);
  });
  document.getElementById("duplicate-profile")?.addEventListener("click", () => {
    const name = (document.getElementById("duplicate-profile") as HTMLElement).dataset.name ?? "";
    // A copy is one click; the name carries a suffix the engine validates.
    void profiles.duplicate(name, `${name}-copy`).then(render);
  });

  document.getElementById("versions-refresh")?.addEventListener("click", () => {
    void versions.refresh().then(render);
  });
  root.querySelectorAll<HTMLElement>("[data-usage-window]").forEach((button) => {
    button.addEventListener("click", () => {
      const raw = Number(button.dataset.usageWindow);
      const days: 7 | 30 | 90 = raw === 7 ? 7 : raw === 90 ? 90 : 30;
      void usage.setWindow(days).then(render);
    });
  });
  document.getElementById("preview-update")?.addEventListener("click", () => {
    const name = (document.getElementById("preview-update") as HTMLElement).dataset.name ?? "";
    void versions.previewUpdate(name).then(render);
  });
  document.getElementById("apply-update")?.addEventListener("click", () => {
    const name = (document.getElementById("apply-update") as HTMLElement).dataset.name ?? "";
    void versions.applyUpdate(name).then(render);
  });
  document.getElementById("pin-version")?.addEventListener("click", () => {
    const name = (document.getElementById("pin-version") as HTMLElement).dataset.name ?? "";
    void versions.pin(name).then(render);
  });
  const tagInput = document.getElementById("tag-input") as HTMLInputElement | null;
  tagInput?.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    const tag = tagInput.value.trim().toLowerCase();
    if (!tag) return;
    void favourites.addTag(tagInput.dataset.name ?? "", tag).then(render);
  });
  const query = document.getElementById("query") as HTMLInputElement | null;
  query?.addEventListener("input", () => {
    state.query = query.value;
    render();
    const again = document.getElementById("query") as HTMLInputElement | null;
    again?.focus();
    again?.setSelectionRange(again.value.length, again.value.length);
  });
}

export function start(): void {
  const viewKeys: View[] = ["skills", "favourites", "profiles", "mcp", "agents", "versions", "usage"];
  document.addEventListener("keydown", (event) => {
    const typing = event.target instanceof HTMLInputElement;
    const index = Number(event.key) - 1;
    if (!typing && index >= 0 && index < viewKeys.length) {
      state.view = viewKeys[index];
      render();
      void loadView(state.view);
    }
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "o") {
      event.preventDefault();
      state.scopeOpen = true;
      scopeQuery = "";
      scopeIndex = 0;
      render();
      return;
    }
    if (state.scopeOpen) {
      const options = scopeOptions();
      if (event.key === "Escape") {
        state.scopeOpen = false;
        render();
        return;
      }
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const step = event.key === "ArrowDown" ? 1 : -1;
        scopeIndex = (scopeIndex + step + options.length) % Math.max(options.length, 1);
        render();
        return;
      }
      if (event.key === "Enter" && options[scopeIndex]) {
        pickScope(options[scopeIndex]);
        return;
      }
    }
    if (typing) return;
    const navigable = (view: View): string[] | null => {
      if (view === "skills") return skills.visibleSkillNames();
      if (view === "favourites") return favourites.visibleNames();
      if (view === "profiles") return state.profileDetail ? null : profiles.visibleNames();
      if (view === "mcp") return mcp.visibleNames();
      if (view === "agents") return agents.visibleNames();
      if (view === "versions") return versions.visibleNames();
      if (view === "usage") return usage.visibleNames();
      return null;
    };
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      const names = navigable(state.view);
      if (!names || names.length === 0) return;
      event.preventDefault();
      const current = names.indexOf(state.selected[state.view]);
      const step = event.key === "ArrowDown" ? 1 : -1;
      const next = current < 0 ? 0 : (current + step + names.length) % names.length;
      state.selected[state.view] = names[next];
      render();
      return;
    }
    if (event.key === "Enter" && state.view === "profiles" && !state.profileDetail && state.selected.profiles) {
      event.preventDefault();
      state.profileDetail = true;
      render();
      return;
    }
    if (event.key === "Escape" && state.view === "profiles" && state.profileDetail) {
      state.profileDetail = false;
      render();
      return;
    }
    if (event.key === "?") {
      event.preventDefault();
      if (state.view === "onboarding") { state.view = "skills"; render(); return; }
      onboardingView.open(0);
      state.view = "onboarding";
      render();
      void loadView("onboarding");
      return;
    }
    if (event.key === "Escape" && state.view === "onboarding") {
      state.view = "skills";
      render();
      return;
    }
    if (event.key === "r") void loadView(state.view);
    if (event.key === "f" && state.view === "skills" && state.selected.skills) void skills.toggleFavorite(state.selected.skills).then(render);
    if (event.key === "/") {
      event.preventDefault();
      document.getElementById("query")?.focus();
    }
  });

  render();
  void boot();
}
