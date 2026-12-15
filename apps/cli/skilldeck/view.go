package main

import (
	"fmt"
	"sort"
	"strings"

	"github.com/charmbracelet/lipgloss"
)

// dashboard composes the screen: header, tab strip, then a list beside the
// overview with the inspector spanning the full width underneath. Narrow
// terminals drop the overview but keep the inspector band.
func (m model) dashboard() string {
	w, h := m.size()
	if w < 44 {
		w = 44
	}
	if h < 16 {
		h = 16
	}

	header := fillCanvas(m.header(w), w)
	// The rail already lists every view, so the tab strip only appears when the
	// rail is hidden for lack of width.
	showTabs := w < 104
	tabs := ""
	chrome := 2
	if showTabs {
		tabs = fillCanvas(m.tabBar(w), w)
		chrome = 3
	}
	inspH := min(max(h/5, 6), 8)
	if m.v == vSkills && m.treePanel {
		inspH = min(max(h/3, 12), 18)
	}
	// The right column stacks the list band and the inspector band with no blank
	// line between them, so their heights must add up exactly.
	boxH := max(h-chrome-inspH, 6)

	var middle string
	var hints string

	switch {
	case w >= 104:
		// workspace | skills | overview, with the inspector under the right side.
		navW := 22
		areaW := w - navW - 1 // right of the rail, one gutter
		overW := m.widthOfRail()
		mainW := max(areaW-overW-1, 30)

		mainCW := max(mainW-4, 16)
		title, right, bottomRight, body, hts := m.screen(mainCW, max(boxH-2, 4))
		hints = hts

		navInnerH := boxH + inspH - 2
		navBox := panel("workspace", "", "", m.navSidebar(max(navW-4, 10), max(navInnerH, 6)),
			navW, boxH+inspH, m.focus == fNav)
		mainBox := panel(title, right, bottomRight, body, mainW, boxH, m.focus == fMain)
		overBox := panel(m.overviewTitle(), "", "", m.overviewBody(max(overW-4, 16), max(boxH-2, 4)), overW, boxH, false)
		top := lipgloss.JoinHorizontal(lipgloss.Top, mainBox, " ", overBox)
		inspBox := panel(m.inspectorTitle(), "", "", m.inspector(max(areaW-4, 16), max(inspH-2, 3)),
			areaW, inspH, m.rootFocus)
		rightCol := top + "\n" + inspBox
		middle = lipgloss.JoinHorizontal(lipgloss.Top, navBox, " ", rightCol)

	case w >= 84:
		// No rail: list beside overview on top, inspector below.
		overW := m.widthOfRail()
		mainW := max(w-overW-1, 30)

		mainCW := max(mainW-4, 16)
		title, right, bottomRight, body, hts := m.screen(mainCW, max(boxH-2, 4))
		hints = hts
		mainBox := panel(title, right, bottomRight, body, mainW, boxH, true)
		overBox := panel(m.overviewTitle(), "", "", m.overviewBody(max(overW-4, 16), max(boxH-2, 4)), overW, boxH, false)
		top := lipgloss.JoinHorizontal(lipgloss.Top, mainBox, " ", overBox)
		inspBox := panel(m.inspectorTitle(), "", "", m.inspector(max(w-4, 16), max(inspH-2, 3)), w, inspH, m.rootFocus)
		middle = top + "\n" + inspBox

	default:
		// Narrow: one column, overview folds away, inspector stays at the bottom.
		mainCW := max(w-4, 16)
		title, right, bottomRight, body, hts := m.screen(mainCW, max(boxH-2, 4))
		hints = hts
		mainBox := panel(title, right, bottomRight, body, w, boxH, true)
		inspBox := panel(m.inspectorTitle(), "", "", m.inspector(max(w-4, 16), max(inspH-2, 3)), w, inspH, m.rootFocus)
		middle = mainBox + "\n" + inspBox
	}

	footer := fillCanvas(m.footerBar(w, hints), w)
	lines := []string{header}
	if showTabs {
		lines = append(lines, tabs)
	}
	lines = append(lines, middle, footer)
	return strings.Join(lines, "\n")
}

func (m model) overviewTitle() string {
	if m.overview == overviewTree {
		return "skill tree"
	}
	return "overview"
}

func (m model) inspectorTitle() string {
	if m.v == vSkills && m.treePanel {
		return "skill tree"
	}
	if m.v == vSkills && m.rootFocus {
		return "agent roots"
	}
	return "inspector"
}

func (m model) header(w int) string {
	var left []string
	left = append(left, pill("skilldeck", cCanvas, cAccent))
	if m.activeProfile != "" {
		left = append(left, softPill("◆ "+m.activeProfile, cViolet, cViolBg))
	}
	if m.repo != "" {
		left = append(left, softPill(shortRepo(m.repo), cSubtext, cTabIdle))
	}
	if m.filter != "" && !m.typing {
		left = append(left, softPill("/ "+m.filter, cAmber, cAmberBg))
	}
	head := strings.Join(left, " ")

	var right string
	switch {
	case m.err != nil:
		right = pill("err", cRose, cRoseBg) + " " +
			lipgloss.NewStyle().Foreground(cRose).Background(cCanvas).Render(truncate(m.err.Error(), max(w/3, 18)))
	case m.confirm != "":
		right = pill("confirm", cAmber, cAmberBg) + " " +
			lipgloss.NewStyle().Foreground(cAmber).Background(cCanvas).Bold(true).Render(m.confirm+"? (y/n)")
	case m.msg != "":
		right = softPill("ok", cMint, cMintBg) + " " +
			lipgloss.NewStyle().Foreground(cMint).Background(cCanvas).Render(truncate(m.msg, max(w/3, 20)))
	default:
		mcpOn := 0
		for _, r := range m.mcp {
			if r.Enabled {
				mcpOn++
			}
		}
		right = lipgloss.NewStyle().Foreground(cMuted).Background(cCanvas).
			Render(fmt.Sprintf("%d skills · %d/%d mcp", len(m.skills), mcpOn, len(m.mcp)))
	}

	gap := w - lipgloss.Width(head) - lipgloss.Width(right)
	if gap < 1 {
		return truncate(head, w)
	}
	return head + lipgloss.NewStyle().Background(cCanvas).Render(strings.Repeat(" ", gap)) + right
}

func (m model) tabBar(w int) string {
	items := navItems()
	var parts []string
	for _, it := range items {
		label := it.num + " " + it.label
		if m.v == it.v {
			parts = append(parts, pill(label, cCanvas, cAccent))
		} else {
			parts = append(parts, softPill(label, cSubtext, cTabIdle))
		}
	}
	line := strings.Join(parts, " ")
	if m.scope != "" {
		line += "  " + softPill("scope: "+m.scope, cTeal, cMintBg)
	}
	if m.agent != "" {
		line += "  " + softPill("agent: "+m.agent, cViolet, cViolBg)
	}
	if m.filter != "" && !m.typing {
		line += "  " + softPill("/ "+m.filter, cAmber, cAmberBg)
	}
	return truncate(line, w)
}

type navItem struct {
	v     view
	num   string
	key   string
	label string
}

func navItems() []navItem {
	return []navItem{
		{vSkills, "1", "s", "Skills"},
		{vProfiles, "2", "p", "Profiles"},
		{vMCP, "3", "m", "MCP"},
		{vUsage, "4", "u", "Usage"},
		{vSession, "5", "e", "Session"},
		{vVersions, "6", "v", "Versions"},
		{vAgents, "7", "a", "Agents"},
		{vHelp, "8", "?", "Help"},
	}
}

// navSidebar renders the left rail: views on top, then the scope legend at the
// bottom, so the tall panel never leaves half its space empty.
func (m model) navSidebar(w, innerH int) string {
	top := m.railViews(w, innerH)
	bottom := m.railLegend(w)

	topLines := strings.Split(strings.TrimRight(top, "\n"), "\n")
	bottomLines := strings.Split(strings.TrimRight(bottom, "\n"), "\n")
	if len(topLines)+len(bottomLines) >= innerH {
		// Not enough room for both: keep the views, drop the legend.
		return top
	}
	// Anchor the legend to the last row and return exactly innerH lines.
	out := topLines
	for i := 0; i < innerH-len(topLines)-len(bottomLines); i++ {
		out = append(out, "")
	}
	out = append(out, bottomLines...)
	if len(out) > innerH {
		out = out[:innerH]
	}
	return strings.Join(out, "\n")
}

// railLegend is the bottom block: scope icon counts, MCP state, grouping mode.
func (m model) railLegend(w int) string {
	byScope := map[string]int{}
	for _, s := range m.skills {
		byScope[s.Scope]++
	}
	mcpOn := 0
	for _, r := range m.mcp {
		if r.Enabled {
			mcpOn++
		}
	}

	var b strings.Builder
	b.WriteString(stRule.Render(strings.Repeat("─", max(w, 6))) + "\n")
	b.WriteString(stMuted.Render("SCOPE") + "\n")
	for _, scope := range []string{"both", "global", "project", "pool", "off", "broken"} {
		n := byScope[scope]
		if n == 0 && scope != "off" && scope != "global" {
			continue
		}
		fg, _ := scopeColors(scope)
		icon := lipgloss.NewStyle().Foreground(fg).Render(scopeIcon(scope))
		label := lipgloss.NewStyle().Foreground(fg).Render(scope)
		count := stMuted.Render(fmt.Sprint(n))
		gap := max(w-lipgloss.Width(icon)-1-lipgloss.Width(label)-lipgloss.Width(count), 1)
		b.WriteString(icon + " " + label + strings.Repeat(" ", gap) + count + "\n")
	}

	// The chain mark in the list needs a legend too, or it is just a glyph.
	links := 0
	for _, s := range m.skills {
		if storageKind(s) == "link" {
			links++
		}
	}
	if links > 0 {
		icon := lipgloss.NewStyle().Foreground(cTeal).Render("↪")
		label := lipgloss.NewStyle().Foreground(cTeal).Render("symlink")
		count := stMuted.Render(fmt.Sprint(links))
		gap := max(w-lipgloss.Width(icon)-1-lipgloss.Width(label)-lipgloss.Width(count), 1)
		b.WriteString(icon + " " + label + strings.Repeat(" ", gap) + count + "\n")
	}

	b.WriteString(stRule.Render(strings.Repeat("─", max(w, 6))) + "\n")
	b.WriteString(stMuted.Render("MCP  ") + stSub.Render(fmt.Sprintf("%d/%d on", mcpOn, len(m.mcp))) + "\n")
	b.WriteString(stMuted.Render("GROUP ") + stSub.Render(m.group.String()) + "\n")
	return b.String()
}

// railViews is the top block: view list, then profiles, then always-on pins.
func (m model) railViews(w, innerH int) string {
	// The rail and the skills panel share one row slice, so "Skills 78/86" and
	// "78 on · 8 off · 93 shown" always describe the same list.
	onCount, offCount := m.skillCounts(m.skillRows())
	mcpOn := 0
	for _, r := range m.mcp {
		if r.Enabled {
			mcpOn++
		}
	}

	counts := map[view]string{
		vSkills:   fmt.Sprintf("%d/%d", onCount, onCount+offCount),
		vProfiles: fmt.Sprint(len(m.profiles)),
		vMCP:      fmt.Sprintf("%d/%d", mcpOn, len(m.mcp)),
		vUsage:    usageCountLabel(m.usage),
		vSession:  fmt.Sprint(len(m.preview.Agents)),
		vVersions: fmt.Sprintf("%d/%d", m.versions.Counts["current"], len(m.versions.Items)),
		vAgents:   fmt.Sprint(len(m.agents.Agents)),
		vHelp:     "",
	}

	var b strings.Builder
	b.WriteString(stMuted.Render("VIEWS") + "\n")
	for _, it := range navItems() {
		cnt := counts[it.v]
		active := m.v == it.v
		if active {
			innerW := max(w-2, 8)
			left := lipgloss.NewStyle().Foreground(cAccent).Background(cRowSel).Bold(true).Render("❯ ") +
				lipgloss.NewStyle().Foreground(cText).Background(cRowSel).Bold(true).Render(it.label)
			right := ""
			if cnt != "" {
				right = lipgloss.NewStyle().Foreground(cMint).Background(cRowSel).Render(cnt)
			}
			gap := max(innerW-lipgloss.Width(left)-lipgloss.Width(right), 1)
			inner := left + lipgloss.NewStyle().Background(cRowSel).Render(strings.Repeat(" ", gap)) + right
			b.WriteString(selectedRow(inner, w) + "\n")
		} else {
			left := stMuted.Render(" "+it.num+" ") + stSub.Render(it.label)
			right := stMuted.Render(cnt)
			gap := max(w-lipgloss.Width(left)-lipgloss.Width(right)-1, 1)
			b.WriteString(left + strings.Repeat(" ", gap) + right + "\n")
		}
	}

	b.WriteString("\n" + stRule.Render(strings.Repeat("─", max(w, 6))) + "\n")
	b.WriteString(stMuted.Render("PROFILES") + "\n")
	maxProf := max(innerH-18, 2)
	for i, p := range m.profiles {
		if i >= maxProf {
			break
		}
		if p.Active {
			b.WriteString(lipgloss.NewStyle().Foreground(cMint).Render("● ") +
				lipgloss.NewStyle().Foreground(cText).Bold(true).Render(truncate(p.Name, max(w-3, 6))) + "\n")
		} else {
			b.WriteString(stMuted.Render("○ "+truncate(p.Name, max(w-3, 6))) + "\n")
		}
	}
	return b.String()
}

func (m model) inspector(w, innerH int) string {
	var b strings.Builder
	switch m.v {
	case vSkills:
		s, onSkill := m.cursorSkill()
		if m.treePanel {
			return m.skillTreeBody(w, m.panelScope())
		}
		if !onSkill {
			if len(m.skillRows()) > 0 {
				return stMuted.Render("A group is selected. Press enter to fold it open or closed.")
			}
			return stMuted.Render("Select a skill to inspect")
		}
		var lines []string
		if n := len(m.staged); n > 0 {
			lines = append(lines, softPill(fmt.Sprintf("%d staged", n), cAmber, cAmberBg)+" "+
				keyPill("S", "sync")+" "+keyPill("D", "discard"))
		}
		if m.repo != "" {
			insp := stTitle.Render("Inspector")
			tree := stMuted.Render("Skill tree")
			if m.treePanel {
				insp = stMuted.Render("Inspector")
				tree = stTitle.Render("Skill tree")
			}
			lines = append(lines, insp+stMuted.Render("  |  ")+tree+stMuted.Render("  T"))
		}
		lines = append(lines, stTitle.Render(truncate(s.Name, w)))
		badges := scopeCell(s.Scope, cCanvas, 12)
		if s.Whitelisted {
			badges += " " + lipgloss.NewStyle().Foreground(cAmber).Render("★ always")
		}
		if s.Owner != "" {
			badges += " " + lipgloss.NewStyle().Foreground(cViolet).Render("▤ "+s.Owner)
		}
		lines = append(lines, badges)
		if kindOf(s) == "dupe" {
			lines = append(lines, softPill("duplicate copies", cRose, cRoseBg)+" "+
				keyPill("R", "resolve"))
		}
		roots := m.knownRoots(m.panelScope())
		on := 0
		for _, root := range roots {
			if m.linkedNow(s, root) {
				on++
			}
		}
		lines = append(lines, "", stMuted.Render(fmt.Sprintf("active in · %d of %d", on, len(roots))))
		for i, root := range roots {
			linked := m.linkedNow(s, root)
			box := lipgloss.NewStyle().Foreground(cMuted).Render("☐")
			if linked {
				box = lipgloss.NewStyle().Foreground(cMint).Render("☑")
			}
			scope := m.rootScope(root)
			label := lipgloss.NewStyle().Foreground(cSubtext).Render(truncate(shortPath(root), max(w-6, 12)))
			if scope == "global" {
				label += stMuted.Render("  global")
			}
			row := box + " " + label
			if p, ok := m.pendingFor(s.Name, root); ok {
				if p.Link {
					row += " " + lipgloss.NewStyle().Foreground(cAmber).Render("+")
				} else {
					row += " " + lipgloss.NewStyle().Foreground(cAmber).Render("-")
				}
			}
			if m.rootFocus && i == m.rootCursor {
				row = lipgloss.NewStyle().Foreground(cAccent).Bold(true).Render("▸ ") + row
			} else {
				row = "  " + row
			}
			lines = append(lines, stSub.Render(row))
		}
		stored := ""
		for _, root := range roots {
			if s.Links[root] == "dir" {
				stored = root
				break
			}
		}
		if stored == "" && len(roots) > 0 {
			stored = roots[0]
		}
		if stored != "" {
			lines = append(lines, stMuted.Render("stored in ")+
				stSub.Render(truncate(shortPath(stored), max(w-10, 12))))
		}
		addBox := lipgloss.NewStyle().Border(lipgloss.RoundedBorder()).
			BorderForeground(cRule).Width(max(w-2, 10)).Align(lipgloss.Center).
			Render("+ Add another agent")
		lines = append(lines, addBox)
		if m.rootFocus {
			lines = append(lines, stMuted.Render("j/k root · space toggle · enter back · S sync"))
		}
		_ = innerH
		return strings.Join(lines, "\n")

	case vProfiles:

		if len(m.profiles) == 0 || m.cursor >= len(m.profiles) {
			return stMuted.Render("Select a profile")
		}
		p := m.profiles[m.cursor]
		b.WriteString(stTitle.Render(truncate(p.Name, w)) + "\n")
		if p.Active {
			b.WriteString(pill("● active", cMint, cMintBg) + "\n")
		} else {
			b.WriteString(softPill("inactive · enter to apply", cSubtext, cTabIdle) + "\n")
		}
		if p.Description != "" {
			b.WriteString("\n" + stSub.Render(wrapText(p.Description, w)) + "\n")
		}
		b.WriteString("\n" + stMuted.Render("GLOBALS ") + stValue.Render(fmt.Sprint(len(p.Global))) +
			stMuted.Render("  PROJ ") + stValue.Render(fmt.Sprint(len(p.Project))) +
			stMuted.Render("  MCP ") + stValue.Render(fmt.Sprint(len(p.MCP))) + "\n")
		if len(p.Global) > 0 {
			preview := strings.Join(p.Global[:min(4, len(p.Global))], ", ")
			if len(p.Global) > 4 {
				preview += fmt.Sprintf(" +%d", len(p.Global)-4)
			}
			b.WriteString(stMuted.Render(wrapText(preview, w)) + "\n")
		}

	case vMCP:
		if len(m.mcp) == 0 || m.cursor >= len(m.mcp) {
			return stMuted.Render("Select an MCP server")
		}
		r := m.mcp[m.cursor]
		b.WriteString(stTitle.Render(truncate(r.Name, w)) + "\n")
		agent := r.AgentName
		if agent == "" {
			agent = "DSH"
		}
		b.WriteString(stMuted.Render("AGENT  ") + stSub.Render(agent) + "\n")
		if r.ConfigLabel != "" {
			b.WriteString(stMuted.Render("CONFIG ") + stSub.Render(wrapText(r.ConfigLabel, max(w-7, 12))) + "\n")
		}
		if r.Enabled {
			b.WriteString(pill("● enabled", cMint, cMintBg))
		} else {
			b.WriteString(softPill("○ disabled", cOffFg, cOffBg))
		}
		if isDSHMCP(r) && m.isWhiteMCP(r.Name) {
			b.WriteString(" " + pill("★ always", cAmber, cAmberBg))
		}
		b.WriteString("\n\n")
		tools := "unknown"
		if r.Tools != nil {
			tools = fmt.Sprintf("%d tools", *r.Tools)
		}
		tok := "unmeasured"
		if r.Tokens != nil {
			tok = fmt.Sprintf("%s tok/req", comma(int(*r.Tokens)))
		}
		b.WriteString(stMuted.Render("TOOLS  ") + stSub.Render(tools) + "\n")
		b.WriteString(stMuted.Render("COST   ") + stValue.Render(tok) + "\n")
		if canToggleMCP(r) {
			b.WriteString("\n" + stMuted.Render(wrapText("Toggle writes mcp_manager.json; restart DSH to apply.", w)))
		} else {
			b.WriteString("\n" + stMuted.Render(wrapText("Read-only here. Edit "+r.ConfigLabel+" in "+agent+".", w)))
		}

	case vUsage:
		b.WriteString(stTitle.Render("Transcript telemetry") + "\n")
		b.WriteString(softPill("window: "+m.usage.Window, cTeal, cMintBg) + "\n\n")
		total := 0
		for _, v := range m.usage.Counts {
			total += v
		}
		b.WriteString(stMuted.Render("CALLS  ") + stValue.Render(comma(total)) + "\n")
		b.WriteString(stMuted.Render("SKILLS ") + stValue.Render(fmt.Sprint(len(m.usage.Counts))) + "\n\n")
		b.WriteString(stMuted.Render(wrapText("Counts explicit skill tool invocations across DSH, Claude, and OMP logs.", w)))

	case vAgents:
		if len(m.agents.Agents) == 0 || m.cursor >= len(m.agents.Agents) {
			return stMuted.Render("Select an agent")
		}
		a := m.agents.Agents[m.cursor]
		b.WriteString(stTitle.Render(truncate(a.Name, w)) + "\n")
		if a.Manager != "" {
			b.WriteString(softPill(a.Manager, cViolet, cViolBg) + "\n")
		} else {
			b.WriteString(softPill("config only", cOffFg, cOffBg) + "\n\n")
		}
		b.WriteString("\n" + stMuted.Render("SKILLS ") + stValue.Render(fmt.Sprint(a.Skills)) +
			stMuted.Render("  MCP ") + stValue.Render(fmt.Sprint(a.MCP)) + "\n")
		if a.Version != "" {
			b.WriteString(stMuted.Render("VERSION\n") + stSub.Render(wrapText(a.Version, w)) + "\n")
		}
		if a.Home != "" {
			b.WriteString("\n" + stMuted.Render("CONFIG DIR  ") + softPill("o", cText, cKeyBg) + "\n")
			b.WriteString(stSub.Render(wrapText(a.Home, w)) + "\n")
		} else {
			b.WriteString("\n" + stMuted.Render("CONFIG DIR  none found") + "\n")
		}
		if len(a.SkillRoots) > 0 {
			b.WriteString("\n" + stMuted.Render("SKILL DIRS  ") + softPill("O", cText, cKeyBg) + "\n")
			for _, r := range a.SkillRoots[:min(len(a.SkillRoots), 3)] {
				b.WriteString(stSub.Render(wrapText(r, w)) + "\n")
			}
		} else {
			b.WriteString("\n" + stMuted.Render("SKILL DIRS  none found") + "\n")
		}
		if a.Binary != "" {
			b.WriteString("\n" + stMuted.Render("BINARY\n") + stSub.Render(wrapText(a.Binary, w)) + "\n")
		} else {
			b.WriteString("\n" + stMuted.Render(wrapText("Detected from its config directory; the command is not on PATH.", w)) + "\n")
		}
		b.WriteString("\n" + stRule.Render(strings.Repeat("─", w)) + "\n")
		b.WriteString(stMuted.Render(wrapText("o opens the config dir in your file manager, O the first skill dir, c copies the path.", w)))

	case vSession:
		names := make([]string, 0, len(m.preview.Agents))
		for n := range m.preview.Agents {
			names = append(names, n)
		}
		sort.Strings(names)
		if len(names) == 0 {
			return stMuted.Render("Press u to load the session preview")
		}
		a := m.preview.Agents[names[min(m.cursor, len(names)-1)]]
		b.WriteString(stTitle.Render(names[min(m.cursor, len(names)-1)]) + "\n")
		b.WriteString(softPill("catalog only at start", cMint, cMintBg) + "\n\n")
		mcp := 0
		if a.MCP != nil {
			mcp = a.MCP.Tokens
		}
		b.WriteString(stMuted.Render("SKILL LINES ") + stValue.Render(comma(a.CatalogTokens-mcp)+" tok") + "\n")
		b.WriteString(stMuted.Render("MCP SCHEMA  ") + stValue.Render(comma(mcp)+" tok") + "\n")
		b.WriteString(stMuted.Render("TOTAL       ") + stValue.Render(comma(a.CatalogTokens)+" tok") + "\n\n")
		b.WriteString(stMuted.Render(wrapText("Sent once at chat start, then reused from cache on every following turn.", w)))

	case vVersions:
		names := m.orderedVersions()
		if len(names) == 0 {
			return stMuted.Render("Press r to check upstream")
		}
		n := names[min(m.cursor, len(names)-1)]
		it := m.versions.Items[n]
		b.WriteString(stTitle.Render(truncate(n, w)) + "\n")
		switch it.Status {
		case "current":
			b.WriteString(pill("current", cMint, cMintBg))
		case "outdated":
			b.WriteString(pill("outdated", cRose, cRoseBg))
		default:
			b.WriteString(pill(it.Status, cAmber, cAmberBg))
		}
		b.WriteString("\n\n")
		src := "-"
		if it.Source != nil {
			src = *it.Source
		}
		b.WriteString(stMuted.Render("SOURCE ") + stSub.Render(truncate(src, max(w-8, 10))) + "\n")
		if it.Pinned != "" || it.Head != "" {
			if it.Pinned != "" {
				b.WriteString(stMuted.Render("PINNED ") + stSub.Render(it.Pinned) + "\n")
			}
			if it.Head != "" {
				b.WriteString(stMuted.Render("HEAD   ") + stSub.Render(it.Head) + "\n")
			}
		}
		if it.Note != "" {
			b.WriteString("\n" + stMuted.Render(wrapText(it.Note, w)) + "\n")
		}
		b.WriteString("\n" + stRule.Render(strings.Repeat("─", w)) + "\n")
		b.WriteString(stMuted.Render(wrapText("Upstream is checked through the GitHub API and cached for 6 hours. Press r to force a recheck.", w)))

	case vHelp:
		b.WriteString(stTitle.Render("Storage & engine") + "\n\n")
		b.WriteString(stMuted.Render("LIBRARY") + "\n" + stSub.Render("~/.agents/library/skills") + "\n")
		b.WriteString(stMuted.Render("PROFILES") + "\n" + stSub.Render("~/.agents/skill-profiles/") + "\n")
		b.WriteString(stMuted.Render("STATE") + "\n" + stSub.Render("~/.agents/skill-state.json") + "\n")
	}
	return b.String()
}

// overview renders the bottom-right telemetry card: prompt budget, MCP load, and sparkline.
func (m model) overviewBody(w, innerH int) string {
	if m.overview == overviewConnect {
		return m.overviewConnect(w, innerH)
	}
	return m.overviewBudget(w, innerH)
}

// overviewConnect answers "what is wired into this repo": the MCP servers that
// answered a toggle, and the skills linked into this repository, grouped by the
// root they live in. Library-only skills stay out, since they cost nothing here.
func (m model) overviewConnect(w, innerH int) string {
	rule := stRule.Render(strings.Repeat("─", max(w, 8)))

	var b strings.Builder
	on := 0
	agents := map[string]bool{}
	for _, r := range m.mcp {
		if r.Enabled {
			on++
		}
		if r.Agent != "" {
			agents[r.Agent] = true
		}
	}
	b.WriteString(stMuted.Render("MCP CONNECTED ") + stValue.Render(fmt.Sprint(on)) + "\n")
	for _, r := range m.mcp {
		if !r.Enabled {
			continue
		}
		tools := ""
		if r.Tools != nil {
			tools = fmt.Sprintf("%d tools", *r.Tools)
		}
		label := r.Name
		if r.AgentName != "" {
			label = r.AgentName + " · " + r.Name
		}
		tag := lipgloss.NewStyle().Foreground(cMint).Render("● ")
		b.WriteString(tag + stSub.Render(truncate(label, max(w-14, 8))) +
			" " + stMuted.Render(truncate(tools, 9)) + "\n")
	}
	if on == 0 {
		b.WriteString(stMuted.Render("none enabled") + "\n")
	}
	b.WriteString(stMuted.Render(truncate(fmt.Sprintf("user configs · %d agents", max(len(agents), 1)), w)) + "\n")

	// Skills linked into this repository only, grouped by project root.
	byRoot := map[string][]string{}
	var roots []string
	for _, s := range m.skills {
		for _, root := range s.Project {
			if _, seen := byRoot[root]; !seen {
				roots = append(roots, root)
			}
			byRoot[root] = append(byRoot[root], s.Name)
		}
	}
	sort.Strings(roots)

	// Count skills once: a skill linked into four roots is still one skill, and the
	// panel on the left counts it once too.
	unique := map[string]bool{}
	both := 0
	links := 0
	for _, names := range byRoot {
		links += len(names)
		for _, n := range names {
			unique[n] = true
		}
	}
	for n := range unique {
		for _, s := range m.skills {
			if s.Name == n && (s.Scope == "both" || s.Scope == "global") {
				both++
				break
			}
		}
	}
	b.WriteString("\n" + rule + "\n")
	b.WriteString(stMuted.Render("ATTACHED HERE ") + stValue.Render(fmt.Sprint(len(unique))))
	if both > 0 {
		b.WriteString(stMuted.Render(fmt.Sprintf(" · %d also global", both)))
	}
	b.WriteString(stMuted.Render(fmt.Sprintf(" · %d links", links)) + "\n")
	if len(roots) == 0 {
		b.WriteString(stMuted.Render("nothing attached to this repo") + "\n")
		b.WriteString(stMuted.Render("press a on a skill to attach") + "\n")
		return b.String()
	}
	budget := max(innerH-8, 2)
	shown := 0
	for _, root := range roots {
		names := byRoot[root]
		sort.Strings(names)
		if shown >= budget {
			break
		}
		tag := agentTag(m.agents.Agents, root)
		head := "◉ " + root
		if tag != "" {
			head += "  " + tag
		}
		b.WriteString(lipgloss.NewStyle().Foreground(cTeal).Render(truncate(head, w+8)) + "\n")
		shown++
		for i, name := range names {
			if shown >= budget {
				b.WriteString(stMuted.Render(fmt.Sprintf("  +%d more", len(names)-i)) + "\n")
				break
			}
			conn := "├─ "
			if i == len(names)-1 {
				conn = "╰─ "
			}
			b.WriteString(stRule.Render(conn) + stSub.Render(truncate(name, max(w-5, 6))) + "\n")
			shown++
		}
	}
	return b.String()
}

func (m model) overviewBudget(w, innerH int) string {
	barW := max(min(w-1, 24), 10)
	rule := stRule.Render(strings.Repeat("─", max(w, 8)))

	globalTokens, globalCount := 0, 0
	for _, s := range m.skills {
		if s.Scope == "global" || s.Scope == "both" {
			globalCount++
			globalTokens += (s.Bytes + 3) / 4
		}
	}
	mcpOn, mcpTotal, mcpTok := 0, 0, 0
	for _, r := range m.mcp {
		if !isDSHMCP(r) {
			continue
		}
		mcpTotal++
		if r.Enabled {
			mcpOn++
			if r.Tokens != nil {
				mcpTok += int(*r.Tokens)
			}
		}
	}

	var b strings.Builder
	b.WriteString(stMuted.Render("SKILL CATALOG") + "\n")
	b.WriteString(stValue.Render(fmt.Sprintf("%s tok", comma(globalTokens))) +
		stMuted.Render(fmt.Sprintf(" · %d global", globalCount)) + "\n")
	b.WriteString(bar(globalTokens, budgetScale(globalTokens), barW, cMint) + "\n")
	b.WriteString(rule + "\n")

	b.WriteString(stMuted.Render("DSH MCP SCHEMAS") + "\n")
	b.WriteString(stValue.Render(fmt.Sprintf("%s tok", comma(mcpTok))) +
		stMuted.Render(fmt.Sprintf(" · %d/%d on", mcpOn, mcpTotal)) + "\n")
	b.WriteString(bar(mcpTok, budgetScale(mcpTok), barW, cAccent) + "\n")

	if len(m.usage.Counts) > 0 && innerH >= 10 {
		series := make([]int, 0, len(m.usage.Counts))
		for _, v := range m.usage.Counts {
			series = append(series, v)
		}
		sort.Sort(sort.Reverse(sort.IntSlice(series)))
		if len(series) > barW {
			series = series[:barW]
		}
		b.WriteString(rule + "\n")
		b.WriteString(stMuted.Render("ACTIVITY") + "\n")
		b.WriteString(sparkline(series, barW, cTeal) + "\n")
	}
	return b.String()
}

func (m model) footerBar(w int, hints string) string {
	w = max(w, 1)
	if m.typing {
		lead := pill("filter", cCanvas, cAccent) + " "
		room := w - lipgloss.Width(lead)
		if room < 1 {
			return truncate(lead, w)
		}
		// The input scrolls inside its own box, so a long query never pushes the
		// footer past the window edge. Keep two cells for the cursor and the
		// overflow window's extra rune.
		m.search.Width = max(room-lipgloss.Width(m.search.Prompt)-2, 1)
		m.search.SetCursor(m.search.Position())
		return lead + m.search.View()
	}
	if m.confirm != "" {
		lead := pill("confirm", cAmber, cAmberBg) + " " +
			lipgloss.NewStyle().Foreground(cText).Background(cCanvas).Render(m.confirm) + "   "
		room := w - lipgloss.Width(lead)
		if room < lipgloss.Width(softPill("y", cText, cKeyBg)) {
			return truncate(lead, w)
		}
		return lead + keyHints(room, "y", "apply", "n", "cancel")
	}
	return keyHints(w, strings.Fields(hints)...)
}

func (m model) screen(contentW, innerH int) (title, right, bottomRight, body, hints string) {
	switch m.v {
	case vHelp:
		return "keys & shortcuts", "", "", m.helpBody(contentW),
			"tab next-view   1-5 jump   esc back   q quit"
	case vProfiles:
		return "profiles", "enter applies to repo", "", m.profileBody(contentW),
			"enter apply   j/k move   tab view   1-5 jump   q quit"
	case vMCP:
		return "mcp servers", "DSH restart after toggle · others read-only", "", m.mcpBody(contentW),
			"space toggle (DSH)   ! always DSH   j/k move   tab view   1-5 jump   q quit"
	case vUsage:
		return "skill usage", m.usage.Window + " · skill tool calls", "", m.usageBody(contentW, innerH),
			"j/k move   u rescan   tab view   1-7 jump   q quit"
	case vSession:
		return "session preview", "what each agent sends at chat start", "", m.sessionBody(contentW, innerH),
			"j/k agent   u refresh   tab view   1-7 jump   q quit"
	case vAgents:
		return "installed agents", "enter shows the skills it reads", "", m.agentsBody(contentW, innerH),
			"j/k move   enter its skills   o config dir   O skill dir   c copy   q quit"
	case vVersions:
		v := m.versions
		return "skill versions", fmt.Sprintf("%d current · %d outdated", v.Counts["current"], v.Counts["outdated"]),
			"", m.versionsBody(contentW, innerH),
			"j/k move   r recheck upstream   tab view   1-7 jump   q quit"
	}
	rows := m.skillRows()
	body, br := m.skillBody(rows, contentW, innerH)
	on, off := m.skillCounts(rows)
	head := fmt.Sprintf("%d on · %d off · %d shown", on, off, m.skillRowCount(rows))
	if m.scope != "" {
		// A filter hides the other scopes, so show how many exist in total. Without
		// this, "4 shown" reads as "only 4 attached to this repository".
		attached := map[string]bool{}
		for _, s := range m.skills {
			if len(s.Project) > 0 {
				attached[s.Name] = true
			}
		}
		head = fmt.Sprintf("scope %s · %d shown of %d attached", m.scope, m.skillRowCount(rows), len(attached))
	}
	if m.agent != "" {
		head = fmt.Sprintf("agent %s · %d shown", m.agent, m.skillRowCount(rows))
	}
	if n := len(m.staged); n > 0 {
		head += fmt.Sprintf(" · %d staged", n)
	}
	return "skills", head, br, body,
		"enter fold   t group   o overview   T tree   i roots   space stage   S sync   D discard   ? keys"
}

// skillRowCount is how many rows are skills rather than group headers.
func (m model) skillRowCount(rows []treeRow) int {
	n := 0
	for _, r := range rows {
		if !r.isGroup {
			n++
		}
	}
	return n
}

// skillCounts tallies the same row slice the list renders, so the title and the
// scroll counter cannot describe different lists.
func (m model) skillCounts(rows []treeRow) (on, off int) {
	for _, r := range rows {
		if r.isGroup {
			continue
		}
		switch scopeKey(m, r.skill.Scope) {
		case "global", "project", "both":
			on++
		case "off":
			off++
		}
	}
	return on, off
}

func (m model) skillBody(rows []treeRow, contentW, innerH int) (string, string) {
	if len(rows) == 0 {
		return "\n" + stSub.Render("No skills match filter. Press esc to reset."), "0 / 0"
	}

	extra := 0
	if len(m.staged) > 0 {
		extra++
	}
	if m.group == groupFlat {
		extra += 2
	}
	limit := max(innerH-2-extra, 1)
	offset := m.offset
	if m.cursor < offset {
		offset = m.cursor
	}
	if m.cursor >= offset+limit {
		offset = m.cursor - limit + 1
	}

	maxTok := 1
	for _, r := range rows {
		if t := catalogCostOf(r.skill); t > maxTok {
			maxTok = t
		}
	}

	innerMax := max(contentW-2, 20)
	const (
		curW = 2 // "❯ " or "  "
		sufW = 2 // " ◉" or " ↪" after the name
		tokW = 6 // " 21.8k"
	)
	barW := 10
	if innerMax < 54 {
		barW = 0
	} else if innerMax < 64 {
		barW = 7
	}
	// Agent tags name the roots a skill is linked into, so the list says where it
	// lives instead of only that it exists.
	tagsMax := 0
	for _, r := range rows {
		if r.isGroup {
			continue
		}
		if n := lipgloss.Width(folderLabel(m.folderCount(r.skill))); n > tagsMax {
			tagsMax = n
		}
	}
	tagsW := 0
	if innerMax >= 52 && tagsMax > 0 {
		tagsW = min(tagsMax+1, 17)
		// Names and the agents that own them matter more than the meter.
		barW = 0
	}

	fixed := curW + sufW + tokW + 2 + tagsW
	if barW > 0 {
		fixed += barW + 1
	}
	nameW := max(innerMax-fixed, 12)

	hdr := "  " + padRight("SKILL", nameW)
	if tagsW > 0 {
		hdr += padRight("AGENTS", tagsW)
	}
	if barW > 0 {
		hdr += " " + padRight("COST", barW+1+tokW)
	} else {
		hdr += " " + fmt.Sprintf("%*s", tokW, "COST")
	}
	hdr = truncate(hdr, innerMax)

	var b strings.Builder
	b.WriteString(stMuted.Render(hdr) + "\n")
	b.WriteString(stRule.Render(strings.Repeat("─", contentW)) + "\n")
	if n := len(m.staged); n > 0 {
		line := softPill(fmt.Sprintf("%d staged", n), cAmber, cAmberBg) + " " +
			keyPill("S", "sync") + " " + keyPill("D", "discard")
		b.WriteString(truncate(line, contentW) + "\n")
	}

	end := min(offset+limit, len(rows))
	for i := offset; i < end; i++ {
		r := rows[i]
		selected := i == m.cursor && m.focus == fMain
		rowBg := cCanvas
		if selected {
			rowBg = cRowSel
		}
		sp := lipgloss.NewStyle().Background(rowBg).Render(" ")
		cur := lipgloss.NewStyle().Background(rowBg).Render("  ")
		if selected {
			cur = lipgloss.NewStyle().Foreground(cAccent).Background(rowBg).Bold(true).Render("❯ ")
		}

		if r.isGroup {
			label := lipgloss.NewStyle().Background(rowBg).Foreground(cText).Bold(true)
			count := lipgloss.NewStyle().Background(rowBg).Foreground(cMuted)
			total := 0
			if r.kind == 0 {
				for _, s := range rows {
					if s.isGroup || scopeKey(m, s.skill.Scope) != r.group {
						continue
					}
					total += catalogCostOf(s.skill)
				}
			}
			cnt := ""
			if r.kind == 0 {
				cnt = fmt.Sprintf("%d skill%s (%s)", r.count, plural(r.count), humanCost(total))
			}
			if r.kind == 1 {
				cnt = fmt.Sprintf("%d skill%s", r.count, plural(r.count))
			}
			skillInnerW := curW + nameW + 2 + tokW
			if tagsW > 0 {
				skillInnerW += tagsW
			}
			if barW > 0 {
				skillInnerW += barW + 1
			}
			indentCell := lipgloss.NewStyle().Background(rowBg).Foreground(cRule).Render(r.indent)
			// Every child of a group spends its connector columns before the
			// header text gets a share, or the row runs past its column budget.
			curWid := lipgloss.Width(cur)
			indentW := lipgloss.Width(r.indent)
			budget := func() int {
				return max(skillInnerW-curWid-indentW-lipgloss.Width(cnt)-1, 1)
			}
			var headCell string
			headW := 0
			if r.kind == 0 && r.group == "project" && m.repo != "" {
				// The header names the real folder set on disk, the same string the
				// Desktop page uses: ~/repo/{.agents, .claude}/skills.
				plain := m.projectPathLabel()
				if lipgloss.Width(plain) > budget() {
					plain = truncate(plain, budget())
				}
				headCell = stMuted.Render(plain)
				headW = lipgloss.Width(plain)
			} else {
				labelText := r.group
				if r.kind == 1 {
					labelText = strings.TrimPrefix(r.group, "owner:")
				}
				head := truncate(labelText, budget())
				// A scope section is coloured like its rows, so "global" reads green
				// and "off" reads grey.
				switch {
				case r.kind == 0:
					fg, _ := scopeColors(r.group)
					headCell = lipgloss.NewStyle().Background(rowBg).Foreground(fg).
						Bold(true).Render(head)
				case r.kind == 1:
					// A collection reads as a heading, like it did before nesting.
					headCell = lipgloss.NewStyle().Background(rowBg).Foreground(cText).
						Render(head)
				default:
					headCell = label.Render(head)
				}
				headW = lipgloss.Width(head)
			}
			gap := skillInnerW - curWid - indentW - headW - lipgloss.Width(cnt)
			inner := cur + indentCell + headCell +
				lipgloss.NewStyle().Background(rowBg).Render(strings.Repeat(" ", max(gap, 1))) +
				count.Render(cnt)
			if selected {
				b.WriteString(selectedRow(inner, contentW) + "\n")
			} else {
				b.WriteString(" " + inner + "\n")
			}
			continue
		}

		s := r.skill
		// One mark after the name says what the row is. The mark is the pin in
		// Flat mode, so it is always drawn there and never guessed from scope.
		kind := kindOf(s)
		mark := kind
		suffix := " " + kindGlyph(mark)
		suffixFg := kindColor(mark)
		suffixCell := lipgloss.NewStyle().Background(rowBg).Foreground(suffixFg).Render(suffix)

		guide := r.indent
		nameAvail := max(nameW-lipgloss.Width(guide)-sufW, 8)
		star := ""
		if s.Favorite {
			star = "★ "
			nameAvail = max(nameAvail-2, 8)
		}
		if tagsW > 0 {
			nameAvail = max(nameAvail-1, 8)
		}
		var nameCell string
		if s.Whitelisted && nameAvail >= 18 {
			pin := rowPill("always", cAmber, cAmberBg, rowBg, true)
			textW := max(nameAvail-lipgloss.Width(pin)-1, 6)
			ns := lipgloss.NewStyle().Foreground(cText).Background(rowBg)
			if selected {
				ns = ns.Bold(true)
			}
			line := ""
			if guide != "" {
				line = lipgloss.NewStyle().Background(rowBg).Foreground(cRule).Render(guide)
			}
			nameCell = line + ns.Render(padRight(s.Name, textW)) + suffixCell + sp + pin
		} else {
			ns := lipgloss.NewStyle().Background(rowBg)
			switch {
			case selected:
				ns = ns.Foreground(cText).Bold(true)
			case s.Scope == "global" || s.Scope == "both":
				ns = ns.Foreground(cText)
			default:
				ns = ns.Foreground(cSubtext)
			}
			line := ""
			if guide != "" {
				line = lipgloss.NewStyle().Background(rowBg).Foreground(cRule).Render(guide)
			}
			starCell := lipgloss.NewStyle().Background(rowBg).Foreground(cAmber).Render(star)
			nameCell = line + starCell + ns.Render(padRight(s.Name, nameAvail)) + suffixCell
		}

		tagsCell := ""
		if tagsW > 0 {
			label := truncate(folderLabel(m.folderCount(s)), tagsW-1)
			tagsCell = lipgloss.NewStyle().Background(rowBg).Foreground(cViolet).
				Render(" " + padRight(label, tagsW-1))
		}

		toks := catalogCostOf(s)
		tokFg := cMuted
		if selected {
			tokFg = cText
		}
		tokStr := lipgloss.NewStyle().Foreground(tokFg).Background(rowBg).
			Render(fmt.Sprintf("%*s", tokW, humanTokens(toks)))

		barFg, _ := scopeColors(s.Scope)
		var inner string
		if barW > 0 {
			inner = cur + nameCell + tagsCell + sp +
				barOn(toks, maxTok, barW, barFg, rowBg) + sp + tokStr
		} else {
			inner = cur + nameCell + tagsCell + sp + tokStr
		}
		if selected {
			b.WriteString(selectedRow(inner, contentW) + "\n")
		} else {
			b.WriteString(" " + inner + "\n")
		}
	}

	if m.group == groupFlat && len(rows) > 0 {
		for _, line := range flatLegend() {
			b.WriteString(stMuted.Render(truncate(line, contentW)) + "\n")
		}
	}
	scroll := fmt.Sprintf("%d–%d / %d", offset+1, end, len(rows))
	return b.String(), scroll
}

// flatLegend explains the four marks a flat row can carry. Two lines keep it
// readable inside a narrow list panel.
func flatLegend() []string {
	item := func(glyph string, fg lipgloss.Color, word string) string {
		return lipgloss.NewStyle().Foreground(fg).Render(glyph) + " " + stMuted.Render(word)
	}
	return []string{
		item("◉", cMint, "global and project") + "   " + item("○", cAmber, "only in project"),
		item("↪", cTeal, "link to library") + "   " + item("◉", cRose, "duplicate copies"),
	}
}

// skillTreeBody is the Skill tree tab: the same skills as the list, grouped by
// agent root, with a rounded elbow per child. The suffix is the source of truth.
func (m model) skillTreeBody(w int, scope string) string {
	var lines []string
	insp := stMuted.Render("Inspector")
	tree := stTitle.Render("Skill tree")
	if !m.treePanel {
		insp = stTitle.Render("Inspector")
		tree = stMuted.Render("Skill tree")
	}
	lines = append(lines, insp+stMuted.Render("  |  ")+tree+stMuted.Render("  T"))
	roots := m.knownRoots(scope)
	shown := 0
	for _, root := range roots {
		var kids []Skill
		for _, s := range m.skills {
			if scopeKey(m, s.Scope) != scope {
				continue
			}
			hit := false
			if scope == "project" {
				for _, p := range s.Project {
					if p == root {
						hit = true
					}
				}
			} else {
				for _, g := range s.Global {
					if g == root {
						hit = true
					}
				}
			}
			if hit {
				kids = append(kids, s)
			}
		}
		if len(kids) == 0 {
			continue
		}
		sort.Slice(kids, func(i, j int) bool { return kids[i].Name < kids[j].Name })
		lines = append(lines, "", stSub.Render(truncate(shortPath(root), w)))
		for i, s := range kids {
			branch := "├─ "
			if i == len(kids)-1 {
				branch = "╰─ "
			}
			kind := kindOf(s)
			if kind == "global" && storageKind(s) == "link" {
				kind = "link"
			}
			glyph, fg := "▣", cMint
			switch kind {
			case "link", "both":
				glyph, fg = "↪", cTeal
			case "dupe":
				glyph, fg = "●", cRose
			case "global":
				glyph, fg = "●", cMint
			case "off":
				glyph, fg = "○", cMuted
			}
			row := stMuted.Render("  "+branch) + stSub.Render(truncate(s.Name, max(w-8, 10))) +
				" " + lipgloss.NewStyle().Foreground(fg).Render(glyph)
			lines = append(lines, row)
			shown++
		}
	}
	if shown == 0 {
		lines = append(lines, "", stMuted.Render("No linked skills in this scope."))
	}
	lines = append(lines, "",
		stMuted.Render("▣ source folder"),
		stMuted.Render("↪ link to library"),
		stMuted.Render("● duplicate data"),
		stMuted.Render("○ off or archived"))
	return strings.Join(lines, "\n")
}

func (m model) profileBody(contentW int) string {
	if len(m.profiles) == 0 {
		return "\n" + stSub.Render("No profiles found under ~/.agents/skill-profiles/")
	}
	maxG := 1
	for _, p := range m.profiles {
		if len(p.Global) > maxG {
			maxG = len(p.Global)
		}
	}

	hdr := "   " + padRight("PROFILE", 14) + " " + padRight("GLOBALS", 16) + " " + "PROJECT / MCP"
	var b strings.Builder
	b.WriteString(stMuted.Render(hdr) + "\n")
	b.WriteString(stRule.Render(strings.Repeat("─", contentW)) + "\n")

	for i, p := range m.profiles {
		selected := i == m.cursor && m.focus == fMain
		rowBg := cCanvas
		if selected {
			rowBg = cRowSel
		}
		sp := lipgloss.NewStyle().Background(rowBg).Render(" ")
		cur := lipgloss.NewStyle().Background(rowBg).Render("  ")
		if selected {
			cur = lipgloss.NewStyle().Foreground(cAccent).Background(rowBg).Bold(true).Render("❯ ")
		}

		ns := lipgloss.NewStyle().Background(rowBg)
		switch {
		case p.Active:
			ns = ns.Foreground(cMint).Bold(true)
		case selected:
			ns = ns.Foreground(cText).Bold(true)
		default:
			ns = ns.Foreground(cText)
		}
		nameStr := ns.Render(padRight(p.Name, 14))
		meter := barOn(len(p.Global), maxG, 12, cAccent, rowBg) + sp +
			lipgloss.NewStyle().Foreground(cSubtext).Background(rowBg).Render(fmt.Sprintf("%2d", len(p.Global)))
		meta := lipgloss.NewStyle().Foreground(cMuted).Background(rowBg).
			Render(fmt.Sprintf("   %d proj · %d mcp", len(p.Project), len(p.MCP)))
		inner := cur + nameStr + sp + meter + meta
		if p.Active {
			inner += sp + sp + rowPill("● active", cMint, cMintBg, rowBg, true)
		}
		if selected {
			b.WriteString(selectedRow(inner, contentW) + "\n")
		} else {
			b.WriteString(" " + inner + "\n")
		}
		if p.Description != "" {
			b.WriteString("     " + stSub.Render(truncate(p.Description, max(contentW-5, 20))) + "\n")
		}
		b.WriteString("\n")
	}
	return b.String()
}

func (m model) mcpBody(contentW int) string {
	if len(m.mcp) == 0 {
		return "\n" + stSub.Render("No MCP configs found for any installed agent")
	}
	maxTok := 1
	for _, r := range m.mcp {
		if r.Tokens != nil && int(*r.Tokens) > maxTok {
			maxTok = int(*r.Tokens)
		}
	}

	innerMax := max(contentW-2, 20)
	const (
		curW   = 2
		stateW = 5 //  + "on " / "off" + 
		toolsW = 5
		tokW   = 10
	)
	barW := 10
	if innerMax < 58 {
		barW = 0
	}
	fixed := curW + stateW + 1 + toolsW + 1 + tokW + 1
	if barW > 0 {
		fixed += barW + 1
	}
	nameW := max(innerMax-fixed, 12)

	hdr := "   " + padRight("STATE", stateW) + " " + padRight("SERVER", nameW) + " " +
		fmt.Sprintf("%*s", toolsW, "TOOLS") + " "
	if barW > 0 {
		hdr += padRight("SCHEMA COST", barW+1+tokW)
	} else {
		hdr += fmt.Sprintf("%*s", tokW, "TOKENS")
	}

	var b strings.Builder
	b.WriteString(stMuted.Render(hdr) + "\n")
	b.WriteString(stRule.Render(strings.Repeat("─", contentW)) + "\n")

	lastAgent := "\x00"
	for i, r := range m.mcp {
		if r.Agent != lastAgent {
			if i > 0 {
				b.WriteString("\n")
			}
			on, total := 0, 0
			for _, x := range m.mcp {
				if x.Agent != r.Agent {
					continue
				}
				total++
				if x.Enabled {
					on++
				}
			}
			name := r.AgentName
			if name == "" {
				name = "DSH"
			}
			mode := "read-only"
			if canToggleMCP(r) {
				mode = "switchable"
			}
			head := fmt.Sprintf("%s  ·  %d/%d on  ·  %s  ·  %s", name, on, total, r.ConfigLabel, mode)
			b.WriteString(stSub.Render(truncate(head, contentW)) + "\n")
			lastAgent = r.Agent
		}
		selected := i == m.cursor && m.focus == fMain
		rowBg := cCanvas
		if selected {
			rowBg = cRowSel
		}
		sp := lipgloss.NewStyle().Background(rowBg).Render(" ")
		cur := lipgloss.NewStyle().Background(rowBg).Render("  ")
		if selected {
			cur = lipgloss.NewStyle().Foreground(cAccent).Background(rowBg).Bold(true).Render("❯ ")
		}

		stateStr := rowPill("off", cOffFg, cOffBg, rowBg, true)
		barCol := cMuted
		if r.Enabled {
			stateStr = rowPill("on ", cMint, cMintBg, rowBg, true)
			barCol = cMint
		}

		var nameCell string
		if isDSHMCP(r) && m.isWhiteMCP(r.Name) && nameW >= 18 {
			pin := rowPill("always", cAmber, cAmberBg, rowBg, true)
			textW := max(nameW-lipgloss.Width(pin)-1, 6)
			ns := lipgloss.NewStyle().Foreground(cText).Background(rowBg)
			if selected {
				ns = ns.Bold(true)
			}
			nameCell = ns.Render(padRight(r.Name, textW)) + sp + pin
		} else {
			ns := lipgloss.NewStyle().Background(rowBg)
			switch {
			case selected:
				ns = ns.Foreground(cText).Bold(true)
			case r.Enabled:
				ns = ns.Foreground(cText)
			default:
				ns = ns.Foreground(cSubtext)
			}
			nameCell = ns.Render(padRight(r.Name, nameW))
		}

		toolsStr := fmt.Sprintf("%*s", toolsW, "-")
		if r.Tools != nil {
			toolsStr = fmt.Sprintf("%*d", toolsW, *r.Tools)
		}
		tok := 0
		tokStr := fmt.Sprintf("%*s", tokW, "-")
		if r.Tokens != nil {
			tok = int(*r.Tokens)
			tokStr = fmt.Sprintf("%*s", tokW, comma(tok)+" tok")
		}

		tStyle := lipgloss.NewStyle().Foreground(cSubtext).Background(rowBg)
		var inner string
		if barW > 0 {
			inner = cur + stateStr + sp + nameCell + sp + tStyle.Render(toolsStr) + sp +
				barOn(tok, maxTok, barW, barCol, rowBg) + sp + tStyle.Render(tokStr)
		} else {
			inner = cur + stateStr + sp + nameCell + sp + tStyle.Render(toolsStr) + sp + tStyle.Render(tokStr)
		}
		if selected {
			b.WriteString(selectedRow(inner, contentW) + "\n")
		} else {
			b.WriteString(" " + inner + "\n")
		}
	}
	b.WriteString("\n" + stMuted.Render(wrapText("Tools and schema cost come from DSH sessions only. Other agents are shown read-only from their own configs.", contentW)) + "\n")
	return b.String()
}

func (m model) usageBody(contentW, innerH int) string {
	type kv struct {
		k string
		v int
	}
	list := make([]kv, 0, len(m.usage.Counts))
	for k, v := range m.usage.Counts {
		list = append(list, kv{k, v})
	}
	sort.Slice(list, func(i, j int) bool {
		if list[i].v != list[j].v {
			return list[i].v > list[j].v
		}
		return list[i].k < list[j].k
	})
	if len(list) == 0 {
		return "\n" + stSub.Render("No skill invocations recorded in recent transcripts.")
	}

	limit := max(innerH-2, 1)
	maxV := list[0].v
	innerMax := max(contentW-2, 20)
	barW := min(max(innerMax-32, 8), 22)
	nameW := max(innerMax-barW-8, 14)

	hdr := "   " + padRight("SKILL", nameW) + " " + padRight("CALLS", barW+6)
	var b strings.Builder
	b.WriteString(stMuted.Render(hdr) + "\n")
	b.WriteString(stRule.Render(strings.Repeat("─", contentW)) + "\n")

	for i := 0; i < min(len(list), limit); i++ {
		e := list[i]
		selected := i == m.cursor && m.focus == fMain
		rowBg := cCanvas
		if selected {
			rowBg = cRowSel
		}
		sp := lipgloss.NewStyle().Background(rowBg).Render(" ")
		cur := lipgloss.NewStyle().Background(rowBg).Render("  ")
		if selected {
			cur = lipgloss.NewStyle().Foreground(cAccent).Background(rowBg).Bold(true).Render("❯ ")
		}
		ns := lipgloss.NewStyle().Foreground(cText).Background(rowBg)
		if selected {
			ns = ns.Bold(true)
		}
		cnt := lipgloss.NewStyle().Foreground(cSubtext).Background(rowBg).Render(fmt.Sprintf("%4d", e.v))
		inner := cur + ns.Render(padRight(e.k, nameW)) + sp + barOn(e.v, maxV, barW, cTeal, rowBg) + sp + cnt
		if selected {
			b.WriteString(selectedRow(inner, contentW) + "\n")
		} else {
			b.WriteString(" " + inner + "\n")
		}
	}
	return b.String()
}

func (m model) helpBody(contentW int) string {
	sections := []struct {
		title string
		rows  [][2]string
	}{
		{"NAVIGATION", [][2]string{
			{"j / k", "move cursor down / up"},
			{"h / l", "switch focus between sidebar and list"},
			{"tab", "cycle views smoothly (shift+tab reverses)"},
			{"1 - 8", "jump to Skills / Profiles / MCP / Usage / Session / Versions / Agents / Help"},
			{"f", "cycle scope filter: all, loaded, global, project, both, off, broken"},
			{"t", "cycle grouping: scope, collection, flat"},
			{"T", "switch panel: Inspector or Skill tree"},
			{"o", "overview: budget, tree, connect"},
			{"] / [", "widen or narrow the overview column"},
			{"enter", "fold or unfold a group"},
			{"/", "filter skills by name"},
			{"esc", "clear filter, close roots, back to skills"},
		}},
		{"ROW MARKS", [][2]string{
			{"◉", "global and project; red means duplicate real copies"},
			{"○", "real project folder, off, or archived"},
			{"↪", "project entry linked into the library"},
			{"●", "global; the tree tab shows whether it is a link"},
			{"◇ ◈ ✕", "pool, orphan, broken"},
		}},
		{"ACTIONS", [][2]string{
			{"space", "stage every agent root on or off"},
			{"a / d", "stage all roots on / off (no write yet)"},
			{"i", "enter the agent roots list"},
			{"space", "in roots: toggle one root"},
			{"S / D", "sync staged changes / discard them"},
			{"R", "resolve duplicate: keep the global root"},
			{"x", "archive the skill (arms confirm)"},
			{"!", "pin or unpin always-on whitelist"},
			{"*", "favorite the skill"},
			{"enter", "profiles: apply to project only"},
			{"G", "profiles: apply with global list (confirms)"},
			{"q", "quit"},
		}},
	}
	var b strings.Builder
	for _, s := range sections {
		b.WriteString(lipgloss.NewStyle().Bold(true).Foreground(cAccent).Render(s.title) + "\n")
		for _, r := range s.rows {
			key := softPill(padRight(r[0], 5), cText, cKeyBg)
			b.WriteString(" " + key + "  " + stSub.Render(truncate(r[1], max(contentW-12, 20))) + "\n")
		}
		b.WriteString("\n")
	}
	return b.String()
}

func wrapText(s string, width int) string {
	if width <= 4 || lipgloss.Width(s) <= width {
		return s
	}
	words := strings.Fields(s)
	var lines []string
	cur := ""
	for _, wd := range words {
		if cur == "" {
			cur = wd
		} else if lipgloss.Width(cur+" "+wd) <= width {
			cur += " " + wd
		} else {
			lines = append(lines, cur)
			cur = wd
		}
	}
	if cur != "" {
		lines = append(lines, cur)
	}
	return strings.Join(lines, "\n")
}

// sessionBody shows what each agent sends when a chat starts: catalog lines plus
// MCP schema, with the per-skill breakdown for the selected agent.
func (m model) sessionBody(contentW, innerH int) string {
	if len(m.preview.Agents) == 0 {
		return "\n" + stSub.Render("No preview data. Press u to refresh.")
	}
	names := make([]string, 0, len(m.preview.Agents))
	for n := range m.preview.Agents {
		names = append(names, n)
	}
	sort.Strings(names)

	maxTotal := 1
	for _, n := range names {
		if t := m.preview.Agents[n].CatalogTokens; t > maxTotal {
			maxTotal = t
		}
	}

	hdr := "   " + padRight("AGENT", 12) + " " + padRight("SKILLS", 7) + " " + "SESSION COST"
	var b strings.Builder
	b.WriteString(stMuted.Render(hdr) + "\n")
	b.WriteString(stRule.Render(strings.Repeat("─", contentW)) + "\n")

	sel := 0
	for i, n := range names {
		a := m.preview.Agents[n]
		selected := m.cursor == i && m.focus == fMain
		if selected {
			sel = i
		}
		rowBg := cCanvas
		if selected {
			rowBg = cRowSel
		}
		sp := lipgloss.NewStyle().Background(rowBg).Render(" ")
		cur := lipgloss.NewStyle().Background(rowBg).Render("  ")
		if selected {
			cur = lipgloss.NewStyle().Foreground(cAccent).Background(rowBg).Bold(true).Render("❯ ")
		}
		ns := lipgloss.NewStyle().Foreground(cText).Background(rowBg)
		if selected {
			ns = ns.Bold(true)
		}
		mcp := 0
		if a.MCP != nil {
			mcp = a.MCP.Tokens
		}
		barW := min(max(contentW-46, 8), 18)
		meter := barOn(a.CatalogTokens, maxTotal, barW, cMint, rowBg)
		inner := cur + ns.Render(padRight(n, 12)) + sp +
			lipgloss.NewStyle().Foreground(cSubtext).Background(rowBg).Render(fmt.Sprintf("%5d", len(a.Skills))) + sp +
			meter + sp + lipgloss.NewStyle().Foreground(cText).Background(rowBg).Render(comma(a.CatalogTokens)+" tok")
		if mcp > 0 {
			inner += sp + rowPill("mcp "+humanTokens(mcp), cAmber, cAmberBg, rowBg, false)
		}
		if selected {
			b.WriteString(selectedRow(inner, contentW) + "\n")
		} else {
			b.WriteString(" " + inner + "\n")
		}
	}

	// Detail for the highlighted agent: why the number is what it is.
	if len(names) > 0 {
		n := names[min(sel, len(names)-1)]
		a := m.preview.Agents[n]
		b.WriteString("\n" + stMuted.Render(strings.Repeat("─", contentW)) + "\n")
		mcp := 0
		if a.MCP != nil {
			mcp = a.MCP.Tokens
		}
		bodyTok := a.BodyTokensIfAllLoaded
		if bodyTok > 0 {
			b.WriteString(stMuted.Render("Bodies load only when invoked: ") +
				stValue.Render(comma(bodyTok)) + stMuted.Render(" tok if every skill were read") + "\n")
		}
		if a.MCP != nil {
			note := ""
			if !a.MCP.Measured {
				note = stAmberWarn("  " + a.MCP.Note)
			}
			b.WriteString(stMuted.Render("MCP schema: ") + stValue.Render(comma(mcp)) +
				stMuted.Render(fmt.Sprintf(" tok across %d servers", a.MCP.Enabled)) + note + "\n")
			parts := make([]string, 0, len(a.MCP.Servers))
			for _, s := range a.MCP.Servers {
				parts = append(parts, s.Name+" "+humanTokens(s.Tokens))
			}
			b.WriteString(stSub.Render("  "+strings.Join(parts, " · ")) + "\n")
		}
		shown := max(innerH-10, 3)
		for i, s := range a.Skills {
			if i >= shown {
				b.WriteString(stMuted.Render(fmt.Sprintf("  +%d more", len(a.Skills)-i)) + "\n")
				break
			}
			b.WriteString("  " + stSub.Render(padRight(s.Name, 24)) +
				stMuted.Render(padRight(s.Root, 24)) +
				stSub.Render(fmt.Sprintf("%4d tok", s.Catalog)) + "\n")
		}
	}
	return b.String()
}

// agentTag names the agents that read a project root. One root can serve a dozen
// agents (.agents/skills) or exactly one (.claude/skills), and that is the thing
// the tree cannot show on its own.
func agentTag(agents []AgentRow, root string) string {
	var names []string
	for _, a := range agents {
		if a.ProjectPath == root {
			names = append(names, a.Name)
		}
	}
	if len(names) == 0 {
		return ""
	}
	if len(names) <= 3 {
		short := make([]string, 0, len(names))
		for _, n := range names {
			short = append(short, strings.Fields(n)[0])
		}
		return "(" + strings.Join(short, ", ") + ")"
	}
	return fmt.Sprintf("(%d agents)", len(names))
}

// twoColumns places two blocks side by side, each padded to width. Missing lines
// on one side become blanks so both blocks end at the same row.
// humanCost renders a token count with the shortest suffix that keeps a decimal.
func humanCost(n int) string {
	switch {
	case n >= 1_000_000:
		return fmt.Sprintf("%.1fm", float64(n)/1_000_000)
	case n >= 1_000:
		return fmt.Sprintf("%.1fk", float64(n)/1_000)
	}
	return fmt.Sprint(n)
}

func plural(n int) string {
	if n == 1 {
		return ""
	}
	return "s"
}

func twoColumns(left, right string, width int) string {
	ls := strings.Split(left, "\n")
	rs := strings.Split(right, "\n")
	for len(ls) < len(rs) {
		ls = append(ls, "")
	}
	for len(rs) < len(ls) {
		rs = append(rs, "")
	}
	out := make([]string, len(ls))
	for i := range ls {
		out[i] = padRight(ls[i], width) + "  " + rs[i]
	}
	return strings.Join(out, "\n")
}

func stAmberWarn(s string) string {
	return lipgloss.NewStyle().Foreground(cAmber).Render(s)
}

// orderedVersions returns skill names ranked outdated first, so the list and the
// inspector always describe the same row.
func (m model) orderedVersions() []string {
	names := make([]string, 0, len(m.versions.Items))
	for n := range m.versions.Items {
		names = append(names, n)
	}
	rank := func(n string) int {
		switch m.versions.Items[n].Status {
		case "outdated":
			return 0
		case "unpinned", "unknown", "untracked":
			return 1
		case "local-only":
			return 2
		}
		return 3
	}
	sort.Slice(names, func(i, j int) bool {
		if rank(names[i]) != rank(names[j]) {
			return rank(names[i]) < rank(names[j])
		}
		return names[i] < names[j]
	})
	return names
}

// versionsBody lists library skills that no longer match their source repo.
func (m model) versionsBody(contentW, innerH int) string {
	if len(m.versions.Items) == 0 {
		return "\n" + stSub.Render("No version data. Press r to check upstream.")
	}
	names := m.orderedVersions()

	hdr := "   " + padRight("SKILL", 26) + " " + padRight("STATUS", 10) + " " + "SOURCE"
	var b strings.Builder
	b.WriteString(stMuted.Render(hdr) + "\n")
	b.WriteString(stRule.Render(strings.Repeat("─", contentW)) + "\n")

	limit := max(innerH-2, 3)
	for i := 0; i < min(len(names), limit); i++ {
		n := names[i]
		it := m.versions.Items[n]
		selected := i == m.cursor && m.focus == fMain
		rowBg := cCanvas
		if selected {
			rowBg = cRowSel
		}
		sp := lipgloss.NewStyle().Background(rowBg).Render(" ")
		cur := lipgloss.NewStyle().Background(rowBg).Render("  ")
		if selected {
			cur = lipgloss.NewStyle().Foreground(cAccent).Background(rowBg).Bold(true).Render("❯ ")
		}

		var pillStr string
		switch it.Status {
		case "current":
			pillStr = rowPill("current", cMint, cMintBg, rowBg, true)
		case "outdated":
			pillStr = rowPill("outdated", cRose, cRoseBg, rowBg, true)
		case "unpinned":
			pillStr = rowPill("unpinned", cAmber, cAmberBg, rowBg, true)
		case "local-only":
			pillStr = rowPill("local", cOffFg, cOffBg, rowBg, false)
		default:
			pillStr = rowPill(it.Status, cOffFg, cOffBg, rowBg, false)
		}

		ns := lipgloss.NewStyle().Foreground(cText).Background(rowBg)
		if selected {
			ns = ns.Bold(true)
		} else if it.Status == "current" {
			ns = ns.Foreground(cSubtext)
		}
		src := "-"
		if it.Source != nil {
			src = *it.Source
		}
		shown := src
		tail := ""
		if pad := max(contentW-4-26-10-2, 12); lipgloss.Width(shown) > pad {
			shown = truncate(shown, pad)
		} else if it.Note != "" && it.Status != "current" {
			tail = "  " + stMuted.Render(truncate(it.Note, max(contentW-4-26-10-2-lipgloss.Width(shown)-2, 8)))
		}
		inner := cur + ns.Render(padRight(n, 26)) + sp + pillStr + sp +
			lipgloss.NewStyle().Foreground(cSubtext).Background(rowBg).Render(shown) + tail
		if selected {
			b.WriteString(selectedRow(inner, contentW) + "\n")
		} else {
			b.WriteString(" " + inner + "\n")
		}
	}
	if len(names) > limit {
		b.WriteString(stMuted.Render(fmt.Sprintf("  +%d more (resize or filter)", len(names)-limit)) + "\n")
	}
	return b.String()
}

// agentsBody lists coding agents detected on this machine, with what each one
// loads right now. Only installed agents appear.
func (m model) agentsBody(contentW, innerH int) string {
	if len(m.agents.Agents) == 0 {
		return "\n" + stSub.Render("No coding agents detected on this machine.")
	}
	maxSkills := 1
	for _, a := range m.agents.Agents {
		if a.Skills > maxSkills {
			maxSkills = a.Skills
		}
	}
	innerMax := max(contentW-2, 20)
	// Column widths match the row layout exactly: cursor, name, manager pill,
	// skill count, load meter, version.
	const (
		curW  = 2
		nameW = 16
		mgrW  = 8 // pill label 6 plus two caps
		numW  = 6
	)
	barW := 10
	if innerMax < 62 {
		barW = 0
	}
	fixed := curW + nameW + 1 + mgrW + 1 + numW + 1
	if barW > 0 {
		fixed += barW + 1
	}
	verW := max(innerMax-fixed, 10)

	hdr := padRight("AGENT", curW+nameW) + " " + padRight("MANAGER", mgrW) + " " +
		fmt.Sprintf("%*s", numW, "SKILLS") + " "
	if barW > 0 {
		hdr += padRight("LOAD", barW) + " "
	}
	hdr += padRight("VERSION", verW)

	var b strings.Builder
	b.WriteString(stMuted.Render(hdr) + "\n")
	b.WriteString(stRule.Render(strings.Repeat("─", contentW)) + "\n")

	limit := max(innerH-2, 3)
	for i := 0; i < min(len(m.agents.Agents), limit); i++ {
		a := m.agents.Agents[i]
		selected := i == m.cursor && m.focus == fMain
		rowBg := cCanvas
		if selected {
			rowBg = cRowSel
		}
		sp := lipgloss.NewStyle().Background(rowBg).Render(" ")
		cur := lipgloss.NewStyle().Background(rowBg).Render("  ")
		if selected {
			cur = lipgloss.NewStyle().Foreground(cAccent).Background(rowBg).Bold(true).Render("❯ ")
		}
		ns := lipgloss.NewStyle().Background(rowBg).Foreground(cText)
		if selected {
			ns = ns.Bold(true)
		} else {
			ns = ns.Foreground(cSubtext)
		}
		mgr := a.Manager
		if mgr == "" {
			mgr = "-"
		}
		// Icon plus colour instead of a pill, padded to the column width.
		mgrPill := lipgloss.NewStyle().Background(rowBg).Foreground(cViolet).
			Render(padRight("▤ "+truncate(mgr, max(mgrW-3, 1)), mgrW))
		inner := cur + ns.Render(padRight(a.Name, nameW)) + sp + mgrPill + sp +
			lipgloss.NewStyle().Foreground(cText).Background(rowBg).
				Render(fmt.Sprintf("%*d", numW, a.Skills)) + sp
		if barW > 0 {
			inner += barOn(a.Skills, maxSkills, barW, cMint, rowBg) + sp
		}
		ver := a.Version
		if ver == "" {
			ver = "-"
		}
		inner += lipgloss.NewStyle().Foreground(cMuted).Background(rowBg).
			Render(padRight(truncate(ver, verW), verW))
		if selected {
			b.WriteString(selectedRow(inner, contentW) + "\n")
		} else {
			b.WriteString(" " + inner + "\n")
		}
	}
	b.WriteString(stMuted.Render(fmt.Sprintf("\n%d agents detected. Skills counted per agent root.", len(m.agents.Agents))))
	return b.String()
}

func usageCountLabel(u Usage) string {
	if len(u.Counts) == 0 {
		return "30d"
	}
	return fmt.Sprint(len(u.Counts))
}

// catalogCostOf returns the tokens a skill costs in the catalog line an agent is
// sent at session start. Falls back to a byte estimate before the preview loads.
func catalogCostOf(s Skill) int {
	if s.CatalogTokens > 0 {
		return s.CatalogTokens
	}
	return (s.Bytes + 3) / 4
}

// scopeIcon is the single glyph in front of a skill. A filled shape means the
// skill is loading right now; a hollow or tiny one means it is not.
func scopeIcon(scope string) string {
	switch scope {
	case "both":
		return "◉"
	case "global":
		return "●"
	case "project":
		return "○"
	case "pool":
		return "◇"
	case "orphan":
		return "◈"
	case "broken":
		return "✕"
	case "archived":
		return "▣"
	}
	return "·"
}

// kindGlyph is the one glyph after a skill name. It is also the Flat pin.
func kindGlyph(kind string) string {
	switch kind {
	case "both":
		return "◉"
	case "dupe":
		return "◉"
	case "source":
		return "○"
	case "link":
		return "↪"
	case "global":
		return "●"
	case "pool":
		return "◇"
	case "orphan":
		return "◈"
	case "broken":
		return "✕"
	case "archived", "off":
		return "○"
	}
	return "·"
}

func kindColor(kind string) lipgloss.Color {
	switch kind {
	case "both":
		return cMint
	case "dupe", "broken":
		return cRose
	case "source":
		return cAmber
	case "link":
		return cTeal
	case "global":
		return cMint
	case "pool", "orphan":
		return cViolet
	case "archived", "off":
		return cMuted
	}
	return cRule
}

// scopeWord is the text after the icon. No "ON" prefix: the icon already says it.
func scopeWord(scope string) string {
	switch scope {
	case "global", "project", "both", "off", "pool", "orphan", "broken", "archived":
		return scope
	}
	return scope
}

// scopeCell renders the icon plus label in exactly w columns, so every column
// after it stays aligned without a pill.
func scopeCell(scope string, rowBg lipgloss.Color, w int) string {
	fg, _ := scopeColors(scope)
	icon := lipgloss.NewStyle().Foreground(fg).Background(rowBg).Render(scopeIcon(scope))
	word := lipgloss.NewStyle().Foreground(fg).Background(rowBg).Render(scopeWord(scope))
	cell := icon + lipgloss.NewStyle().Background(rowBg).Render(" ") + word
	if gap := w - lipgloss.Width(cell); gap > 0 {
		cell += lipgloss.NewStyle().Background(rowBg).Render(strings.Repeat(" ", gap))
	}
	return cell
}

func comma(n int) string {
	s := fmt.Sprint(n)
	if len(s) <= 3 {
		return s
	}
	var out []byte
	for i, c := range []byte(s) {
		if i > 0 && (len(s)-i)%3 == 0 {
			out = append(out, ',')
		}
		out = append(out, c)
	}
	return string(out)
}

func budgetScale(v int) int {
	switch {
	case v <= 1000:
		return 1000
	case v <= 5000:
		return 5000
	case v <= 10000:
		return 10000
	case v <= 25000:
		return 25000
	case v <= 50000:
		return 50000
	}
	return 100000
}

func shortRepo(repo string) string {
	parts := strings.Split(repo, "/")
	if len(parts) >= 2 {
		return parts[len(parts)-2] + "/" + parts[len(parts)-1]
	}
	return repo
}
