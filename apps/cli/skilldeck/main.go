// skilldeck: Bubble Tea front end over the Python engine.
// The engine owns every state change; this program only reads and dispatches.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strconv"
	"strings"

	"github.com/charmbracelet/bubbles/textinput"
	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
	"github.com/muesli/termenv"
)

type Skill struct {
	Name          string            `json:"name"`
	Scope         string            `json:"scope"`
	Loaded        bool              `json:"loaded"`
	Global        []string          `json:"global"`
	Project       []string          `json:"project"`
	Owners        []string          `json:"owners"`
	Owner         string            `json:"owner"`
	Links         map[string]string `json:"links"`
	Source        string            `json:"source"`
	Bytes         int               `json:"bytes"`
	Whitelisted   bool              `json:"whitelisted"`
	Favorite      bool              `json:"favorite"`
	Tags          []string          `json:"tags"`
	CatalogTokens int               `json:"catalogTokens,omitempty"`
}

// AgentRow is one installed agent and what it loads right now.
type AgentRow struct {
	Key         string   `json:"key"`
	Name        string   `json:"name"`
	Binary      string   `json:"binary"`
	Manager     string   `json:"manager"`
	Version     string   `json:"version"`
	Home        string   `json:"home"`
	SkillRoots  []string `json:"skillRoots"`
	GlobalPath  string   `json:"globalPath"`
	ProjectPath string   `json:"projectPath"`
	Skills      int      `json:"skills"`
	MCP         int      `json:"mcp"`
}

type AgentList struct {
	Agents []AgentRow `json:"agents"`
	Total  int        `json:"total"`
}

// Whitelist is the always-on set, immune to profile switches.
type Whitelist struct {
	Skills []string `json:"skills"`
	MCP    []string `json:"mcp"`
}

type Profile struct {
	Name        string   `json:"name"`
	Description string   `json:"description"`
	Global      []string `json:"global"`
	Project     []string `json:"project"`
	MCP         []string `json:"mcp"`
	Active      bool     `json:"-"`
}

type MCPRow struct {
	ID          string `json:"id"`
	Name        string `json:"name"`
	Agent       string `json:"agent"`
	AgentName   string `json:"agentName"`
	Writable    bool   `json:"writable"`
	ConfigLabel string `json:"configLabel"`
	Enabled     bool   `json:"enabled"`
	Tools       *int   `json:"tools"`
	Tokens      *int64 `json:"tokens"`
}

// mcpServerKey is the id callers use to address a row; DSH ids are the bare name.
func mcpServerKey(r MCPRow) string {
	if r.ID != "" {
		return r.ID
	}
	return r.Name
}

// isDSHMCP keeps older engine responses (no agent field) on the DSH path.
func isDSHMCP(r MCPRow) bool { return r.Agent == "" || r.Agent == "dsh" }

func canToggleMCP(r MCPRow) bool { return r.Writable || r.Agent == "" }

type Usage struct {
	Window string         `json:"window"`
	Counts map[string]int `json:"counts"`
}

type view int

const (
	vSkills view = iota
	vProfiles
	vMCP
	vUsage
	vSession
	vVersions
	vAgents
	vHelp
)

// viewCount keeps tab/shift+tab cycling correct when a view is added.
const viewCount = int(vHelp) + 1

// SessionPreview is what an agent sends when a chat starts, per agent.
type SessionPreview struct {
	Agents map[string]PreviewAgent `json:"agents"`
	Note   string                  `json:"note"`
}

type PreviewAgent struct {
	Skills                []PreviewSkill `json:"skills"`
	CatalogTokens         int            `json:"catalogTokens"`
	BodyTokensIfAllLoaded int            `json:"bodyTokensIfAllLoaded"`
	MCP                   *PreviewMCP    `json:"mcp,omitempty"`
}

type PreviewSkill struct {
	Name        string `json:"name"`
	Root        string `json:"root"`
	Catalog     int    `json:"catalog"`
	Body        int    `json:"body"`
	Description string `json:"description"`
}

type PreviewMCP struct {
	Servers  []PreviewServer `json:"servers"`
	Enabled  int             `json:"enabled"`
	Tokens   int             `json:"tokens"`
	Measured bool            `json:"measured"`
	Note     string          `json:"note"`
}

type PreviewServer struct {
	Name   string `json:"name"`
	Tokens int    `json:"tokens"`
	Tools  *int   `json:"tools"`
}

// SkillVersion is one library skill compared with the repo it came from.
type SkillVersions struct {
	CheckedAt int                    `json:"checkedAt"`
	Counts    map[string]int         `json:"counts"`
	Items     map[string]SkillSource `json:"items"`
}

type SkillSource struct {
	Status string  `json:"status"`
	Source *string `json:"source"`
	Pinned string  `json:"pinned"`
	Head   string  `json:"head"`
	Note   string  `json:"note"`
}

type focusArea int

const (
	fMain focusArea = iota
	fNav
)

type model struct {
	engine string
	repo   string
	v      view
	focus  focusArea

	skills    []Skill
	profiles  []Profile
	mcp       []MCPRow
	usage     Usage
	white     Whitelist
	preview   SessionPreview
	versions  SkillVersions
	agents    AgentList
	scope     string // "", "global", "project", "both", "off" */
	agent     string // agent key or name; shows only the roots that agent reads
	favorite  bool   // show only favorites
	tagFilter string // show only skills carrying this tag
	group     groupMode
	overview  overviewMode
	railW     int // 0 means default; ] and [ adjust it
	collapsed map[string]bool
	vcursor   int

	cursor int
	offset int
	search textinput.Model
	typing bool
	filter string

	// Link changes are staged like the Desktop inspector: nothing is written
	// until Sync. rootFocus walks the agent roots of the selected skill.
	staged     []pendingChange
	rootFocus  bool
	treePanel  bool
	rootCursor int

	activeProfile string
	confirm       string
	msg           string
	err           error
	width, height int
}

// pendingChange is one agent-root link the reader has staged but not synced.
type pendingChange struct {
	Name  string
	Root  string
	Scope string // "project" or "global"
	Link  bool   // desired state: true links, false unlinks
}

// openPath opens a directory in the OS file manager. Tests replace it.
var openPath = func(dir string) error {
	var cmd []string
	switch runtime.GOOS {
	case "darwin":
		cmd = []string{"open", dir}
	case "windows":
		cmd = []string{"explorer", dir}
	default:
		cmd = []string{"xdg-open", dir}
	}
	if err := exec.Command(cmd[0], cmd[1:]...).Start(); err != nil {
		return fmt.Errorf("cannot open %s: %w", dir, err)
	}
	return nil
}

// copyPath puts a path on the clipboard. Tests replace it.
var copyPath = func(path string) error {
	var tool string
	switch runtime.GOOS {
	case "darwin":
		tool = "pbcopy"
	case "windows":
		tool = "clip"
	default:
		tool = "wl-copy"
	}
	c := exec.Command(tool)
	c.Stdin = strings.NewReader(path)
	return c.Run()
}

func run(engine string, args ...string) (string, error) {
	cmd := exec.Command("python3", append([]string{engine}, args...)...)
	out, err := cmd.CombinedOutput()
	text := strings.TrimSpace(string(out))
	if err != nil {
		return text, fmt.Errorf("%s", text)
	}
	return text, nil
}

func (m *model) load(engine, repo string) {
	m.engine, m.repo = engine, repo
	m.reloadAll()
}

func (m *model) reloadAll() {
	m.reloadSkills()
	m.reloadProfiles()
	m.reloadMCP()
	m.reloadWhitelist()
	m.loadCachedUsage()
	m.reloadPreview()
	m.reloadVersions(false)
	m.reloadAgents()
}

// reloadAgents lists the coding agents actually installed on this machine.
func (m *model) reloadAgents() {
	out, err := run(m.engine, "agents", "--json", "--repo", m.repo)
	if err != nil {
		return
	}
	var a AgentList
	if err := json.Unmarshal([]byte(out), &a); err != nil {
		return
	}
	m.agents = a
}

// reloadPreview asks the engine what each agent would send at session start.
func (m *model) reloadPreview() {
	out, err := run(m.engine, "preview", "--repo", m.repo, "--json")
	if err != nil {
		return
	}
	var p SessionPreview
	if err := json.Unmarshal([]byte(out), &p); err != nil {
		return
	}
	m.preview = p
	m.applyCatalogCosts()
}

// applyCatalogCosts copies per-agent measured cost onto the skill rows so the
// list shows what a session actually pays instead of the file size.
func (m *model) applyCatalogCosts() {
	cost := map[string]int{}
	for _, a := range m.preview.Agents {
		for _, s := range a.Skills {
			if s.Catalog > 0 && (cost[s.Name] == 0 || s.Catalog < cost[s.Name]) {
				cost[s.Name] = s.Catalog
			}
		}
	}
	for i := range m.skills {
		if c, ok := cost[m.skills[i].Name]; ok {
			m.skills[i].CatalogTokens = c
		}
	}
}

// reloadVersions compares each library skill with the repo it came from. The
// engine caches results, so a warm call is instant; refresh forces a recheck.
func (m *model) reloadVersions(refresh bool) {
	args := []string{"versions", "--json"}
	if refresh {
		args = append(args, "--refresh")
	}
	out, err := run(m.engine, args...)
	if err != nil {
		return
	}
	var v SkillVersions
	if err := json.Unmarshal([]byte(out), &v); err != nil {
		return
	}
	m.versions = v
}

func (m *model) loadCachedUsage() {
	out, err := run(m.engine, "state", "--json")
	if err != nil {
		return
	}
	var st struct {
		Usage Usage `json:"usage"`
	}
	if err := json.Unmarshal([]byte(out), &st); err != nil {
		return
	}
	if len(st.Usage.Counts) > 0 {
		m.usage = st.Usage
	}
}

func (m *model) reloadSkills() {
	out, err := run(m.engine, "scan", "--json", "--managed", "--repo", m.repo)
	if err != nil {
		m.err = err
		return
	}
	var rows []Skill
	if err := json.Unmarshal([]byte(out), &rows); err != nil {
		m.err = err
		return
	}
	sort.Slice(rows, func(i, j int) bool { return rows[i].Name < rows[j].Name })
	m.skills = rows
	m.clamp()
}

func (m *model) reloadProfiles() {
	out, err := run(m.engine, "profiles", "--json")
	if err != nil {
		return
	}
	var byName map[string]Profile
	if err := json.Unmarshal([]byte(out), &byName); err != nil {
		return
	}
	names := make([]string, 0, len(byName))
	for n := range byName {
		names = append(names, n)
	}
	sort.Strings(names)
	m.profiles = m.profiles[:0]
	for _, n := range names {
		p := byName[n]
		p.Name = n
		m.profiles = append(m.profiles, p)
	}
	if st, err := run(m.engine, "state"); err == nil {
		for _, line := range strings.Split(st, "\n") {
			if strings.HasPrefix(line, "active profile: ") {
				m.activeProfile = strings.TrimSpace(strings.TrimPrefix(line, "active profile: "))
			}
		}
	}
	for i := range m.profiles {
		m.profiles[i].Active = m.profiles[i].Name == m.activeProfile
	}
}

func (m *model) reloadWhitelist() {
	out, err := run(m.engine, "whitelist", "list", "--json")
	if err != nil {
		return
	}
	var w Whitelist
	if err := json.Unmarshal([]byte(out), &w); err != nil {
		return
	}
	m.white = w
}

func (m *model) reloadMCP() {
	out, err := run(m.engine, "mcp", "list", "--json")
	if err != nil {
		return
	}
	var rows []MCPRow
	if err := json.Unmarshal([]byte(out), &rows); err != nil {
		return
	}
	m.mcp = rows
}

func (m *model) loadUsage() {
	out, err := run(m.engine, "usage", "--since", "30", "--json")
	if err != nil {
		m.err = err
		return
	}
	var u Usage
	if err := json.Unmarshal([]byte(out), &u); err != nil {
		m.err = err
		return
	}
	m.usage = u
}

// visible applies the scope filter and then the text filter.
func (m *model) visible() []Skill {
	out := make([]Skill, 0, len(m.skills))
	globalRoot, projectRoot, known := m.agentRoots()
	filtering := m.agent != ""
	for _, s := range m.skills {
		if filtering && (!known || !rootMatch(s, globalRoot, projectRoot)) {
			continue
		}
		if m.favorite && !s.Favorite {
			continue
		}
		if m.tagFilter != "" && !hasTag(s, m.tagFilter) {
			continue
		}
		if m.scope == "" {
			if !scopeDefault(s.Scope) {
				continue
			}
		} else if !scopeMatches(s.Scope, m.scope) {
			continue
		}
		out = append(out, s)
	}
	sort.SliceStable(out, func(i, j int) bool {
		if a, b := m.scopeRank(out[i].Scope), m.scopeRank(out[j].Scope); a != b {
			return a < b
		}
		return out[i].Name < out[j].Name
	})
	if m.filter == "" {
		return out
	}
	q := strings.ToLower(m.filter)
	kept := make([]Skill, 0, len(out))
	for _, s := range out {
		if strings.Contains(strings.ToLower(s.Name+" "+s.Scope), q) {
			kept = append(kept, s)
		}
	}
	return kept
}

// groupMode picks how the skills list is grouped.
type groupMode int

const (
	groupScope      groupMode = iota // by load scope: both, global, project, off, pool
	groupCollection                  // by the repo the skill came from
	groupFlat                        // no groups
)

func (g groupMode) String() string {
	switch g {
	case groupScope:
		return "scope"
	case groupCollection:
		return "collection"
	}
	return "flat"
}

// overviewMode picks what the right panel shows.
type overviewMode int

const (
	overviewBudget  overviewMode = iota // prompt cost and activity
	overviewTree                        // skill tree, 1:1 with the visible list
	overviewConnect                     // MCP servers plus this repo's skills
)

func (o overviewMode) String() string {
	switch o {
	case overviewTree:
		return "tree"
	case overviewConnect:
		return "connect"
	}
	return "budget"
}

// treeRow is either a collection header or a skill. The list renders these in order.
type treeRow struct {
	indent    string // box-drawing prefix, styled at render time
	kind      int    // 0 scope header, 1 collection header, 2 skill
	group     string
	isGroup   bool
	count     int
	collapsed bool
	skill     Skill
}

// skillRows builds the grouped list.
//
// flat       one row per skill, alphabetical
// scope      a scope header, then its skills; both folds into project
// collection one header per source owner, no nested scope sections
func (m model) skillRows() []treeRow {
	rows := m.visible()
	if m.group == groupFlat {
		sort.Slice(rows, func(i, j int) bool { return rows[i].Name < rows[j].Name })
		out := make([]treeRow, 0, len(rows))
		for _, s := range rows {
			out = append(out, treeRow{skill: s, kind: 2})
		}
		return out
	}

	if m.group == groupCollection {
		return m.collectionRows(rows)
	}

	byScope := map[string][]Skill{}
	var scopes []string
	for _, s := range rows {
		g := scopeKey(m, s.Scope)
		if _, seen := byScope[g]; !seen {
			scopes = append(scopes, g)
		}
		byScope[g] = append(byScope[g], s)
	}
	sort.Slice(scopes, func(i, j int) bool {
		if a, b := m.scopeRank(scopes[i]), m.scopeRank(scopes[j]); a != b {
			return a < b
		}
		return scopes[i] < scopes[j]
	})

	out := make([]treeRow, 0, len(rows)+len(scopes))
	for _, scope := range scopes {
		kids := byScope[scope]
		sort.Slice(kids, func(i, j int) bool { return kids[i].Name < kids[j].Name })
		out = append(out, treeRow{kind: 0, isGroup: true, group: scope, count: len(kids), collapsed: m.collapsed[scope]})
		if m.collapsed[scope] {
			continue
		}
		for i, s := range kids {
			out = append(out, treeRow{kind: 2, indent: subConn(i == len(kids)-1), skill: s, group: scope})
		}
	}
	return out
}

// collectionRows groups by the source the skill came from, with the original
// capitalization kept. local (hand-written) sorts last, like the Desktop list.
func (m model) collectionRows(rows []Skill) []treeRow {
	byOwner := map[string][]Skill{}
	var owners []string
	for _, s := range rows {
		owner := s.Owner
		if owner == "" {
			owner = "local (hand-written)"
		}
		if _, seen := byOwner[owner]; !seen {
			owners = append(owners, owner)
		}
		byOwner[owner] = append(byOwner[owner], s)
	}
	sort.Slice(owners, func(i, j int) bool {
		ai := owners[i] == "local (hand-written)"
		bi := owners[j] == "local (hand-written)"
		if ai != bi {
			return !ai
		}
		return owners[i] < owners[j]
	})

	out := make([]treeRow, 0, len(rows)+len(owners))
	for _, owner := range owners {
		kids := byOwner[owner]
		sort.Slice(kids, func(i, j int) bool { return kids[i].Name < kids[j].Name })
		key := "owner:" + owner
		out = append(out, treeRow{kind: 1, isGroup: true, group: key, count: len(kids), collapsed: m.collapsed[key]})
		if m.collapsed[key] {
			continue
		}
		for i, s := range kids {
			out = append(out, treeRow{kind: 2, indent: subConn(i == len(kids)-1), skill: s, group: key})
		}
	}
	return out
}

// scopeKey maps a raw scope to the section it belongs to in this context.
func scopeKey(m model, scope string) string {
	if scope == "" {
		return "off"
	}
	if scope == "both" && m.repo != "" {
		return "project"
	}
	return scope
}

// subConn is the rounded connector for a child, branch above, corner at the end.
func subConn(last bool) string {
	if last {
		return "╰─ "
	}
	return "├─ "
}

// branch keeps the vertical guide under a group that is not the last one.
func branch(last bool) string {
	if last {
		return "   "
	}
	return "│  "
}

// cursorSkill returns the skill under the cursor and whether the cursor is on one.
func (m model) cursorSkill() (Skill, bool) {
	rows := m.skillRows()
	if m.cursor < 0 || m.cursor >= len(rows) || rows[m.cursor].isGroup {
		return Skill{}, false
	}
	return rows[m.cursor].skill, true
}

// toggleGroup folds or unfolds the group under the cursor.
func (m *model) toggleGroup() {
	rows := m.skillRows()
	if m.cursor < 0 || m.cursor >= len(rows) || !rows[m.cursor].isGroup {
		return
	}
	if m.collapsed == nil {
		m.collapsed = map[string]bool{}
	}
	g := rows[m.cursor].group
	m.collapsed[g] = !m.collapsed[g]
}

// storageKind answers how a skill exists in a root: a real directory copied in,
// or a symlink into the library. The list marks a link with a chain so the
// difference is visible instead of assumed.
func storageKind(s Skill) string {
	kind := ""
	for _, k := range s.Links {
		if k == "dir" {
			return "dir"
		}
		kind = k
	}
	return kind
}

// kindOf is the same vocabulary the Desktop list and tree use. A real project
// folder next to a global entry is duplicate data, not a second scope.
func kindOf(s Skill) string {
	projectDir, projectLink, hasGlobal := false, false, false
	for _, root := range s.Project {
		switch s.Links[root] {
		case "dir":
			projectDir = true
		case "link":
			projectLink = true
		}
	}
	for range s.Global {
		hasGlobal = true
		break
	}
	if projectDir && hasGlobal {
		return "dupe"
	}
	if projectDir {
		return "source"
	}
	if projectLink && hasGlobal {
		return "both"
	}
	if projectLink {
		return "link"
	}
	switch s.Scope {
	case "broken":
		return "broken"
	case "pool":
		return "pool"
	case "archived":
		return "archived"
	case "orphan":
		return "orphan"
	case "off":
		return "off"
	}
	if len(s.Global) > 0 {
		return "global"
	}
	return "none"
}

// panelScope is the agent-root family the inspector toggles. Inside a repo the
// project roots are the useful ones; elsewhere the global roots are.
func (m model) panelScope() string {
	if m.repo == "" || m.scope == "global" {
		return "global"
	}
	return "project"
}

// knownRoots lists every root for one scope, from installed agents and from the
// links the scan found. Sorted by the short name people use.
func (m model) knownRoots(scope string) []string {
	seen := map[string]bool{}
	var out []string
	add := func(root string) {
		if root == "" || seen[root] {
			return
		}
		seen[root] = true
		out = append(out, root)
	}
	if scope == "global" {
		for _, a := range m.agents.Agents {
			add(a.GlobalPath)
		}
	}
	for _, s := range m.skills {
		if scope == "global" {
			for _, root := range s.Global {
				add(root)
			}
		} else {
			for _, root := range s.Project {
				add(root)
			}
		}
	}
	sort.Slice(out, func(i, j int) bool { return rootTag(out[i]) < rootTag(out[j]) })
	return out
}

func (m model) pendingFor(name, root string) (pendingChange, bool) {
	for _, c := range m.staged {
		if c.Name == name && c.Root == root {
			return c, true
		}
	}
	return pendingChange{}, false
}

// linkedNow applies the staged change over what the scan reported, so the
// checkbox shows the state Sync would produce rather than the stale disk state.
func (m model) linkedNow(s Skill, root string) bool {
	if c, ok := m.pendingFor(s.Name, root); ok {
		return c.Link
	}
	return s.Links[root] != ""
}

// stageLink records the desired state and drops the entry when it matches disk.
func (m *model) stageLink(name, root, scope string, link bool, actual bool) {
	kept := m.staged[:0]
	for _, c := range m.staged {
		if c.Name == name && c.Root == root {
			continue
		}
		kept = append(kept, c)
	}
	m.staged = kept
	if link != actual {
		m.staged = append(m.staged, pendingChange{Name: name, Root: root, Scope: scope, Link: link})
	}
}

func (m *model) discardStaged() {
	m.staged = nil
	m.msg = "discarded staged changes"
}

// syncStaged is the only writer path for link changes: each staged root is sent
// to the engine, and a failed entry stays staged for a retry.
func (m *model) syncStaged() {
	if len(m.staged) == 0 {
		m.msg = "nothing staged"
		return
	}
	total := len(m.staged)
	var failed []pendingChange
	var last string
	for _, c := range m.staged {
		args := []string{"detach", c.Name, m.repo, "--root", c.Root, "--scope", c.Scope}
		if c.Link {
			args = []string{"attach", c.Name, m.repo, "--root", c.Root, "--scope", c.Scope}
		}
		if c.Scope == "global" {
			args[2] = "."
		}
		out, err := run(m.engine, args...)
		if err != nil {
			failed = append(failed, c)
			last = firstLine(out)
			continue
		}
		last = firstLine(out)
	}
	m.staged = failed
	m.err = nil
	m.reloadAll()
	if len(failed) > 0 {
		m.err = fmt.Errorf("%d change%s failed: %s", len(failed), plural(len(failed)), last)
		return
	}
	done := total - len(failed)
	m.msg = fmt.Sprintf("synced %d change%s", done, plural(done))
}

// rootTag shortens a skill root to the name a person would use: .claude/skills
// becomes .claude, .config/devin/skills becomes .devin.
func rootTag(root string) string {
	root = strings.TrimSuffix(root, "/")
	parts := strings.Split(root, "/")
	if len(parts) >= 2 && parts[len(parts)-1] == "skills" {
		parts = parts[:len(parts)-1]
	}
	if len(parts) > 1 && parts[0] == ".config" {
		// ~/.config/<tool>/skills: the tool is the name people use.
		return "." + parts[1]
	}
	// ~/.pi/agent/skills, ~/.omp/agent/skills: the first component is the tool.
	return parts[0]
}

// rootAgents counts the installed agents that read a root, so a shared root is
// not confused with a dedicated one.
func (m model) rootAgents(root string) int {
	n := 0
	for _, a := range m.agents.Agents {
		if a.ProjectPath == root || a.GlobalPath == root {
			n++
		}
	}
	return n
}

// folderCount is how many different agent folders carry this skill. It counts
// folders, not agents: the shared .agents/skills root serves a dozen agents but
// is one folder.
func (m model) folderCount(s Skill) int {
	seen := map[string]bool{}
	for _, r := range s.Project {
		seen[r] = true
	}
	for _, r := range s.Global {
		seen[r] = true
	}
	return len(seen)
}

// folderLabel renders a count for the row: "4 agents".
func folderLabel(n int) string {
	if n == 1 {
		return "1 agent"
	}
	return fmt.Sprintf("%d agents", n)
}

// projectRoots lists the agent folders this repository carries, in panel order.
func (m model) projectRoots() []string {
	seen := map[string]bool{}
	var out []string
	for _, s := range m.skills {
		for _, r := range s.Project {
			if !seen[r] {
				seen[r] = true
				out = append(out, r)
			}
		}
	}
	sort.Slice(out, func(i, j int) bool { return rootTag(out[i]) < rootTag(out[j]) })
	return out
}

// projectRootsRaw is every project folder on disk, including folders whose
// skills are all off and agent roots with no skills yet.
func (m model) projectRootsRaw() []string {
	seen := map[string]bool{}
	var out []string
	add := func(root string) {
		if root == "" || seen[root] {
			return
		}
		seen[root] = true
		out = append(out, root)
	}
	for _, s := range m.skills {
		for _, r := range s.Project {
			add(r)
		}
	}
	sort.Slice(out, func(i, j int) bool { return rootTag(out[i]) < rootTag(out[j]) })
	return out
}

// projectPathLabel names the real folder set, the same string the Desktop
// page shows: ~/repo/{.agents, .claude}/skills.
func (m model) projectPathLabel() string {
	repo := m.repo
	if repo == "" {
		repo = "this repo"
	} else if home, err := os.UserHomeDir(); err == nil && strings.HasPrefix(repo, home+"/") {
		repo = "~/" + strings.TrimPrefix(repo, home+"/")
	}
	names := make([]string, 0, 4)
	for _, root := range m.projectRootsRaw() {
		names = append(names, strings.TrimPrefix(rootTag(root), "."))
	}
	if len(names) == 0 {
		return repo + "/{agents}/skills"
	}
	return repo + "/{" + strings.Join(names, ", ") + "}/skills"
}

// rootScope says whether a root lives in the library or in this repository.
func (m model) rootScope(root string) string {
	for _, r := range m.projectRootsRaw() {
		if r == root {
			return "project"
		}
	}
	return "global"
}

// shortPath folds the home directory into ~ for a panel that is one column wide.
func shortPath(path string) string {
	if home, err := os.UserHomeDir(); err == nil && strings.HasPrefix(path, home+"/") {
		return "~/" + strings.TrimPrefix(path, home+"/")
	}
	return path
}

// hasTag reports whether a skill carries a personal tag.
func hasTag(s Skill, tag string) bool {
	for _, t := range s.Tags {
		if t == tag {
			return true
		}
	}
	return false
}

// agentRoots resolves the selected agent filter into the two roots it reads.
func (m model) agentRoots() (global, project string, ok bool) {
	if m.agent == "" {
		return "", "", false
	}
	for _, a := range m.agents.Agents {
		if a.Key == m.agent || a.Name == m.agent {
			return a.GlobalPath, a.ProjectPath, true
		}
	}
	return "", "", false
}

// rootMatch is true when the skill is linked into a root this agent reads.
func rootMatch(s Skill, global, project string) bool {
	if global != "" {
		for _, r := range s.Global {
			if r == global {
				return true
			}
		}
	}
	if project != "" {
		for _, r := range s.Project {
			if r == project {
				return true
			}
		}
	}
	return false
}

// scopeRank orders rows by what matters in context: inside a repository the
// skills attached here come first, then the shared globals.
func (m model) scopeRank(scope string) int {
	if m.repo != "" {
		switch scope {
		case "both":
			return 0
		case "project":
			return 1
		case "global":
			return 2
		case "off":
			return 3
		case "pool", "archived":
			return 4
		case "orphan":
			return 5
		}
		return 6
	}
	return scopeRank(scope)
}

func scopeRank(scope string) int {
	switch scope {
	case "both":
		return 0
	case "global":
		return 1
	case "project":
		return 2
	case "off":
		return 3
	case "pool", "archived":
		return 4
	case "orphan":
		return 5
	}
	return 6
}

// scopeMatches keeps a skill visible for a scope filter. "loaded" groups every
// scope that puts the skill into a prompt, which is what people mean by active.
func scopeMatches(skill, want string) bool {
	switch want {
	case "loaded", "active":
		return skill == "global" || skill == "project" || skill == "both"
	case "off", "inactive":
		return skill == "off" || skill == "archived"
	}
	return skill == want
}

func (m *model) clamp() {
	n := len(m.visible())
	if m.cursor >= n {
		m.cursor = max(0, n-1)
	}
	if m.cursor < 0 {
		m.cursor = 0
	}
}

func (m model) Init() tea.Cmd { return nil }

func (m model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		m.width, m.height = msg.Width, msg.Height
		return m, nil
	case tea.KeyMsg:
		if m.typing {
			switch msg.String() {
			case "enter", "esc":
				m.typing = false
				m.search.Blur()
				m.filter = m.search.Value()
				m.cursor = 0
				return m, nil
			}
			var cmd tea.Cmd
			m.search, cmd = m.search.Update(msg)
			m.filter = m.search.Value()
			m.cursor = 0
			return m, cmd
		}
		if m.confirm != "" {
			switch msg.String() {
			case "y":
				m.apply(m.confirm)
			default:
				m.msg = "cancelled"
			}
			m.confirm = ""
			return m, nil
		}
		return m.handleKey(msg.String())
	}
	return m, nil
}

// scopeFilters is the cycle order for the f key. "loaded" is the question
// people actually ask: which skills are in my prompts right now.
var scopeFilters = []string{"", "loaded", "global", "project", "both", "off", "broken"}

// scopeDefault hides broken links from the unfiltered view: a stale symlink is
// noise until you ask for it.
func scopeDefault(scope string) bool {
	return scope != "broken" && scope != "orphan"
}

func (m *model) cycleScope() {
	for i, s := range scopeFilters {
		if s == m.scope {
			m.scope = scopeFilters[(i+1)%len(scopeFilters)]
			m.cursor = 0
			m.offset = 0
			return
		}
	}
	m.scope = ""
}

func (m *model) switchView(target view) {
	if m.v == target && target != vUsage {
		return
	}
	m.v = target
	m.cursor = 0
	m.offset = 0
	m.rootFocus = false
	if target == vUsage && len(m.usage.Counts) == 0 {
		m.loadUsage()
	}
}

func (m model) handleKey(key string) (tea.Model, tea.Cmd) {
	switch key {
	case "q", "ctrl+c":
		return m, tea.Quit
	case "/":
		m.focus = fMain
		m.v = vSkills
		m.typing = true
		m.search.Focus()
		return m, nil
	case "?":
		m.switchView(vHelp)
		return m, nil
	case "esc":
		if m.rootFocus {
			m.rootFocus = false
			return m, nil
		}
		m.focus = fMain
		m.filter = ""
		m.agent = ""
		m.search.SetValue("")
		m.switchView(vSkills)
		return m, nil
	case "tab":
		m.switchView(view((int(m.v) + 1) % viewCount))
		return m, nil
	case "shift+tab":
		m.switchView(view((int(m.v) + viewCount - 1) % viewCount))
		return m, nil
	case "1", "s":
		m.switchView(vSkills)
		return m, nil
	case "2", "p":
		m.switchView(vProfiles)
		return m, nil
	case "3", "m":
		m.switchView(vMCP)
		return m, nil
	case "4", "u":
		m.v = vUsage
		m.cursor = 0
		m.offset = 0
		m.loadUsage()
		return m, nil
	case "5", "e":
		m.switchView(vSession)
		return m, nil
	case "6", "v":
		m.switchView(vVersions)
		return m, nil
	case "7", "A":
		m.switchView(vAgents)
		return m, nil
	case "8":
		m.switchView(vHelp)
		return m, nil
	case "f":
		m.cycleScope()
		return m, nil
	case "o":
		if m.v == vAgents {
			// The Agents panel uses o to open the config directory.
			break
		}
		m.overview = (m.overview + 1) % 3
		m.msg = "overview: " + m.overview.String()
		return m, nil
	case "i":
		if m.v != vSkills {
			break
		}
		if _, ok := m.cursorSkill(); !ok {
			m.msg = "select a skill first"
			return m, nil
		}
		m.rootFocus = true
		m.rootCursor = 0
		return m, nil
	case "T":
		if m.v != vSkills {
			break
		}
		m.treePanel = !m.treePanel
		if m.treePanel {
			m.msg = "panel: skill tree"
		} else {
			m.msg = "panel: inspector"
		}
		return m, nil
	case "S":
		if m.v != vSkills {
			break
		}
		m.syncStaged()
		return m, nil
	case "D":
		if m.v != vSkills {
			break
		}
		m.discardStaged()
		return m, nil
	case "]":
		m.railW = min(max(m.widthOfRail()+2, 24), 46)
		return m, nil
	case "[":
		m.railW = min(max(m.widthOfRail()-2, 24), 46)
		return m, nil
	case "t":
		m.group = (m.group + 1) % 3
		m.cursor = 0
		m.offset = 0
		m.msg = "grouped by " + m.group.String()
		return m, nil
	case "enter":
		if m.v == vSkills {
			m.toggleGroup()
			return m, nil
		}
	case "h", "left":
		if m.width >= 116 {
			m.focus = fNav
		}
		return m, nil
	case "l", "right":
		m.focus = fMain
		return m, nil
	}

	// Sidebar focus lets j/k step directly through views, enter jumps into main pane.
	if m.focus == fNav {
		switch key {
		case "down", "j":
			m.switchView(view((int(m.v) + 1) % viewCount))
		case "up", "k":
			m.switchView(view((int(m.v) + viewCount - 1) % viewCount))
		case "enter":
			m.focus = fMain
		}
		return m, nil
	}

	if m.v == vSkills && m.rootFocus {
		return m.handleRootKey(key)
	}

	switch key {
	case "down", "j":
		if m.cursor < m.listLen()-1 {
			m.cursor++
		}
	case "up", "k":
		if m.cursor > 0 {
			m.cursor--
		}
	case "g":
		m.cursor = 0
	case "G":
		m.cursor = max(0, m.listLen()-1)
	}

	if m.v == vAgents {
		if m.cursor >= len(m.agents.Agents) {
			return m, nil
		}
		a := m.agents.Agents[m.cursor]
		switch key {
		case "enter":
			// Show the skills this agent actually reads.
			m.agent = a.Key
			m.scope = ""
			m.filter = ""
			m.cursor = 0
			m.offset = 0
			m.switchView(vSkills)
			m.msg = fmt.Sprintf("showing roots of %s: %s + %s", a.Name, a.GlobalPath, a.ProjectPath)
			return m, nil
		case "down", "j":
			if m.cursor < m.listLen()-1 {
				m.cursor++
			}
		case "up", "k":
			if m.cursor > 0 {
				m.cursor--
			}
		case "o":
			if a.Home == "" {
				m.msg = a.Name + " has no config directory"
				return m, nil
			}
			if err := openPath(a.Home); err != nil {
				m.err = err
				return m, nil
			}
			m.msg = "opened " + a.Home
		case "O":
			if len(a.SkillRoots) == 0 {
				m.msg = a.Name + " has no skill directory"
				return m, nil
			}
			if err := openPath(a.SkillRoots[0]); err != nil {
				m.err = err
				return m, nil
			}
			m.msg = "opened " + a.SkillRoots[0]
		case "c":
			path := a.Home
			if path == "" {
				path = m.repo
			}
			if err := copyPath(path); err != nil {
				m.err = err
				return m, nil
			}
			m.msg = "copied " + path
		}
		return m, nil
	}

	if m.v == vSession || m.v == vVersions {
		switch key {
		case "down", "j":
			if m.cursor < m.listLen()-1 {
				m.cursor++
			}
		case "up", "k":
			if m.cursor > 0 {
				m.cursor--
			}
		case "r":
			m.reloadVersions(true)
			m.msg = "rechecked upstream"
		case "u":
			m.reloadPreview()
			m.msg = "refreshed session preview"
		}
		return m, nil
	}

	switch m.v {
	case vSkills:
		skill, onSkill := m.cursorSkill()
		if !onSkill {
			return m, nil
		}
		name, whitelisted := skill.Name, skill.Whitelisted
		roots := m.knownRoots(m.panelScope())
		setAll := func(link bool) {
			if len(roots) == 0 {
				m.msg = "no agent roots in this scope"
				return
			}
			for _, root := range roots {
				m.stageLink(name, root, m.panelScope(), link, skill.Links[root] != "")
			}
			m.msg = fmt.Sprintf("%s staged for %d agent root%s", map[bool]string{true: "on", false: "off"}[link], len(roots), plural(len(roots)))
		}
		switch key {
		case " ":
			anyOn := false
			for _, root := range roots {
				if m.linkedNow(skill, root) {
					anyOn = true
					break
				}
			}
			setAll(!anyOn)
		case "a":
			setAll(true)
		case "d":
			setAll(false)
		case "!":
			if whitelisted {
				m.apply("unwhite-skill:" + name)
			} else {
				m.apply("white-skill:" + name)
			}
		case "*":
			m.apply("favorite:" + name)
		case "x":
			m.confirm = "archive:" + name
		case "R":
			if kindOf(skill) != "dupe" {
				m.msg = "not duplicate data"
				return m, nil
			}
			if len(skill.Global) == 0 {
				m.msg = "no global copy to keep"
				return m, nil
			}
			m.confirm = "cleanup:" + name + "|" + skill.Global[0]
		}
	case vProfiles:
		if m.cursor < len(m.profiles) {
			switch key {
			case "enter":
				m.confirm = "profile-project:" + m.profiles[m.cursor].Name
			case "G":
				m.confirm = "profile-global:" + m.profiles[m.cursor].Name
			}
		}
	case vMCP:
		if m.cursor >= len(m.mcp) {
			return m, nil
		}
		r := m.mcp[m.cursor]
		server := mcpServerKey(r)
		switch key {
		case " ":
			if !canToggleMCP(r) {
				m.msg = "read-only; edit " + r.ConfigLabel
				return m, nil
			}
			m.confirm = "mcp:" + server
		case "!":
			if !isDSHMCP(r) {
				m.msg = "always-on covers DSH MCP manager only"
				return m, nil
			}
			if m.isWhiteMCP(r.Name) {
				m.apply("unwhite-mcp:" + r.Name)
			} else {
				m.apply("white-mcp:" + r.Name)
			}
		}
	}
	return m, nil
}

// handleRootKey walks the agent roots of the selected skill and stages one
// toggle per root. It is the TUI equivalent of the Desktop active-in switches.
func (m model) handleRootKey(key string) (tea.Model, tea.Cmd) {
	s, ok := m.cursorSkill()
	if !ok {
		m.rootFocus = false
		return m, nil
	}
	roots := m.knownRoots(m.panelScope())
	if len(roots) == 0 {
		m.rootFocus = false
		m.msg = "no agent roots in this scope"
		return m, nil
	}
	m.rootCursor = min(max(m.rootCursor, 0), len(roots)-1)
	switch key {
	case "j", "down":
		m.rootCursor = min(m.rootCursor+1, len(roots)-1)
	case "k", "up":
		m.rootCursor = max(m.rootCursor-1, 0)
	case "g":
		m.rootCursor = 0
	case "G":
		m.rootCursor = len(roots) - 1
	case " ":
		root := roots[m.rootCursor]
		actual := s.Links[root] != ""
		m.stageLink(s.Name, root, m.panelScope(), !m.linkedNow(s, root), actual)
	case "enter", "i", "esc":
		m.rootFocus = false
	case "S":
		m.rootFocus = false
		m.syncStaged()
	case "D":
		m.discardStaged()
	}
	return m, nil
}

func (m *model) isWhiteMCP(name string) bool {
	for _, n := range m.white.MCP {
		if n == name {
			return true
		}
	}
	return false
}

func (m *model) listLen() int {
	switch m.v {
	case vProfiles:
		return len(m.profiles)
	case vMCP:
		return len(m.mcp)
	case vUsage:
		return len(m.usage.Counts)
	case vSession:
		return len(m.preview.Agents)
	case vVersions:
		return len(m.versions.Items)
	case vAgents:
		return len(m.agents.Agents)
	case vSkills:
		return len(m.skillRows())
	}
	return len(m.visible())
}

func (m *model) apply(action string) {
	kind, arg, _ := strings.Cut(action, ":")
	var out string
	var err error
	switch kind {
	case "global":
		state := "on"
		for _, s := range m.skills {
			if s.Name == arg && len(s.Global) > 0 {
				state = "off"
			}
		}
		out, err = run(m.engine, "global", arg, state)
	case "favorite":
		state := "on"
		for _, s := range m.skills {
			if s.Name == arg && s.Favorite {
				state = "off"
			}
		}
		out, err = run(m.engine, "favorite", arg, state)
	case "attach":
		out, err = run(m.engine, "attach", arg, m.repo)
	case "detach":
		out, err = run(m.engine, "detach", arg, m.repo)
	case "profile-project":
		out, err = run(m.engine, "profile", arg, "--repo", m.repo, "--no-global")
		m.activeProfile = arg
	case "profile-global":
		out, err = run(m.engine, "profile", arg, "--repo", m.repo)
		m.activeProfile = arg
	case "archive":
		args := []string{"archive", arg}
		if m.repo != "" {
			args = append(args, "--repo", m.repo)
		}
		out, err = run(m.engine, args...)
	case "cleanup":
		name, keep, _ := strings.Cut(arg, "|")
		out, err = run(m.engine, "cleanup", name, m.repo, "--keep", keep)
	case "mcp":
		state := "on"
		for _, r := range m.mcp {
			if r.Name == arg && r.Enabled {
				state = "off"
			}
		}
		out, err = run(m.engine, "mcp", state, arg)
	case "white-skill":
		out, err = run(m.engine, "whitelist", "add", "skill", arg)
	case "unwhite-skill":
		out, err = run(m.engine, "whitelist", "remove", "skill", arg)
	case "white-mcp":
		out, err = run(m.engine, "whitelist", "add", "mcp", arg)
	case "unwhite-mcp":
		out, err = run(m.engine, "whitelist", "remove", "mcp", arg)
	}
	if err != nil {
		m.err = err
		return
	}
	m.err = nil
	m.msg = firstLine(out)
	m.reloadAll()
}

// cliAction runs the same repairs the TUI keys run, for agents and scripts.
func (m model) cliAction(action, name string) (string, error) {
	switch action {
	case "audit":
		return run(m.engine, "audit")
	case "repair":
		var done []string
		for _, args := range [][]string{
			{"relink", "--repo", m.repo},
			{"import", "--repo", m.repo, "--project-only"},
			{"prune-links", "--repo", m.repo},
		} {
			out, err := run(m.engine, args...)
			if err != nil {
				return out, err
			}
			done = append(done, firstLine(out))
		}
		return strings.Join(done, "\n"), nil
	}
	var s *Skill
	for i := range m.skills {
		if m.skills[i].Name == name {
			s = &m.skills[i]
			break
		}
	}
	if s == nil {
		return "", fmt.Errorf("skill %q not found in the scan", name)
	}
	switch action {
	case "resolve":
		if len(s.Global) == 0 {
			return "", fmt.Errorf("%s has no global root to keep; use adopt first", name)
		}
		return run(m.engine, "cleanup", name, m.repo, "--keep", s.Global[0])
	case "off":
		var done []string
		for _, root := range s.Project {
			if s.Links[root] == "dir" {
				continue
			}
			out, err := run(m.engine, "detach", name, m.repo, "--root", root, "--scope", "project")
			if err != nil {
				return out, err
			}
			done = append(done, firstLine(out))
		}
		for _, root := range s.Global {
			out, err := run(m.engine, "detach", name, ".", "--root", root, "--scope", "global")
			if err != nil {
				return out, err
			}
			done = append(done, firstLine(out))
		}
		if len(s.Global) > 0 {
			out, err := run(m.engine, "global", name, "off")
			if err != nil {
				return out, err
			}
			done = append(done, firstLine(out))
		}
		if len(done) == 0 {
			return fmt.Sprintf("%s is already off", name), nil
		}
		return strings.Join(done, "\n"), nil
	case "on":
		var done []string
		out, err := run(m.engine, "global", name, "on")
		if err != nil {
			return out, err
		}
		done = append(done, firstLine(out))
		for _, root := range s.Project {
			if s.Links[root] == "dir" {
				continue
			}
			out, err := run(m.engine, "attach", name, m.repo, "--root", root, "--scope", "project")
			if err != nil {
				return out, err
			}
			done = append(done, firstLine(out))
		}
		return strings.Join(done, "\n"), nil
	}
	return "", fmt.Errorf("unknown action %q", action)
}

func firstLine(s string) string {
	if i := strings.IndexByte(s, '\n'); i >= 0 {
		return s[:i] + " ..."
	}
	return s
}

// widthOfRail returns the overview column width, honouring ] and [.
func (m model) widthOfRail() int {
	if m.railW > 0 {
		// A hand-set width can arrive from --rail-width, so keep it in the range
		// the panel titles need instead of letting an overview panel outgrow the
		// frame.
		return min(max(m.railW, 24), 46)
	}
	// A little wider than a quarter of the screen: the connect view needs room for
	// skill names under a root.
	return min(38, max(30, m.width/4+6))
}

// parseSize reads a print size such as "120x30". Spaces around the numbers are
// allowed, so "120 x 30" works too.
func parseSize(s string) (int, int, bool) {
	parts := strings.SplitN(strings.ToLower(strings.TrimSpace(s)), "x", 2)
	if len(parts) != 2 {
		return 0, 0, false
	}
	w, errW := strconv.Atoi(strings.TrimSpace(parts[0]))
	h, errH := strconv.Atoi(strings.TrimSpace(parts[1]))
	if errW != nil || errH != nil || w <= 0 || h <= 0 {
		return 0, 0, false
	}
	return w, h, true
}

// size fills in a usable default before the first WindowSizeMsg, so the view
// renders even on a pipe or a pty that never reports a size.
func (m model) size() (int, int) {
	w, h := m.width, m.height
	if w <= 0 {
		w = 126
	}
	if h <= 0 {
		h = 30
	}
	return w, h
}

func (m model) View() string {
	return m.dashboard()
}

var (
	version = "dev"
	commit  = "none"
	date    = "unknown"
)

// engineCandidates orders the places an engine may live. A binary installed by
// Homebrew ships its own engine next to it, and that copy must win over the
// folder make install writes, otherwise an upgrade keeps calling an old engine.
func engineCandidates(exeDir, home string) []string {
	var out []string
	adder := func(paths ...string) { out = append(out, paths...) }
	if exeDir != "" {
		adder(
			filepath.Join(exeDir, "engine/skill_manager.py"),
			filepath.Join(exeDir, "../engine/skill_manager.py"),
			filepath.Join(exeDir, "../libexec/skill_manager.py"),
			filepath.Join(exeDir, "../share/skilldeck/skill_manager.py"),
		)
	}
	if home != "" {
		adder(
			filepath.Join(home, ".agents/library/skills/skill-manager-engine/skill_manager.py"),
			filepath.Join(home, ".local/share/skilldeck/skill_manager.py"),
		)
	}
	return out
}

func resolveEngine() string {
	if env := os.Getenv("SKILLDECK_ENGINE"); env != "" {
		return env
	}
	if env := os.Getenv("SKILL_MANAGER_ENGINE"); env != "" {
		return env
	}
	home, _ := os.UserHomeDir()
	exeDir := ""
	if exe, err := os.Executable(); err == nil {
		if realExe, err := filepath.EvalSymlinks(exe); err == nil {
			exe = realExe
		}
		exeDir = filepath.Dir(exe)
	}
	candidates := engineCandidates(exeDir, home)
	for _, c := range candidates {
		if _, err := os.Stat(c); err == nil {
			return c
		}
	}
	if len(candidates) > 0 {
		return candidates[0]
	}
	return ""
}

func main() {
	engine := resolveEngine()
	repo := "."
	profile := ""
	profileScope := "project"
	panelFlag := "inspector"
	action := ""
	actionName := ""
	scopeFlag := ""
	groupFlag := groupScope
	overviewFlag := overviewBudget
	railFlag := 0
	agentFlag := ""
	favoriteFlag := false
	tagFlag := ""
	printView := ""
	jsonOut := false
	colorOut := false
	sizeW, sizeH := 126, 40
	args := os.Args[1:]
	for i := 0; i < len(args); i++ {
		switch args[i] {
		case "--repo":
			if i+1 < len(args) {
				repo = args[i+1]
				i++
			}
		case "--profile":
			if i+1 < len(args) {
				profile = args[i+1]
				i++
			}
		case "--profile-scope":
			if i+1 < len(args) {
				profileScope = args[i+1]
				i++
			}
		case "--with-global":
			profileScope = "global"
		case "--print":
			if i+1 < len(args) {
				printView = args[i+1]
				i++
			}
		case "--size":
			if i+1 < len(args) {
				w, h, ok := parseSize(args[i+1])
				if !ok {
					fmt.Fprintf(os.Stderr, "invalid --size %q, want WxH such as 120x30\n", args[i+1])
					os.Exit(2)
				}
				sizeW, sizeH = w, h
				i++
			}
		case "--json":
			jsonOut = true
		case "--color":
			colorOut = true
		case "--scope":
			if i+1 < len(args) {
				scopeFlag = args[i+1]
				i++
			}
		case "--favorite":
			favoriteFlag = true
		case "--tag":
			if i+1 < len(args) {
				tagFlag = args[i+1]
				i++
			}
		case "--agent":
			if i+1 < len(args) {
				agentFlag = args[i+1]
				i++
			}
		case "--flat":
			groupFlag = groupFlat
		case "--overview":
			if i+1 < len(args) {
				switch args[i+1] {
				case "tree":
					overviewFlag = overviewTree
				case "connect":
					overviewFlag = overviewConnect
				default:
					overviewFlag = overviewBudget
				}
				i++
			}
		case "--rail-width":
			if i+1 < len(args) {
				if n, err := strconv.Atoi(args[i+1]); err == nil {
					railFlag = n
				}
				i++
			}
		case "--tree":
			groupFlag = groupScope
		case "--group":
			if i+1 < len(args) {
				switch args[i+1] {
				case "scope", "tree":
					groupFlag = groupScope
				case "collection", "owner":
					groupFlag = groupCollection
				case "flat":
					groupFlag = groupFlat
				}
				i++
			}
		case "--panel":
			if i+1 < len(args) {
				panelFlag = args[i+1]
				i++
			}
		case "--resolve-duplicate":
			if i+1 < len(args) {
				action = "resolve"
				actionName = args[i+1]
				i++
			}
		case "--turn-off":
			if i+1 < len(args) {
				action = "off"
				actionName = args[i+1]
				i++
			}
		case "--turn-on":
			if i+1 < len(args) {
				action = "on"
				actionName = args[i+1]
				i++
			}
		case "--repair-project":
			action = "repair"
		case "--audit":
			action = "audit"
		case "-v", "--version":
			fmt.Printf("skilldeck %s (%s, %s)\n", version, commit, date)
			return
		}
	}
	if colorOut {
		lipgloss.SetColorProfile(termenv.TrueColor)
	}
	if abs, err := filepath.Abs(repo); err == nil {
		repo = abs
	}

	if profile != "" {
		args := []string{"profile", profile, "--repo", repo}
		if profileScope != "global" {
			args = append(args, "--no-global")
		}
		out, err := run(engine, args...)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		fmt.Println(out)
		// Applying a profile from a script or agent has no TUI to open.
		if printView == "" && !jsonOut && !isTTY() {
			return
		}
	}

	ti := textinput.New()
	ti.Prompt = "/ "
	ti.Placeholder = "filter"
	m := model{search: ti, width: sizeW, height: sizeH, group: groupScope, collapsed: map[string]bool{}}
	m.load(engine, repo)
	// The header carries the state, not the engine path; keep the message slot
	// for the result of the last action.
	m.msg = ""

	// Non-interactive path: agents and scripts cannot attach to a TTY.
	if scopeFlag != "" {
		m.scope = scopeFlag
	}
	m.group = groupFlag
	m.overview = overviewFlag
	m.railW = railFlag
	m.agent = agentFlag
	m.favorite = favoriteFlag
	m.tagFilter = tagFlag
	m.treePanel = panelFlag == "tree"
	if action != "" {
		out, err := m.cliAction(action, actionName)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		fmt.Println(out)
		if printView == "" && !jsonOut {
			return
		}
	}
	if printView != "" || jsonOut {
		m.v = parseView(printView)
		switch m.v {
		case vUsage:
			m.loadUsage()
		case vSession:
			m.reloadPreview()
		case vVersions:
			m.reloadVersions(false)
		case vAgents:
			m.reloadAgents()
		}
		switch {
		case jsonOut:
			switch m.v {
			case vProfiles:
				emit(m.profiles)
			case vMCP:
				emit(m.mcp)
			case vUsage:
				emit(m.usage)
			case vSession:
				emit(m.preview)
			case vVersions:
				emit(m.versions)
			case vAgents:
				emit(m.agents)
			default:
				emit(m.skills)
			}
		default:
			fmt.Println(m.View())
		}
		return
	}

	if _, err := tea.NewProgram(m, tea.WithAltScreen()).Run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func isTTY() bool {
	fi, err := os.Stdout.Stat()
	if err != nil {
		return false
	}
	return fi.Mode()&os.ModeCharDevice != 0
}

func parseView(s string) view {
	switch s {
	case "profiles":
		return vProfiles
	case "mcp":
		return vMCP
	case "usage":
		return vUsage
	case "session", "preview":
		return vSession
	case "versions", "version":
		return vVersions
	case "agents", "agent":
		return vAgents
	case "help":
		return vHelp
	}
	return vSkills
}

func emit(v any) {
	b, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	fmt.Println(string(b))
}
