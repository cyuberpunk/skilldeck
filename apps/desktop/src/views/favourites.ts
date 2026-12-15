import type { Skill } from "../engine";
import { engine, loadSkills, sortedSkills, state } from "../engine";
import { chip, chipRow } from "../ui/chips";
import { icon } from "../ui/icons";
import { bytesTokens, esc, folders, human } from "../ui/format";
import { hair, kv, label } from "../ui/inspector";
import { tableHead, tableRow } from "../ui/table";

type Filter = { kind: "all" } | { kind: "favourite" } | { kind: "untagged" } | { kind: "tag"; tag: string };

let filter: Filter = { kind: "all" };

export async function load(): Promise<void> {
  await loadSkills();
}

function matches(skill: Skill): boolean {
  if (filter.kind === "favourite") return skill.favorite;
  if (filter.kind === "untagged") return skill.tags.length === 0;
  if (filter.kind === "tag") return skill.tags.includes(filter.tag);
  return true;
}

function filterChips(): string {
  const all = state.skills.length;
  const favourites = state.skills.filter((s) => s.favorite).length;
  const untagged = state.skills.filter((s) => s.tags.length === 0).length;
  const tags = new Map<string, number>();
  for (const skill of state.skills) for (const tag of skill.tags) tags.set(tag, (tags.get(tag) ?? 0) + 1);
  const on = (kind: Filter["kind"], tag = ""): boolean =>
    filter.kind === kind && (kind !== "tag" || (filter as { tag: string }).tag === tag);
  const items = [
    `<button class="fchip" data-filter="all" data-on="${on("all")}">all ${all}</button>`,
    `<button class="fchip" data-filter="favourite" data-on="${on("favourite")}">${icon("heart2", 11)} favourites ${favourites}</button>`,
    ...[...tags.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .map(([tag, count]) => `<button class="fchip" data-filter="tag" data-tag="${esc(tag)}" data-on="${on("tag", tag)}">tag ${esc(tag)} ${count}</button>`),
    `<button class="fchip" data-filter="untagged" data-on="${on("untagged")}">untagged ${untagged}</button>`,
  ];
  return `<div class="filters">${items.join("")}</div>`;
}

export function render(): string {
  const rows = sortedSkills().filter(matches);
  const selected = state.skills.find((s) => s.name === state.selected.favourites);
  const groups = new Map<string, Skill[]>();
  for (const skill of rows) groups.set(skill.scope, [...(groups.get(skill.scope) ?? []), skill]);
  const on = state.skills.filter((s) => s.loaded).length;
  const favourites = state.skills.filter((s) => s.favorite).length;

  const list = rows.length === 0
    ? `<div class="empty">Nothing matches this filter. Clear it or tag a skill from its inspector.</div>`
    : [...groups.entries()].map(([scope, items]) => {
        const head = `<div class="section"><span class="path">${esc(scope)}</span><span class="meta">${items.length} ${items.length === 1 ? "skill" : "skills"}</span></div>`;
        const body = items.map((s) => tableRow("frow", [
          `<span class="mark">${s.favorite ? icon("heart2", 12) : ""}</span>`,
          `<span class="name">${esc(s.name)}</span>`,
          `<span class="tags">${s.tags.map(esc).join(" · ")}</span>`,
          `<span class="where">${folders(s)} folder${folders(s) === 1 ? "" : "s"}</span>`,
          `<span class="cost">${human(bytesTokens(s.bytes))}</span>`,
        ], `data-select="favourites" data-name="${esc(s.name)}" data-selected="${s.name === state.selected.favourites}"`)).join("");
        return `<div class="group">${head}${body}</div>`;
      }).join("");

  const insp = selected ? `
    ${label("inspector")}
    <h2>${esc(selected.name)}</h2>
    ${chipRow([
      chip(esc(selected.scope), "accent"),
      chip(esc(selected.owner)),
      selected.favorite ? chip("favourite", "accent") : "",
    ])}
    ${hair()}
    ${label(`tags · ${selected.tags.length}`)}
    <div class="tagrow">
      ${selected.tags.map((tag) => `<button class="tag" data-untag="${esc(tag)}" data-name="${esc(selected.name)}">${esc(tag)}<span class="x">${icon("x", 10)}</span></button>`).join("")}
      <input class="tagnew" id="tag-input" data-name="${esc(selected.name)}" placeholder="+ add tag" size="8">
    </div>
    ${hair()}
    ${kv("catalog, per session", `${human(bytesTokens(selected.bytes))} tok`)}
    ${kv("folders", String(folders(selected)))}
    ${filter.kind === "all" ? "" : kv("filter match", filter.kind === "tag" ? `tag ${esc(filter.tag)}` : filter.kind)}
    <p class="hint">Favorites and tags never change a link. They only narrow the list.</p>
    <div class="spacer"></div>
    <button class="pill" id="favourite-toggle" data-name="${esc(selected.name)}" style="justify-content:center">${selected.favorite ? "Remove favorite" : "Mark favorite"}</button>`
    : `<p class="hint">Select a skill to inspect it.</p>`;

  return `<div class="toolbar"><h1>Favourites</h1><span class="counts"><b>${on} on</b> · ${state.skills.length - on} off · ${favourites} favourites</span><span class="spacer"></span><label class="search"><input id="query" placeholder="Search skills, tags" value="${esc(state.query)}"><kbd>/</kbd></label></div>
    ${filterChips()}
    <div class="list">${tableHead("fhead", ["", "skill", "tags", "folders", "cost"])}<div class="rows">${list}</div></div>
    <aside class="insp">${insp}</aside>`;
}

export function visibleNames(): string[] {
  const rows = sortedSkills().filter(matches);
  const groups = new Map<string, Skill[]>();
  for (const skill of rows) groups.set(skill.scope, [...(groups.get(skill.scope) ?? []), skill]);
  return [...groups.values()].flatMap((items) => items.map((s) => s.name));
}

export async function setFilter(next: Filter): Promise<void> {
  filter = next;
}

export async function toggleFavorite(name: string): Promise<void> {
  const skill = state.skills.find((s) => s.name === name);
  try {
    await engine(["favorite", name, skill?.favorite ? "off" : "on"]);
  } catch (err) {
    state.error = String(err);
  }
  await loadSkills();
}

export async function addTag(name: string, tag: string): Promise<void> {
  try {
    await engine(["tag", "add", name, tag]);
  } catch (err) {
    state.error = String(err);
  }
  await loadSkills();
}

export async function removeTag(name: string, tag: string): Promise<void> {
  try {
    await engine(["tag", "remove", name, tag]);
  } catch (err) {
    state.error = String(err);
  }
  await loadSkills();
}
