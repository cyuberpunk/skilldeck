import { afterEach, beforeEach, describe, expect, it } from "vitest";

Object.defineProperty(globalThis, "localStorage", {
  value: { getItem: () => null, setItem: () => undefined, removeItem: () => undefined },
  configurable: true,
});
Object.defineProperty(globalThis, "document", {
  value: { getElementById: () => null },
  configurable: true,
});

const { state } = await import("../engine");
const profileEdit = await import("./profile-edit");
const profiles = await import("./profiles");

const base = globalThis as unknown as { window?: unknown; __TAURI_INTERNALS__?: unknown };
base.window = globalThis;

beforeEach(() => {
  state.skills = [];
  state.profiles = [];
  state.activeProfile = "";
  state.selected.profiles = "";
  state.view = "profile-edit";
  state.profileDetail = false;
  state.error = "";
  state.notice = "";
  delete base.__TAURI_INTERNALS__;
});

afterEach(() => {
  delete base.__TAURI_INTERNALS__;
});

describe("profile editor flow", () => {
  it("starts a new profile with an empty skill selection and a general description prompt", () => {
    profileEdit.start();
    const html = profileEdit.render();
    expect(html).toContain("untitled profile");
    expect(html).toContain("0 skills");
    expect(html).toContain("0 selected, 0 not selected");
    expect(html).toContain('placeholder="What is this profile for?"');
  });

  it("returns to the saved profile detail after saving", async () => {
    const saved = { name: "starter", description: "General setup", global: [], project: [], mcp: [], skills: 0, updatedAt: 1 };
    base.__TAURI_INTERNALS__ = {
      invoke: async (_cmd: string, payload: { args: string[] }) => {
        if (payload.args[0] === "profile" && payload.args[1] === "save") {
          return JSON.stringify({ profile: "starter", path: "/tmp/starter.json", created: true });
        }
        if (payload.args[0] === "profiles") return JSON.stringify({ starter: saved });
        return JSON.stringify({ profiles: { active: "starter" }, whitelist: { skills: [] } });
      },
    };
    profileEdit.start();
    profileEdit.setName("starter");
    profileEdit.setDescription("General setup");
    await expect(profileEdit.save()).resolves.toBe(true);
    expect(state.view).toBe("profiles");
    expect(state.profileDetail).toBe(true);
    expect(state.selected.profiles).toBe("starter");
    expect(profiles.render()).toContain("General setup");
  });

  it("marks Edit as the yellow brand action in the list and detail", () => {
    state.profiles = [{ name: "starter", description: "General setup", global: [], project: [], mcp: [], skills: 0, updatedAt: 1 }];
    state.selected.profiles = "starter";
    const list = profiles.render();
    expect(list).toContain('id="edit-profile" data-name="starter" data-tone="brand"');
    state.profileDetail = true;
    expect(profiles.render()).toContain('id="edit-profile" data-name="starter" data-tone="brand"');
  });
});
