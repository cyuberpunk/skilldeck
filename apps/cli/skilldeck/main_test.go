// Package main tests the model, not the terminal.
package main

import (
	"encoding/json"
	"strings"
	"testing"

	"github.com/charmbracelet/bubbles/textinput"
	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
)

func key(s string) tea.KeyMsg {
	switch s {
	case " ":
		return tea.KeyMsg{Type: tea.KeySpace}
	case "enter":
		return tea.KeyMsg{Type: tea.KeyEnter}
	case "esc":
		return tea.KeyMsg{Type: tea.KeyEsc}
	}
	return tea.KeyMsg{Type: tea.KeyRunes, Runes: []rune(s)}
}

func sample() model {
	ti := textinput.New()
	return model{
		v:      vSkills,
		search: ti,
		width:  100,
		height: 30,
		// Flat by default so selection tests point at skills, not group headers.
		group: groupFlat,
		skills: []Skill{
			{Name: "alpha", Scope: "global", Loaded: true, Global: []string{".dsh/skills"}},
			{Name: "beta", Scope: "off", Loaded: false},
		},
		mcp:      []MCPRow{{Name: "srv", Enabled: true}},
		usage:    Usage{Window: "30d", Counts: map[string]int{"alpha": 3}},
		profiles: []Profile{{Name: "coding", Description: "rust"}},
	}
}

func TestCursorClamps(t *testing.T) {
	m := sample()
	mm, _ := m.Update(key("k"))
	if mm.(model).cursor != 0 {
		t.Fatalf("cursor went below 0")
	}
	mm, _ = mm.(model).Update(key("j"))
	mm, _ = mm.(model).Update(key("j"))
	if mm.(model).cursor != 1 {
		t.Fatalf("cursor past last row: %d", mm.(model).cursor)
	}
}

func TestSpaceStagesRootToggles(t *testing.T) {
	m := sample()
	m.repo = "/Users/x/project/franplus"
	m.skills[0].Project = []string{".claude/skills"}
	m.skills[0].Links = map[string]string{}
	mm, _ := m.Update(key(" "))
	got := mm.(model)
	if got.confirm != "" {
		t.Fatalf("space must stage, not confirm, got %q", got.confirm)
	}
	if len(got.staged) == 0 {
		t.Fatalf("space should stage the agent roots")
	}
	mm, _ = got.Update(key("D"))
	if len(mm.(model).staged) != 0 {
		t.Fatalf("D should discard staged changes")
	}
}

func TestMCPToggleArmsConfirm(t *testing.T) {
	m := sample()
	m.v = vMCP
	mm, _ := m.Update(key(" "))
	if got := mm.(model); got.confirm != "mcp:srv" {
		t.Fatalf("space on mcp view should arm confirm, got %q", got.confirm)
	}
}

func TestMCPReadOnlyRowRefusesToggle(t *testing.T) {
	m := sample()
	m.v = vMCP
	m.mcp = []MCPRow{{
		ID: "claude:caveman", Name: "caveman", Agent: "claude", AgentName: "Claude Code",
		Writable: false, ConfigLabel: "~/.claude.json", Enabled: true,
	}}
	mm, _ := m.Update(key(" "))
	got := mm.(model)
	if got.confirm != "" {
		t.Fatalf("read-only server must not arm a toggle, got %q", got.confirm)
	}
	if !strings.Contains(got.msg, "read-only") {
		t.Fatalf("read-only refusal should explain itself, got %q", got.msg)
	}
	mm, _ = got.Update(key("!"))
	got = mm.(model)
	if got.confirm != "" || !strings.Contains(got.msg, "always-on covers DSH") {
		t.Fatalf("whitelist must stay DSH-only, got confirm %q msg %q", got.confirm, got.msg)
	}
}

func TestMCPViewShowsAgentsAndDSHOnlyCost(t *testing.T) {
	m := sample()
	m.width, m.height = 150, 40
	m.v = vMCP
	tools, tokens := 4, int64(1800)
	m.mcp = []MCPRow{
		{ID: "ds", Name: "ds", Agent: "dsh", AgentName: "DSH", Writable: true,
			ConfigLabel: "~/.dsh/storages/mcp_manager.json", Enabled: true, Tools: &tools, Tokens: &tokens},
		{ID: "claude:caveman", Name: "caveman", Agent: "claude", AgentName: "Claude Code",
			Writable: false, ConfigLabel: "~/.claude.json", Enabled: true},
	}
	out := m.View()
	for _, want := range []string{"Claude Code", "switchable", "read-only", "DSH sessions only"} {
		if !strings.Contains(out, want) {
			t.Fatalf("MCP view missing %q:\n%s", want, out)
		}
	}
	body := m.overviewBudget(34, 20)
	if !strings.Contains(body, "DSH MCP SCHEMAS") || !strings.Contains(body, "1/1 on") {
		t.Fatalf("schema cost should count DSH rows only:\n%s", body)
	}
}

func TestProfileEnterAppliesToProjectOnly(t *testing.T) {
	m := sample()
	m.v = vProfiles
	mm, _ := m.Update(key("enter"))
	if got := mm.(model); got.confirm != "profile-project:coding" {
		t.Fatalf("enter on profile should apply to project only, got %q", got.confirm)
	}
	mm, _ = mm.(model).Update(key("n"))
	mm, _ = mm.(model).Update(key("G"))
	if got := mm.(model); got.confirm != "profile-global:coding" {
		t.Fatalf("G should apply with globals, got %q", got.confirm)
	}
}

func TestWhitelistedSkillIsMarked(t *testing.T) {
	m := sample()
	m.skills[0].Whitelisted = true
	out := m.View()
	if !strings.Contains(out, "always") {
		t.Fatalf("whitelisted skill should be marked always:\n%s", out)
	}
}

func TestWhitelistParsesEngineJSON(t *testing.T) {
	var w Whitelist
	in := `{"skills":["alpha"],"mcp":["srv"]}`
	if err := json.Unmarshal([]byte(in), &w); err != nil {
		t.Fatalf("parse failed: %v", err)
	}
	if len(w.Skills) != 1 || len(w.MCP) != 1 || w.Skills[0] != "alpha" {
		t.Fatalf("unexpected whitelist: %+v", w)
	}
}

func TestMCPWhitelistLookup(t *testing.T) {
	m := sample()
	m.white = Whitelist{MCP: []string{"srv"}}
	if !m.isWhiteMCP("srv") {
		t.Fatalf("whitelisted server not found")
	}
	if m.isWhiteMCP("other") {
		t.Fatalf("unlisted server reported as whitelisted")
	}
}

func TestFilterNarrowsAndResetsCursor(t *testing.T) {
	m := sample()
	m.cursor = 1
	m.filter = "alph"
	rows := m.visible()
	if len(rows) != 1 || rows[0].Name != "alpha" {
		t.Fatalf("filter did not narrow: %+v", rows)
	}
	m.clamp()
	if m.cursor != 0 {
		t.Fatalf("cursor should clamp into filtered rows, got %d", m.cursor)
	}
}

func TestScanJSONIsList(t *testing.T) {
	var data []Skill
	in := `[{"name":"a","scope":"global","loaded":true,"global":[".dsh/skills"],"bytes":12},` +
		`{"name":"b","scope":"broken","loaded":false,"global":[],"bytes":0}]`
	if err := json.Unmarshal([]byte(in), &data); err != nil {
		t.Fatalf("parse failed: %v", err)
	}
	if len(data) != 2 || data[0].Name != "a" || data[1].Scope != "broken" {
		t.Fatalf("unexpected rows: %+v", data)
	}
	if !data[0].Loaded || data[1].Loaded {
		t.Fatalf("loaded flag not parsed: %+v", data)
	}
}

func TestProfilesJSONIsMap(t *testing.T) {
	var data map[string]Profile
	in := `{"coding":{"global":["a"],"project":["b"],"mcp":[]}}`
	if err := json.Unmarshal([]byte(in), &data); err != nil {
		t.Fatalf("parse failed: %v", err)
	}
	p, ok := data["coding"]
	if !ok || len(p.Global) != 1 || len(p.Project) != 1 {
		t.Fatalf("unexpected profile: %+v", data)
	}
}

func TestUsageJSONShape(t *testing.T) {
	var u Usage
	in := `{"window":"30d","counts":{"alpha":3,"beta":1},"perRepo":{},"skippedFiles":0}`
	if err := json.Unmarshal([]byte(in), &u); err != nil {
		t.Fatalf("parse failed: %v", err)
	}
	if u.Window != "30d" || u.Counts["alpha"] != 3 {
		t.Fatalf("unexpected usage: %+v", u)
	}
}

func TestNarrowLayoutDropsRail(t *testing.T) {
	m := sample()
	m.width, m.height = 70, 24
	out := m.View()
	if strings.Contains(out, "SKILL CATALOG") {
		t.Fatalf("rail should be dropped below 88 columns")
	}
	for _, line := range strings.Split(out, "\n") {
		if w := lipgloss.Width(line); w > 70 {
			t.Fatalf("line wider than terminal: %d cols: %q", w, line)
		}
	}
}

func TestWideLayoutPutsInspectorBelow(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 36
	out := m.View()
	lines := strings.Split(out, "\n")
	// Inspector spans the full width on its own band, under the list. It must
	// start after the list panel and be the last panel before the footer.
	insp := -1
	for i, l := range lines {
		if strings.Contains(l, "inspector") {
			insp = i
		}
	}
	if insp < 0 {
		t.Fatalf("inspector band missing")
	}
	for _, want := range []string{"overview", "SKILL CATALOG"} {
		if !strings.Contains(out, want) {
			t.Fatalf("missing %q", want)
		}
	}
	if lipgloss.Width(lines[insp]) != lipgloss.Width(lines[insp+1]) {
		t.Fatalf("inspector should span the full width")
	}
	for i, line := range lines {
		if w := lipgloss.Width(line); w > 126 {
			t.Fatalf("line %d wider than terminal: %d cols", i, w)
		}
	}
	if !strings.Contains(lines[len(lines)-2], "╰") {
		t.Fatalf("footer should follow the inspector band")
	}
}

func TestFluidNavigationKeys(t *testing.T) {
	m := sample()
	m.width = 126
	mm, _ := m.Update(tea.KeyMsg{Type: tea.KeyTab})
	if mm.(model).v != vProfiles {
		t.Fatalf("tab should move to profiles, got %v", mm.(model).v)
	}
	mm, _ = mm.(model).Update(key("3"))
	if mm.(model).v != vMCP {
		t.Fatalf("3 should jump to MCP, got %v", mm.(model).v)
	}
	mm, _ = mm.(model).Update(key("h"))
	if mm.(model).focus != fNav {
		t.Fatalf("h should focus sidebar")
	}
	mm, _ = mm.(model).Update(key("l"))
	if mm.(model).focus != fMain {
		t.Fatalf("l should return focus to main pane")
	}
}

func TestResolveEnginePrefersEnv(t *testing.T) {
	t.Setenv("SKILLDECK_ENGINE", "/custom/skill_manager.py")
	if got := resolveEngine(); got != "/custom/skill_manager.py" {
		t.Fatalf("resolveEngine = %q, want /custom/skill_manager.py", got)
	}
}

func TestViewRendersWithoutTerminal(t *testing.T) {
	m := sample()
	for _, v := range []view{vSkills, vProfiles, vMCP, vUsage, vSession, vVersions, vHelp} {
		m.v = v
		if out := m.View(); out == "" {
			t.Fatalf("view %d rendered empty", v)
		}
	}
}

func TestTabCyclesEveryView(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 36
	seen := map[view]bool{m.v: true}
	for i := 0; i < viewCount; i++ {
		mm, _ := m.Update(tea.KeyMsg{Type: tea.KeyTab})
		m = mm.(model)
		seen[m.v] = true
	}
	if len(seen) != viewCount {
		t.Fatalf("tab visited %d of %d views", len(seen), viewCount)
	}
	if m.v != vSkills {
		t.Fatalf("tab should wrap back to skills, got %v", m.v)
	}
}

func TestPreviewJSONShape(t *testing.T) {
	var p SessionPreview
	in := `{"agents":{"dsh":{"skills":[{"name":"a","root":"user:.dsh/skills","catalog":104,"body":1685}],"catalogTokens":18096,"bodyTokensIfAllLoaded":26448,"mcp":{"servers":[{"name":"x","tokens":12179,"tools":74}],"enabled":1,"tokens":12179,"measured":true}}}}`
	if err := json.Unmarshal([]byte(in), &p); err != nil {
		t.Fatalf("parse failed: %v", err)
	}
	a := p.Agents["dsh"]
	if len(a.Skills) != 1 || a.CatalogTokens != 18096 {
		t.Fatalf("unexpected preview: %+v", a)
	}
	if a.MCP == nil || a.MCP.Tokens != 12179 {
		t.Fatalf("mcp not parsed: %+v", a.MCP)
	}
}

func TestVersionsJSONShape(t *testing.T) {
	var v SkillVersions
	in := `{"checkedAt":1,"counts":{"current":2,"outdated":1},"items":{"a":{"status":"current","source":"x/y","pinned":"abc","head":"abc"},"b":{"status":"outdated","source":"x/z","pinned":"aaa","head":"bbb","note":"moved"}}}`
	if err := json.Unmarshal([]byte(in), &v); err != nil {
		t.Fatalf("parse failed: %v", err)
	}
	if len(v.Items) != 2 || v.Counts["outdated"] != 1 {
		t.Fatalf("unexpected versions: %+v", v)
	}
	if v.Items["b"].Source == nil || *v.Items["b"].Source != "x/z" {
		t.Fatalf("source not parsed: %+v", v.Items["b"])
	}
}

func TestVersionBodyListsOutdatedFirst(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 36
	m.v = vVersions
	m.versions = SkillVersions{
		Counts: map[string]int{"current": 1, "outdated": 1},
		Items: map[string]SkillSource{
			"aaa-current":  {Status: "current"},
			"zzz-outdated": {Status: "outdated"},
		},
	}
	out := m.View()
	if i, j := strings.Index(out, "zzz-outdated"), strings.Index(out, "aaa-current"); i < 0 || j < 0 || i > j {
		t.Fatalf("outdated should sort first: outdated@%d current@%d", i, j)
	}
}

func TestScopeFilterNarrowsRows(t *testing.T) {
	m := sample()
	m.skills = []Skill{
		{Name: "on-global", Scope: "global", Loaded: true},
		{Name: "on-project", Scope: "project", Loaded: true},
		{Name: "idle", Scope: "off", Loaded: false},
	}
	m.scope = "loaded"
	if got := m.visible(); len(got) != 2 {
		t.Fatalf("loaded should keep 2 rows, got %d", len(got))
	}
	m.scope = "off"
	if got := m.visible(); len(got) != 1 || got[0].Name != "idle" {
		t.Fatalf("off should keep only idle, got %+v", got)
	}
	m.scope = "global"
	if got := m.visible(); len(got) != 1 || got[0].Name != "on-global" {
		t.Fatalf("global should keep one row, got %+v", got)
	}
}

func TestCycleScopeReachesEveryFilter(t *testing.T) {
	m := sample()
	seen := map[string]bool{}
	for i := 0; i < len(scopeFilters); i++ {
		m.cycleScope()
		seen[m.scope] = true
	}
	if len(seen) != len(scopeFilters) {
		t.Fatalf("cycle visited %d of %d filters: %v", len(seen), len(scopeFilters), seen)
	}
	if m.scope != "" {
		t.Fatalf("cycle should return to no filter, got %q", m.scope)
	}
}

func TestAgentsViewListsInstalledOnly(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 36
	m.v = vAgents
	m.agents = AgentList{
		Agents: []AgentRow{
			{Name: "DSH", Manager: "mise", Skills: 13, MCP: 2, Version: "0.2.1"},
			{Name: "Claude Code", Manager: "local", Skills: 16},
		},
		Total: 2,
	}
	out := m.View()
	for _, want := range []string{"DSH", "Claude Code", "mise", "installed agents"} {
		if !strings.Contains(out, want) {
			t.Fatalf("agents view missing %q", want)
		}
	}
}

func TestScopeIconsMarkLoadedVersusIdle(t *testing.T) {
	for scope, want := range map[string]string{
		"both": "◉", "global": "●", "project": "○", "off": "·", "pool": "◇",
	} {
		if got := scopeIcon(scope); got != want {
			t.Fatalf("scopeIcon(%q) = %q, want %q", scope, got, want)
		}
	}
	if scopeIcon("broken") != "✕" {
		t.Fatalf("broken needs the cross icon")
	}
}

func TestAgentsOpenConfigDir(t *testing.T) {
	var opened []string
	origOpen, origCopy := openPath, copyPath
	defer func() { openPath, copyPath = origOpen, origCopy }()
	openPath = func(dir string) error { opened = append(opened, dir); return nil }
	copyPath = func(s string) error { return nil }

	m := sample()
	m.width, m.height = 126, 36
	m.v = vAgents
	m.agents = AgentList{Agents: []AgentRow{
		{Name: "DSH", Home: "/tmp/dsh-home", SkillRoots: []string{"/tmp/dsh-home/skills"}},
		{Name: "Bare", Home: ""},
	}}

	mm, _ := m.Update(key("o"))
	if len(opened) != 1 || opened[0] != "/tmp/dsh-home" {
		t.Fatalf("o should open the config dir, got %v", opened)
	}
	if mm.(model).msg == "" {
		t.Fatalf("opening should report what happened")
	}

	// O opens the first skill root, not the config dir
	opened = nil
	mm, _ = mm.(model).Update(key("O"))
	if len(opened) != 1 || opened[0] != "/tmp/dsh-home/skills" {
		t.Fatalf("O should open the skill dir, got %v", opened)
	}

	// An agent without a config dir must say so instead of opening nothing
	mm, _ = mm.(model).Update(key("j"))
	opened = nil
	mm, _ = mm.(model).Update(key("o"))
	if len(opened) != 0 {
		t.Fatalf("agent with no home should not open anything, got %v", opened)
	}
	if !strings.Contains(mm.(model).msg, "no config directory") {
		t.Fatalf("expected a clear message, got %q", mm.(model).msg)
	}
}

func TestAgentsCopyPath(t *testing.T) {
	var copied string
	origCopy := copyPath
	defer func() { copyPath = origCopy }()
	copyPath = func(s string) error { copied = s; return nil }

	m := sample()
	m.width, m.height = 126, 36
	m.v = vAgents
	m.agents = AgentList{Agents: []AgentRow{{Name: "DSH", Home: "/tmp/dsh-home"}}}
	mm, _ := m.Update(key("c"))
	if copied != "/tmp/dsh-home" {
		t.Fatalf("c should copy the config dir, got %q", copied)
	}
	if !strings.Contains(mm.(model).msg, "copied") {
		t.Fatalf("copy should report, got %q", mm.(model).msg)
	}
}

func TestAgentsOpenFailureSurfacesError(t *testing.T) {
	origOpen := openPath
	defer func() { openPath = origOpen }()
	openPath = func(string) error { return errNotOpenable }

	m := sample()
	m.v = vAgents
	m.agents = AgentList{Agents: []AgentRow{{Name: "DSH", Home: "/tmp/dsh-home"}}}
	mm, _ := m.Update(key("o"))
	if mm.(model).err == nil {
		t.Fatalf("a failed open must surface as an error")
	}
}

var errNotOpenable = &testError{}

type testError struct{}

func (e *testError) Error() string { return "cannot open" }

func TestScopePillsShareWidth(t *testing.T) {
	// A narrower pill shifts every following column. Padding must equalize them.
	for _, label := range []string{"ON both", "ON global", "ON proj", "OFF", "BROKEN"} {
		if w := lipgloss.Width(rowPillFixed(label, cMint, cMintBg, cCanvas, true, 11)); w != 11 {
			t.Fatalf("%q pill width = %d, want 11", label, w)
		}
	}
}

func TestSkillRowsAlignOnCost(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 36
	m.skills = []Skill{
		{Name: "alpha", Scope: "global", Loaded: true, CatalogTokens: 104},
		{Name: "beta", Scope: "off", CatalogTokens: 25},
		{Name: "gamma-longer-name", Scope: "both", Loaded: true, CatalogTokens: 1200},
	}
	out := m.View()
	var costEnd []int
	for _, line := range strings.Split(out, "\n") {
		for _, name := range []string{"alpha", "beta", "gamma-longer-name"} {
			if strings.Contains(line, name) && strings.Contains(line, "│") {
				costEnd = append(costEnd, lipgloss.Width(line))
			}
		}
	}
	if len(costEnd) < 3 {
		t.Fatalf("expected three rows, got %d", len(costEnd))
	}
	for i := 1; i < len(costEnd); i++ {
		if costEnd[i] != costEnd[0] {
			t.Fatalf("rows have different widths: %v", costEnd)
		}
	}
}

func TestLayoutNeverExceedsRequestedWidth(t *testing.T) {
	m := sample()
	m.skills = []Skill{
		{Name: "alpha", Scope: "global", Loaded: true, CatalogTokens: 104},
		{Name: "beta", Scope: "off", CatalogTokens: 25},
		{Name: "gamma-longer-name", Scope: "project", Loaded: true, CatalogTokens: 60},
	}
	for _, w := range []int{50, 70, 84, 100, 126, 160} {
		for _, height := range []int{20, 34, 50} {
			m.width, m.height = w, height
			out := m.View()
			for i, line := range strings.Split(out, "\n") {
				if lw := lipgloss.Width(line); lw > w {
					t.Fatalf("%dx%d line %d is %d cols: %q", w, height, i, lw, line)
				}
			}
			if got := len(strings.Split(out, "\n")); got > height {
				t.Fatalf("%dx%d rendered %d lines", w, height, got)
			}
		}
	}
}

func TestWorkspaceRailLayout(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	out := m.View()
	lines := strings.Split(out, "\n")

	var top int
	for i, l := range lines {
		if strings.Contains(l, "workspace") && strings.Contains(l, "skills") && strings.Contains(l, "overview") {
			top = i
			break
		}
	}
	if top == 0 {
		t.Fatalf("workspace, skills and overview must share the first panel row")
	}
	// The rail starts at the left edge; the list starts after it.
	if !strings.HasPrefix(lines[top], "╭─ ○ workspace") {
		t.Fatalf("rail should be leftmost, got %q", lines[top])
	}

	var insp int
	for i, l := range lines {
		if strings.Contains(l, "inspector") {
			insp = i
		}
	}
	if insp <= top {
		t.Fatalf("inspector must sit below the list, got row %d vs %d", insp, top)
	}
	// Inspector begins under the skills column, after the rail gutter.
	if !strings.Contains(lines[insp], "│ ╭─ ○ inspector") {
		t.Fatalf("inspector should start under the list column, got %q", lines[insp][:40])
	}
	// Rail and right column bottoms land on the same row.
	last := lines[len(lines)-2]
	if !strings.Contains(last, "╰") || !strings.Contains(last, "┴") && !strings.Contains(last, "─╯") {
		t.Fatalf("unexpected last panel row: %q", last)
	}
	if n := strings.Count(last, "╰"); n < 2 {
		t.Fatalf("rail and right column should close on the same row, got %q", last)
	}
}

func TestTreeGroupsSkillsByCollection(t *testing.T) {
	m := sample()
	m.group = groupCollection
	m.skills = []Skill{
		{Name: "a", Scope: "global", Owner: "rewrite-rs/skills"},
		{Name: "b", Scope: "global", Owner: "addyosmani/agent-skills"},
		{Name: "c", Scope: "global", Owner: "addyosmani/agent-skills"},
		{Name: "d", Scope: "off", Owner: "local (hand-written)"},
	}
	rows := m.skillRows()
	var groups []string
	children := map[string]int{}
	var current string
	for _, r := range rows {
		if r.kind == 1 {
			current = r.group
			groups = append(groups, r.group)
			continue
		}
		if r.kind == 2 {
			children[current]++
		}
	}
	if len(groups) != 3 {
		t.Fatalf("want 3 collections, got %v", groups)
	}
	if groups[0] != "owner:addyosmani/agent-skills" || groups[1] != "owner:rewrite-rs/skills" ||
		groups[2] != "owner:local (hand-written)" {
		t.Fatalf("groups should sort by owner with local last: %v", groups)
	}
	if children["owner:addyosmani/agent-skills"] != 2 {
		t.Fatalf("collection should hold both of its skills, got %d", children["owner:addyosmani/agent-skills"])
	}
	// Every group is followed by its own children only, with no scope nesting.
	var order []string
	for _, r := range rows {
		if r.isGroup {
			order = append(order, strings.TrimPrefix(r.group, "owner:"))
		} else {
			order = append(order, "  "+r.skill.Name)
		}
	}
	want := []string{"addyosmani/agent-skills", "  b", "  c", "rewrite-rs/skills", "  a", "local (hand-written)", "  d"}
	if strings.Join(order, ",") != strings.Join(want, ",") {
		t.Fatalf("tree order = %v, want %v", order, want)
	}
	// Every third-level row carries a connector; the last one in each collection
	// gets the corner.
	for _, r := range rows {
		if r.kind == 2 && !strings.Contains(r.indent, "─ ") {
			t.Fatalf("skill row has no connector: %q", r.indent)
		}
	}
}
func TestToggleGroupFoldsAndUnfolds(t *testing.T) {
	m := sample()
	m.group = groupCollection
	m.skills = []Skill{{Name: "a", Scope: "global", Owner: "mattpocock/skills"}}
	before := len(m.skillRows())
	m.cursor = 0 // the group header
	m.toggleGroup()
	after := len(m.skillRows())
	if after >= before {
		t.Fatalf("folding should hide children: %d -> %d", before, after)
	}
	if _, ok := m.cursorSkill(); ok {
		t.Fatalf("cursor on a group must not resolve to a skill")
	}
	m.toggleGroup()
	if len(m.skillRows()) != before {
		t.Fatalf("unfolding should restore the child")
	}
}

func TestFlatModeHasNoGroups(t *testing.T) {
	m := sample()
	m.group = groupFlat
	m.skills = []Skill{{Name: "a", Scope: "global", Owner: "mattpocock/skills"}}
	for _, r := range m.skillRows() {
		if r.isGroup {
			t.Fatalf("flat mode must not emit group rows")
		}
	}
}

func TestFlatListIsAlphabeticalAcrossScopes(t *testing.T) {
	m := sample()
	m.group = groupFlat
	m.skills = []Skill{
		{Name: "zeta", Scope: "global"},
		{Name: "alpha", Scope: "project"},
		{Name: "mike", Scope: "both"},
	}
	var names []string
	for _, r := range m.skillRows() {
		names = append(names, r.skill.Name)
	}
	want := []string{"alpha", "mike", "zeta"}
	if strings.Join(names, ",") != strings.Join(want, ",") {
		t.Fatalf("flat order = %v, want %v", names, want)
	}
	m.width, m.height = 126, 40
	out := m.View()
	for _, line := range []string{"global and project", "only in project", "link to library", "duplicate copies"} {
		if !strings.Contains(out, line) {
			t.Fatalf("flat legend is missing %q", line)
		}
	}
}

func TestTabStripHiddenWhenRailShows(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	wide := m.View()
	if strings.Contains(wide, "1 Skills") {
		t.Fatalf("wide layout should rely on the rail, not the tab strip")
	}
	if !strings.Contains(wide, "workspace") {
		t.Fatalf("wide layout should show the rail")
	}
	m.width = 90
	narrow := m.View()
	if !strings.Contains(narrow, "1 Skills") {
		t.Fatalf("narrow layout should show the tab strip")
	}
	if strings.Contains(narrow, "workspace") {
		t.Fatalf("narrow layout should drop the rail")
	}
}

func TestTreeUsesRoundedCorners(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	m.group = groupCollection
	m.skills = []Skill{
		{Name: "first", Scope: "global", Owner: "a/one"},
		{Name: "last", Scope: "global", Owner: "a/one"},
	}
	out := m.View()
	if !strings.Contains(out, "\u2570\u2500 last") {
		t.Fatalf("last child needs a rounded corner")
	}
	if !strings.Contains(out, "\u251c\u2500 first") {
		t.Fatalf("first child needs a branch")
	}
	if strings.Contains(out, "\u2514\u2500") {
		t.Fatalf("square corner must not appear in the tree")
	}
}

func TestTreePanelRendersOnGroupRow(t *testing.T) {
	m := sample()
	m.width, m.height = 140, 50
	m.repo = "/Users/x/project/franplus"
	m.group = groupScope
	m.treePanel = true
	m.skills = []Skill{
		{Name: "alpha", Scope: "project", Project: []string{".claude/skills"}, Links: map[string]string{".claude/skills": "dir"}},
		{Name: "beta", Scope: "off"},
	}
	out := m.View()
	if strings.Contains(out, "A group is selected") {
		t.Fatalf("tree panel must render even when the cursor rests on a group header:\n%s", out)
	}
	if !strings.Contains(out, ".claude/skills") || !strings.Contains(out, "source folder") {
		t.Fatalf("tree panel should show the project root and legend:\n%s", out)
	}
}

func TestGroupHeadersCarryNoIcon(t *testing.T) {
	// Icons moved to the name suffix, so a group header is plain text.
	m := sample()
	m.width, m.height = 126, 40
	m.group = groupScope
	m.skills = []Skill{{Name: "one", Scope: "global", Global: []string{".dsh/skills"}}}
	out := m.View()
	for _, line := range strings.Split(out, "\n") {
		if strings.Contains(line, "global") && !strings.Contains(line, "one") {
			if strings.Contains(line, "\u25c9") || strings.Contains(line, "\u25cb") {
				t.Fatalf("group header should be plain: %q", line)
			}
		}
	}
}

func TestDefaultGroupingIsScope(t *testing.T) {
	m := sample()
	m.group = groupScope
	m.skills = []Skill{
		{Name: "g1", Scope: "global"},
		{Name: "b1", Scope: "both"},
		{Name: "p1", Scope: "project"},
		{Name: "o1", Scope: "off"},
	}
	var groups []string
	for _, r := range m.skillRows() {
		if r.isGroup {
			groups = append(groups, r.group)
		}
	}
	if strings.Join(groups, ",") != "both,global,project,off" {
		t.Fatalf("scope groups = %v", groups)
	}
}

func TestGroupModeCycles(t *testing.T) {
	m := sample()
	m.group = groupScope
	seen := map[groupMode]bool{}
	for i := 0; i < 3; i++ {
		mm, _ := m.Update(key("t"))
		m = mm.(model)
		seen[m.group] = true
	}
	if len(seen) != 3 {
		t.Fatalf("t should reach all three modes, got %v", seen)
	}
	if m.group != groupScope {
		t.Fatalf("cycling should return to scope")
	}
}

func TestScopeCellIsFixedWidth(t *testing.T) {
	for _, scope := range []string{"both", "global", "project", "off", "pool", "broken"} {
		if w := lipgloss.Width(scopeCell(scope, cCanvas, 10)); w != 10 {
			t.Fatalf("%s cell = %d cols, want 10", scope, w)
		}
	}
}

func TestRowsCarryIconOnlyWhenItMeansSomething(t *testing.T) {
	m := sample()
	m.width, m.height = 150, 40
	m.group = groupScope
	m.skills = []Skill{
		{Name: "plain", Scope: "global", Global: []string{".dsh/skills"}, Links: map[string]string{".dsh/skills": "dir"}},
		{Name: "linked", Scope: "global", Global: []string{".claude/skills"}, Links: map[string]string{".claude/skills": "link"}},
		{Name: "shared", Scope: "both", Global: []string{".dsh/skills"}, Project: []string{".claude/skills"},
			Links: map[string]string{".dsh/skills": "dir", ".claude/skills": "link"}},
	}
	out := m.View()
	for _, line := range strings.Split(out, "\n") {
		if strings.Contains(line, "plain") && strings.Contains(line, "\u251c\u2500") {
			if !strings.Contains(line, "\u25cf") {
				t.Fatalf("a global row carries the scope pin: %q", line)
			}
		}
		if strings.Contains(line, "linked") {
			if !strings.Contains(line, "\u25cf") {
				t.Fatalf("a global row carries the scope pin, even when linked: %q", line)
			}
		}
		if strings.Contains(line, "shared") {
			if !strings.Contains(line, "\u25c9") {
				t.Fatalf("a both row needs the filled circle: %q", line)
			}
		}
	}
}

func TestBothGroupFoldsIntoProject(t *testing.T) {
	m := sample()
	m.repo = "/Users/x/project/franplus"
	m.group = groupScope
	m.skills = []Skill{
		{Name: "shared", Scope: "both", Global: []string{".dsh/skills"}, Project: []string{".claude/skills"}},
		{Name: "proj", Scope: "project", Project: []string{".claude/skills"}},
	}
	var groups []string
	for _, r := range m.skillRows() {
		if r.isGroup {
			groups = append(groups, r.group)
		}
	}
	if strings.Join(groups, ",") != "project" {
		t.Fatalf("both should fold into project, got %v", groups)
	}
}
func TestLinkedSkillUsesChainLogo(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	m.group = groupScope
	m.skills = []Skill{{Name: "linked", Scope: "global", Global: []string{".claude/skills"}, Links: map[string]string{".claude/skills": "link"}}}
	out := m.View()
	if !strings.Contains(out, "\u21aa") {
		t.Fatalf("a symlinked skill should show the chain logo")
	}
}

func TestRowShowsAgentTags(t *testing.T) {
	m := sample()
	m.width, m.height = 170, 40
	m.group = groupScope
	m.agents = AgentList{Agents: []AgentRow{
		{Name: "Claude Code", ProjectPath: ".claude/skills"},
	}}
	m.skills = []Skill{{Name: "tagged", Scope: "project", Project: []string{".claude/skills"},
		Links: map[string]string{".claude/skills": "link"}}}
	out := m.View()
	if !strings.Contains(out, "AGENTS") {
		t.Fatalf("tags column missing")
	}
	if !strings.Contains(out, "1 agent") {
		t.Fatalf("root tag missing: %q", out)
	}
}

func TestRailLegendSitsAtTheBottom(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	m.skills = []Skill{
		{Name: "a", Scope: "global"},
		{Name: "b", Scope: "both"},
		{Name: "c", Scope: "global"},
		{Name: "d", Scope: "off"},
	}
	out := m.View()
	var rail []string
	for _, l := range strings.Split(out, "\n") {
		if !strings.HasPrefix(l, "│") {
			continue
		}
		// The rail is the leftmost 22 columns of a three-column line.
		rail = append(rail, strings.TrimRight(l[:22], " │"))
	}
	if len(rail) < 6 {
		t.Fatalf("rail too short: %d rows", len(rail))
	}
	if !strings.Contains(rail[len(rail)-1], "GROUP") {
		t.Fatalf("last rail row should be the grouping line, got %q", rail[len(rail)-1])
	}
	if !strings.Contains(rail[len(rail)-2], "MCP") {
		t.Fatalf("MCP line should sit above GROUP, got %q", rail[len(rail)-2])
	}
	joined := strings.Join(rail, "\n")
	if !strings.Contains(joined, "SCOPE") {
		t.Fatalf("legend header missing")
	}
	if !strings.Contains(joined, "both") || !strings.Contains(joined, "off") {
		t.Fatalf("legend should name the scopes")
	}
}

func TestOverviewSwitchesMode(t *testing.T) {
	m := sample()
	if m.overview != overviewBudget {
		t.Fatalf("default should be budget")
	}
	mm, _ := m.Update(key("o"))
	m = mm.(model)
	if m.overview != overviewTree {
		t.Fatalf("o should switch to tree")
	}
	if !strings.Contains(m.msg, "tree") {
		t.Fatalf("switch should be reported, got %q", m.msg)
	}
	mm, _ = m.Update(key("o"))
	m = mm.(model)
	if m.overview != overviewConnect {
		t.Fatalf("second o should reach connect")
	}
	mm, _ = m.Update(key("o"))
	if mm.(model).overview != overviewBudget {
		t.Fatalf("o should cycle back to budget")
	}
}

func TestRailWidthKeys(t *testing.T) {
	m := sample()
	m.width = 126
	base := m.widthOfRail()
	mm, _ := m.Update(key("]"))
	m = mm.(model)
	if m.widthOfRail() != base+2 {
		t.Fatalf("] should widen by 2: %d -> %d", base, m.widthOfRail())
	}
	mm, _ = m.Update(key("["))
	m = mm.(model)
	if m.widthOfRail() != base {
		t.Fatalf("[ should narrow by 2 back to %d, got %d", base, m.widthOfRail())
	}
	for i := 0; i < 20; i++ {
		mm, _ = m.Update(key("["))
		m = mm.(model)
	}
	if m.widthOfRail() != 24 {
		t.Fatalf("width should clamp at 24, got %d", m.widthOfRail())
	}
}

func TestOverviewConnectListsOnlyAttached(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	m.overview = overviewConnect
	m.mcp = []MCPRow{
		{Name: "on-server", Enabled: true},
		{Name: "off-server", Enabled: false},
	}
	m.skills = []Skill{
		{Name: "attached", Scope: "project", Project: []string{".claude/skills"}},
		{Name: "library-only", Scope: "off"},
	}
	// The panel body, not the whole frame: the list on the left still shows every
	// skill, only the overview is filtered.
	body := m.overviewBody(34, 20)
	if !strings.Contains(body, "MCP CONNECTED") || !strings.Contains(body, "ATTACHED HERE") {
		t.Fatalf("connect view needs both sections:\n%s", body)
	}
	if !strings.Contains(body, "on-server") {
		t.Fatalf("enabled server missing")
	}
	if strings.Contains(body, "off-server") {
		t.Fatalf("disabled server should not be listed")
	}
	if !strings.Contains(body, "attached") {
		t.Fatalf("repo skill missing")
	}
	if strings.Contains(body, "library-only") {
		t.Fatalf("library-only skill should not appear in connect view")
	}
}

func TestHumanCostSuffixes(t *testing.T) {
	cases := map[int]string{0: "0", 233: "233", 999: "999", 1000: "1.0k", 1533: "1.5k", 1_200_000: "1.2m"}
	for n, want := range cases {
		if got := humanCost(n); got != want {
			t.Fatalf("humanCost(%d) = %q, want %q", n, got, want)
		}
	}
}

func TestGroupHeaderCountsSkillsAndCost(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	m.group = groupScope
	m.skills = []Skill{
		{Name: "a", Scope: "global", CatalogTokens: 100},
		{Name: "b", Scope: "global", CatalogTokens: 1500},
	}
	out := m.View()
	if !strings.Contains(out, "2 skills (1.6k)") {
		t.Fatalf("parent should show count and total cost")
	}
}

func TestConnectCountsSkillsOnce(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	m.overview = overviewConnect
	// One skill linked into four roots, plus one project-only and one that is also global.
	m.skills = []Skill{
		{Name: "a", Scope: "project", Project: []string{".agents/skills", ".claude/skills", ".devin/skills", ".grok/skills"}},
		{Name: "b", Scope: "project", Project: []string{".agents/skills"}},
		{Name: "c", Scope: "both", Project: []string{".claude/skills"}, Global: []string{".dsh/skills"}},
	}
	body := m.overviewBody(40, 24)
	if !strings.Contains(body, "ATTACHED HERE 3") {
		t.Fatalf("expected 3 unique skills, body:\n%s", body)
	}
	if !strings.Contains(body, "6 links") {
		t.Fatalf("expected 6 links, body:\n%s", body)
	}
	if !strings.Contains(body, "1 also global") {
		t.Fatalf("expected one shared skill, body:\n%s", body)
	}
}

func TestScopeFilterTitleShowsAttachedTotal(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	m.scope = "project"
	m.skills = []Skill{
		{Name: "only-project", Scope: "project", Project: []string{".agents/skills"}},
		{Name: "shared", Scope: "both", Project: []string{".claude/skills"}, Global: []string{".dsh/skills"}},
		{Name: "off-skill", Scope: "off"},
	}
	out := m.View()
	if !strings.Contains(out, "scope project · 1 shown of 2 attached") {
		t.Fatalf("title should explain the filter, got:\n%s", out[:400])
	}
}

func TestAgentTagNamesServingAgents(t *testing.T) {
	agents := []AgentRow{
		{Name: "Claude Code", ProjectPath: ".claude/skills"},
		{Name: "Devin for Terminal", ProjectPath: ".devin/skills"},
		{Name: "Amp", ProjectPath: ".agents/skills"},
		{Name: "Cline", ProjectPath: ".agents/skills"},
	}
	if got := agentTag(agents, ".claude/skills"); got != "(Claude)" {
		t.Fatalf("single agent tag = %q", got)
	}
	if got := agentTag(agents, ".agents/skills"); got != "(Amp, Cline)" {
		t.Fatalf("shared root tag = %q", got)
	}
	if got := agentTag(agents, ".grok/skills"); got != "" {
		t.Fatalf("unknown root should stay untagged, got %q", got)
	}
}

func TestConnectRootsNameTheirAgents(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	m.overview = overviewConnect
	m.agents = AgentList{Agents: []AgentRow{
		{Name: "Claude Code", ProjectPath: ".claude/skills"},
		{Name: "Devin for Terminal", ProjectPath: ".devin/skills"},
	}}
	m.skills = []Skill{{Name: "a", Scope: "project", Project: []string{".claude/skills"}}}
	body := m.overviewBody(40, 24)
	if !strings.Contains(body, "(Claude)") {
		t.Fatalf("root should name Claude Code, body:\n%s", body)
	}
}

func TestAgentFilterUsesThatAgentsRoots(t *testing.T) {
	m := sample()
	m.agents = AgentList{Agents: []AgentRow{
		{Key: "claude", Name: "Claude Code", GlobalPath: ".claude/skills", ProjectPath: ".claude/skills"},
		{Key: "codex", Name: "Codex", GlobalPath: ".codex/skills", ProjectPath: ".agents/skills"},
	}}
	m.skills = []Skill{
		{Name: "claude-only", Scope: "global", Global: []string{".claude/skills"}},
		{Name: "codex-only", Scope: "global", Global: []string{".codex/skills"}},
		{Name: "shared", Scope: "project", Project: []string{".agents/skills"}},
		{Name: "unrelated", Scope: "global", Global: []string{".dsh/skills"}},
	}
	m.agent = "claude"
	if got := m.visible(); len(got) != 1 || got[0].Name != "claude-only" {
		t.Fatalf("claude should see only its own root, got %+v", got)
	}
	m.agent = "codex"
	if got := m.visible(); len(got) != 2 {
		t.Fatalf("codex reads .codex/skills and .agents/skills, got %+v", got)
	}
	m.agent = ""
	if got := m.visible(); len(got) != 4 {
		t.Fatalf("clearing the filter should show everything, got %d", len(got))
	}
}

func TestAgentFilterUnknownAgentShowsNothing(t *testing.T) {
	m := sample()
	m.agent = "nope"
	if got := m.visible(); len(got) != 0 {
		t.Fatalf("unknown agent should match nothing, got %d", len(got))
	}
}

func TestAgentPanelSShowsThatAgentsSkills(t *testing.T) {
	m := sample()
	m.width, m.height = 126, 40
	m.v = vAgents
	m.agents = AgentList{Agents: []AgentRow{{Key: "claude", Name: "Claude Code", GlobalPath: ".claude/skills"}}}
	mm, _ := m.Update(tea.KeyMsg{Type: tea.KeyEnter})
	got := mm.(model)
	if got.v != vSkills {
		t.Fatalf("enter should switch to the skills list")
	}
	if got.agent != "claude" {
		t.Fatalf("filter not applied: %q", got.agent)
	}
	mm, _ = got.Update(tea.KeyMsg{Type: tea.KeyEsc})
	if mm.(model).agent != "" {
		t.Fatalf("esc should clear the agent filter")
	}
}

func TestFolderCountCountsDistinctAgentFolders(t *testing.T) {
	m := sample()
	s := Skill{
		Name:    "a",
		Project: []string{".agents/skills", ".claude/skills", ".grok/skills"},
		Global:  []string{".agents/skills", ".config/opencode/skills"},
	}
	if got := m.folderCount(s); got != 4 {
		t.Fatalf("folders = %d, want 4", got)
	}
	if folderLabel(1) != "1 agent" || folderLabel(4) != "4 agents" {
		t.Fatalf("labels wrong")
	}
}

func TestProjectHeaderIsAPath(t *testing.T) {
	m := sample()
	m.width, m.height = 150, 40
	m.repo = "/Users/x/project/franplus"
	m.group = groupScope
	m.skills = []Skill{
		{Name: "docs", Scope: "project", Project: []string{".agents/skills", ".claude/skills"},
			Links: map[string]string{".agents/skills": "dir", ".claude/skills": "link"}},
	}
	out := m.View()
	for _, line := range strings.Split(out, "\n") {
		if strings.Contains(line, "/project/") && strings.Contains(line, "○ project") {
			t.Fatalf("generic heading in the project header: %q", line)
		}
	}
	if !strings.Contains(out, "franplus/{agents, claude}/skills") {
		t.Fatalf("project path with agent folders missing:\n%s", out)
	}
	if strings.Contains(out, ".agents/skills, .claude/skills") {
		t.Fatalf("header should name agent folders, not full root paths:\n%s", out)
	}
}

func TestProjectRowsDropScopeLogo(t *testing.T) {
	m := sample()
	m.width, m.height = 150, 40
	m.repo = "/Users/x/project/franplus"
	m.group = groupScope
	m.skills = []Skill{
		{Name: "docs", Scope: "project", Project: []string{".claude/skills"},
			Links: map[string]string{".claude/skills": "link"}},
	}
	out := m.View()
	if strings.Contains(out, "○ ├─") || strings.Contains(out, "○ ╰─") {
		t.Fatalf("project rows should not repeat the scope logo")
	}
}

func TestInspectorShowsActiveInAndStoredIn(t *testing.T) {
	m := sample()
	m.group = groupFlat
	m.repo = "/Users/x/project/franplus"
	m.skills = []Skill{
		{Name: "docs", Scope: "project", Project: []string{".claude/skills", ".grok/skills"},
			Links: map[string]string{".claude/skills": "link", ".grok/skills": "dir"}},
	}
	m.cursor = 0
	body := m.inspector(60, 12)
	if !strings.Contains(body, "active in · 2 of 2") {
		t.Fatalf("active-in header missing:\n%s", body)
	}
	if !strings.Contains(body, "stored in") {
		t.Fatalf("stored-in line missing:\n%s", body)
	}
	if strings.Contains(body, "link project") || strings.Contains(body, "dir project") {
		t.Fatalf("agent rows should not carry dir or link tags:\n%s", body)
	}
	if !strings.Contains(body, "+ Add another agent") {
		t.Fatalf("add agent control missing:\n%s", body)
	}
}

func TestCollectionNestsScopes(t *testing.T) {
	m := sample()
	m.group = groupCollection
	m.skills = []Skill{
		{Name: "a", Scope: "project", Owner: "aws/skills"},
		{Name: "b", Scope: "global", Owner: "aws/skills"},
		{Name: "c", Scope: "off", Owner: "aws/skills"},
	}
	rows := m.skillRows()
	var seq []string
	for _, r := range rows {
		if r.isGroup {
			seq = append(seq, "H:"+r.group)
		} else {
			seq = append(seq, "S:"+r.skill.Name)
		}
	}
	want := "H:owner:aws/skills,S:a,S:b,S:c"
	if strings.Join(seq, ",") != want {
		t.Fatalf("tree = %v", seq)
	}
	// Collection is top level only: one owner header, its skills alphabetically.
	for _, r := range rows {
		if r.isGroup {
			continue
		}
		if !strings.HasSuffix(r.indent, "─ ") {
			t.Fatalf("skill indent = %q", r.indent)
		}
	}
}

func TestFavoriteFilterShowsOnlyStars(t *testing.T) {
	m := sample()
	m.skills = []Skill{
		{Name: "starred", Scope: "global", Global: []string{".dsh/skills"}, Favorite: true},
		{Name: "plain", Scope: "global", Global: []string{".dsh/skills"}},
	}
	m.favorite = true
	if got := m.visible(); len(got) != 1 || got[0].Name != "starred" {
		t.Fatalf("favorite filter = %+v", got)
	}
}

func TestTagFilterMatchesOneTag(t *testing.T) {
	m := sample()
	m.skills = []Skill{
		{Name: "a", Scope: "global", Global: []string{".dsh/skills"}, Tags: []string{"review", "rust"}},
		{Name: "b", Scope: "global", Global: []string{".dsh/skills"}, Tags: []string{"ui"}},
	}
	m.tagFilter = "review"
	if got := m.visible(); len(got) != 1 || got[0].Name != "a" {
		t.Fatalf("tag filter = %+v", got)
	}
}

func TestFavoriteRowShowsStar(t *testing.T) {
	m := sample()
	m.width, m.height = 140, 40
	m.group = groupScope
	m.skills = []Skill{{Name: "starred", Scope: "global", Global: []string{".dsh/skills"}, Favorite: true}}
	out := m.View()
	if !strings.Contains(out, "\u2605") {
		t.Fatalf("favorite row should show a star:\n%s", out)
	}
}

func TestEngineCandidatesPreferInstalledEngine(t *testing.T) {
	got := engineCandidates("/opt/homebrew/bin", "/Users/x")
	want := []string{
		"/opt/homebrew/bin/engine/skill_manager.py",
		"/opt/homebrew/engine/skill_manager.py",
		"/opt/homebrew/libexec/skill_manager.py",
		"/opt/homebrew/share/skilldeck/skill_manager.py",
		"/Users/x/.agents/library/skills/skill-manager-engine/skill_manager.py",
		"/Users/x/.local/share/skilldeck/skill_manager.py",
	}
	if len(got) != len(want) {
		t.Fatalf("candidates = %v", got)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("position %d = %q, want %q", i, got[i], want[i])
		}
	}
}

func TestEngineCandidatesWithoutBinary(t *testing.T) {
	got := engineCandidates("", "/Users/x")
	if len(got) != 2 || !strings.Contains(got[0], ".agents/library") {
		t.Fatalf("candidates = %v", got)
	}
}
