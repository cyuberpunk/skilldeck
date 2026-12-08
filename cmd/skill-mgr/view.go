package main

import (
	"fmt"
	"sort"
	"strings"

	"github.com/charmbracelet/lipgloss"
)

// dashboard composes a 3-pane workspace (sidebar + primary list + stacked
// inspector & overview) when wide, degrading gracefully on narrower terminals.
func (m model) dashboard() string {
	w, h := m.size()
	if w < 44 {
		w = 44
	}
	if h < 14 {
		h = 14
	}

	header := fillCanvas(m.header(w), w)
	boxH := max(h-3, 8) // header + spacer + footer

	var middle string
	var hints string

	switch {
	case w >= 116:
		// 3-pane layout: left nav rail | center list | right stacked inspector + overview
		navW := 22
		rightW := min(34, max(28, w/4))
		mainW := max(w-navW-rightW-2, 34)

		mainCW := max(mainW-4, 16)
		mainIH := max(boxH-2, 4)
		title, right, bottomRight, body, hts := m.screen(mainCW, mainIH)
		hints = hts

		navBox := panel("workspace", "", "", m.navSidebar(navW-4, mainIH), navW, boxH, m.focus == fNav)
		mainBox := panel(title, right, bottomRight, body, mainW, boxH, m.focus == fMain)

		inspH := max(boxH/2, 8)
		overH := max(boxH-inspH, 6)
		rightCW := max(rightW-4, 16)
		inspBox := panel("inspector", "", "", m.inspector(rightCW, max(inspH-2, 3)), rightW, inspH, false)
		overBox := panel("overview", "", "", m.overview(rightCW, max(overH-2, 3)), rightW, overH, false)
		rightCol := lipgloss.JoinVertical(lipgloss.Left, inspBox, overBox)

		middle = lipgloss.JoinHorizontal(lipgloss.Top, navBox, " ", mainBox, " ", rightCol)

	case w >= 88:
		// 2-pane layout: left list + right stacked inspector/overview, plus compact tab strip
		tabs := fillCanvas(m.tabBar(w), w)
		boxH = max(h-4, 8)
		rightW := min(32, max(26, w/3))
		mainW := max(w-rightW-1, 34)

		mainCW := max(mainW-4, 16)
		mainIH := max(boxH-2, 4)
		title, right, bottomRight, body, hts := m.screen(mainCW, mainIH)
		hints = hts

		mainBox := panel(title, right, bottomRight, body, mainW, boxH, true)
		inspH := max(boxH/2, 7)
		overH := max(boxH-inspH, 6)
		rightCW := max(rightW-4, 16)
		inspBox := panel("inspector", "", "", m.inspector(rightCW, max(inspH-2, 3)), rightW, inspH, false)
		overBox := panel("overview", "", "", m.overview(rightCW, max(overH-2, 3)), rightW, overH, false)
		rightCol := lipgloss.JoinVertical(lipgloss.Left, inspBox, overBox)

		middle = tabs + "\n" + lipgloss.JoinHorizontal(lipgloss.Top, mainBox, " ", rightCol)

	default:
		// Narrow single-pane layout with compact tab strip
		tabs := fillCanvas(m.tabBar(w), w)
		boxH = max(h-4, 8)
		mainCW := max(w-4, 16)
		mainIH := max(boxH-2, 4)
		title, right, bottomRight, body, hts := m.screen(mainCW, mainIH)
		hints = hts
		middle = tabs + "\n" + panel(title, right, bottomRight, body, w, boxH, true)
	}

	footer := fillCanvas(m.footerBar(w, hints), w)
	return header + "\n" + fillCanvas("", w) + "\n" + middle + "\n" + footer
}

func (m model) header(w int) string {
	var left []string
	left = append(left, pill("skill-mgr", cCanvas, cAccent))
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
	return truncate(strings.Join(parts, " "), w)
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
		{vHelp, "5", "?", "Help"},
	}
}

// navSidebar renders the left navigation pane with rounded active capsules,
// live counts, and pinned whitelist items.
func (m model) navSidebar(w, innerH int) string {
	globalCount := 0
	for _, s := range m.skills {
		if s.Status == "global" {
			globalCount++
		}
	}
	mcpOn := 0
	for _, r := range m.mcp {
		if r.Enabled {
			mcpOn++
		}
	}

	counts := map[view]string{
		vSkills:   fmt.Sprintf("%d/%d", globalCount, len(m.skills)),
		vProfiles: fmt.Sprint(len(m.profiles)),
		vMCP:      fmt.Sprintf("%d/%d", mcpOn, len(m.mcp)),
		vUsage:    usageCountLabel(m.usage),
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
	maxProf := max(innerH-14, 3)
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

	if len(m.white.Skills) > 0 || len(m.white.MCP) > 0 {
		b.WriteString("\n" + stRule.Render(strings.Repeat("─", max(w, 6))) + "\n")
		b.WriteString(stMuted.Render("ALWAYS ON") + "\n")
		pin := lipgloss.NewStyle().Foreground(cAmber).Render("★ ")
		ws := append([]string{}, m.white.Skills...)
		sort.Strings(ws)
		for _, n := range ws {
			b.WriteString(pin + stSub.Render(truncate(n, max(w-3, 6))) + "\n")
		}
		wm := append([]string{}, m.white.MCP...)
		sort.Strings(wm)
		for _, n := range wm {
			b.WriteString(pin + stSub.Render(truncate("mcp:"+n, max(w-3, 6))) + "\n")
		}
	}

	return b.String()
}

// inspector renders contextual details for the currently highlighted row.
func (m model) inspector(w, innerH int) string {
	var b strings.Builder
	switch m.v {
	case vSkills:
		rows := m.visible()
		if len(rows) == 0 || m.cursor >= len(rows) {
			return stMuted.Render("Select a skill to inspect")
		}
		s := rows[m.cursor]
		fg, bg := stateColors(s.Status)
		b.WriteString(stTitle.Render(truncate(s.Name, w)) + "\n")
		badges := pill(strings.TrimSpace(stateLabel(s.Status)), fg, bg)
		if s.Whitelisted {
			badges += " " + pill("★ always", cAmber, cAmberBg)
		}
		b.WriteString(badges + "\n\n")

		toks := (s.Bytes + 3) / 4
		b.WriteString(stMuted.Render("COST   ") + stValue.Render(fmt.Sprintf("%s tok", comma(toks))) +
			stMuted.Render(fmt.Sprintf(" (%sB)", comma(s.Bytes))) + "\n")
		if len(s.Global) > 0 {
			b.WriteString(stMuted.Render("LINKED ") + stSub.Render(fmt.Sprintf("%d agent roots", len(s.Global))) + "\n")
			maxShow := max(innerH-7, 2)
			for i, t := range s.Global {
				if i >= maxShow {
					b.WriteString(stMuted.Render(fmt.Sprintf("  +%d more", len(s.Global)-i)) + "\n")
					break
				}
				b.WriteString(stMuted.Render("  · "+truncate(t, max(w-4, 8))) + "\n")
			}
		} else {
			b.WriteString(stMuted.Render("LINKED ") + stMuted.Render("project / library only") + "\n")
		}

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
		if r.Enabled {
			b.WriteString(pill("● enabled", cMint, cMintBg))
		} else {
			b.WriteString(softPill("○ disabled", cOffFg, cOffBg))
		}
		if m.isWhiteMCP(r.Name) {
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
		b.WriteString("\n" + stMuted.Render(wrapText("Toggle writes mcp_manager.json; restart DSH to apply.", w)))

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

	case vHelp:
		b.WriteString(stTitle.Render("Storage & engine") + "\n\n")
		b.WriteString(stMuted.Render("LIBRARY") + "\n" + stSub.Render("~/.agents/library/skills") + "\n")
		b.WriteString(stMuted.Render("PROFILES") + "\n" + stSub.Render("~/.agents/skill-profiles/") + "\n")
		b.WriteString(stMuted.Render("STATE") + "\n" + stSub.Render("~/.agents/skill-state.json") + "\n")
	}
	return b.String()
}

// overview renders the bottom-right telemetry card: prompt budget, MCP load, and sparkline.
func (m model) overview(w, innerH int) string {
	barW := max(min(w-1, 24), 10)
	rule := stRule.Render(strings.Repeat("─", max(w, 8)))

	globalTokens, globalCount := 0, 0
	for _, s := range m.skills {
		if s.Status == "global" {
			globalCount++
			globalTokens += (s.Bytes + 3) / 4
		}
	}
	mcpOn, mcpTok := 0, 0
	for _, r := range m.mcp {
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

	b.WriteString(stMuted.Render("MCP SCHEMAS") + "\n")
	b.WriteString(stValue.Render(fmt.Sprintf("%s tok", comma(mcpTok))) +
		stMuted.Render(fmt.Sprintf(" · %d/%d on", mcpOn, len(m.mcp))) + "\n")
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
	if m.typing {
		return pill("filter", cCanvas, cAccent) + " " + m.search.View()
	}
	if m.confirm != "" {
		return pill("confirm", cAmber, cAmberBg) + " " +
			lipgloss.NewStyle().Foreground(cText).Background(cCanvas).Render(m.confirm) + "   " +
			keyHints(max(w-32, 20), "y", "apply", "n", "cancel")
	}
	return keyHints(w-1, strings.Fields(hints)...)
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
		return "mcp servers", "restart DSH after toggle", "", m.mcpBody(contentW),
			"space toggle   ! always   j/k move   tab view   1-5 jump   q quit"
	case vUsage:
		return "skill usage", m.usage.Window + " · skill tool calls", "", m.usageBody(contentW, innerH),
			"j/k move   u rescan   tab view   1-5 jump   q quit"
	}
	body, br := m.skillBody(contentW, innerH)
	rows := m.visible()
	global := 0
	for _, s := range m.skills {
		if s.Status == "global" {
			global++
		}
	}
	return "skills", fmt.Sprintf("%d global · %d shown", global, len(rows)), br, body,
		"space global   ! always   a attach   d detach   / filter   tab view   1-5 jump   q quit"
}

func (m model) skillBody(contentW, innerH int) (string, string) {
	rows := m.visible()
	if len(rows) == 0 {
		return "\n" + stSub.Render("No skills match filter. Press esc to reset."), "0 / 0"
	}

	limit := max(innerH-2, 1)
	offset := m.offset
	if m.cursor < offset {
		offset = m.cursor
	}
	if m.cursor >= offset+limit {
		offset = m.cursor - limit + 1
	}

	maxTok := 1
	for _, s := range rows {
		if t := (s.Bytes + 3) / 4; t > maxTok {
			maxTok = t
		}
	}

	// Inner row budget (accounting for 2 caps when selectedRow wraps it).
	innerMax := max(contentW-2, 20)
	const (
		curW   = 2 // "❯ " or "  "
		badgeW = 9 //  + 7 + 
		tokW   = 6 // " 21.8k"
	)
	barW := 10
	if innerMax < 54 {
		barW = 0
	} else if innerMax < 64 {
		barW = 7
	}
	fixed := curW + badgeW + 1 + tokW + 1
	if barW > 0 {
		fixed += barW + 1
	}
	nameW := max(innerMax-fixed, 12)

	hdr := "    " + padRight("STATUS", badgeW-1) + " " + padRight("SKILL", nameW)
	if barW > 0 {
		hdr += " " + padRight("SIZE", barW+1+tokW)
	} else {
		hdr += " " + fmt.Sprintf("%*s", tokW, "SIZE")
	}

	var b strings.Builder
	b.WriteString(stMuted.Render(hdr) + "\n")
	b.WriteString(stRule.Render(strings.Repeat("─", contentW)) + "\n")

	end := min(offset+limit, len(rows))
	for i := offset; i < end; i++ {
		s := rows[i]
		fg, bg := stateColors(s.Status)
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

		pillStr := rowPill(stateLabel(s.Status), fg, bg, rowBg, true)

		var nameCell string
		if s.Whitelisted && nameW >= 18 {
			pin := rowPill("★ always", cAmber, cAmberBg, rowBg, true)
			textW := max(nameW-lipgloss.Width(pin)-1, 6)
			label := padRight(s.Name, textW)
			ns := lipgloss.NewStyle().Foreground(cText).Background(rowBg)
			if selected {
				ns = ns.Bold(true)
			}
			nameCell = ns.Render(label) + sp + pin
		} else {
			label := padRight(s.Name, nameW)
			ns := lipgloss.NewStyle().Background(rowBg)
			switch {
			case selected:
				ns = ns.Foreground(cText).Bold(true)
			case s.Status == "global":
				ns = ns.Foreground(cText)
			default:
				ns = ns.Foreground(cSubtext)
			}
			nameCell = ns.Render(label)
		}

		toks := (s.Bytes + 3) / 4
		tokFg := cMuted
		if selected {
			tokFg = cText
		}
		tokStr := lipgloss.NewStyle().Foreground(tokFg).Background(rowBg).
			Render(fmt.Sprintf("%*s", tokW, humanTokens(toks)))

		var inner string
		if barW > 0 {
			inner = cur + pillStr + sp + nameCell + sp + barOn(toks, maxTok, barW, fg, rowBg) + sp + tokStr
		} else {
			inner = cur + pillStr + sp + nameCell + sp + tokStr
		}
		if selected {
			b.WriteString(selectedRow(inner, contentW) + "\n")
		} else {
			b.WriteString(" " + inner + "\n")
		}
	}

	scroll := fmt.Sprintf("%d–%d / %d", offset+1, end, len(rows))
	return b.String(), scroll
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
		return "\n" + stSub.Render("No MCP storage found at ~/.dsh/storages/mcp_manager.json")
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

	for i, r := range m.mcp {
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
		if m.isWhiteMCP(r.Name) && nameW >= 18 {
			pin := rowPill("★ always", cAmber, cAmberBg, rowBg, true)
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
			{"1 - 5", "jump directly to Skills / Profiles / MCP / Usage / Help"},
			{"/", "filter skills by name or status"},
			{"esc", "clear filter and return to skills"},
		}},
		{"ACTIONS", [][2]string{
			{"space", "toggle global on/off or MCP server (confirms)"},
			{"!", "pin or unpin always-on whitelist"},
			{"a / d", "attach / detach skill in current repo"},
			{"enter", "apply selected profile (or open view in sidebar)"},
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

func usageCountLabel(u Usage) string {
	if len(u.Counts) == 0 {
		return "30d"
	}
	return fmt.Sprint(len(u.Counts))
}

func stateLabel(s string) string {
	switch s {
	case "global":
		return "global "
	case "project-only":
		return "project"
	case "dangling":
		return "broken "
	case "pool":
		return "pool   "
	case "archived":
		return "archive"
	}
	return padRight(s, 7)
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
