package main

import (
	"fmt"
	"regexp"
	"strings"
	"testing"

	"github.com/charmbracelet/bubbles/textinput"
	"github.com/charmbracelet/lipgloss"
)

// snapshotSizes are the terminal sizes a normal Terminal.app window can report:
// the reported defect was a 120x30 window. 100x30 drops the rail, 80x24 drops
// the overview, so each layout branch is covered.
var snapshotSizes = []struct {
	w, h int
}{{120, 30}, {100, 30}, {80, 24}}

// snapshotModel is the state the defect was reported in: the skills view of a
// repository with 89 visible skills (63 global, 15 project, 3 pool, 8 off),
// which renders as 93 tree rows (4 scope headers) unless a group is folded.
func snapshotModel() model {
	ti := textinput.New()
	ti.Prompt = "/ "
	skills := make([]Skill, 0, 89)
	globalNames := []string{
		"accessibility-engineering", "browser-testing-with-devtools", "code-review-and-quality",
		"code-simplification", "context-engineering", "debugging-and-error-recovery",
		"documentation-and-adrs", "doubt-driven-development", "frontend-ui-engineering",
		"git-workflow-and-versioning", "incremental-implementation", "performance-optimization",
		"planning-and-task-breakdown", "security-and-hardening", "spec-driven-development",
	}
	for i := 0; i < 63; i++ {
		name := globalNames[i%len(globalNames)]
		if i >= len(globalNames) {
			name = fmt.Sprintf("%s-%02d", name, i/len(globalNames))
		}
		s := Skill{Name: name, Scope: "global", Owner: "addyosmani/agent-skills", CatalogTokens: 40 + i*7, Links: map[string]string{".agents/skills": "dir"}}
		if i%3 == 0 {
			s.Loaded = true
		}
		if i%11 == 0 {
			s.Links = map[string]string{".dsh/skills": "link"}
		}
		if i == 1 {
			s.Whitelisted = true
		}
		if i == 2 {
			s.Favorite = true
		}
		skills = append(skills, s)
	}
	projectNames := []string{
		"project-skill-manager", "release-checklist", "repo-conventions",
		"migration-runbook", "review-playbook",
	}
	for i := 0; i < 15; i++ {
		name := projectNames[i%len(projectNames)]
		if i >= len(projectNames) {
			name = fmt.Sprintf("%s-%02d", name, i/len(projectNames))
		}
		skills = append(skills, Skill{
			Name: name, Scope: "project", Loaded: true, CatalogTokens: 60 + i*9,
			Project: []string{".agents/skills", ".claude/skills"},
			Links:   map[string]string{".agents/skills": "dir", ".claude/skills": "link"},
		})
	}
	for i := 0; i < 3; i++ {
		skills = append(skills, Skill{Name: fmt.Sprintf("pool-skill-%02d", i), Scope: "pool", CatalogTokens: 30 + i*5})
	}
	for i := 0; i < 8; i++ {
		skills = append(skills, Skill{Name: fmt.Sprintf("off-skill-%02d", i), Scope: "off"})
	}

	mcp := make([]MCPRow, 0, 10)
	for i := 0; i < 10; i++ {
		mcp = append(mcp, MCPRow{Name: fmt.Sprintf("server-%02d", i), Enabled: i < 3})
	}
	profiles := []Profile{
		{Name: "coding", Active: true}, {Name: "design"}, {Name: "full"}, {Name: "ops"}, {Name: "writing"},
	}
	agents := make([]AgentRow, 0, 15)
	for i := 0; i < 15; i++ {
		agents = append(agents, AgentRow{Name: fmt.Sprintf("agent-%02d", i), Skills: 3})
	}
	return model{
		v:             vSkills,
		search:        ti,
		width:         120,
		height:        30,
		group:         groupScope,
		repo:          "/project/skill-manager",
		activeProfile: "coding",
		skills:        skills,
		mcp:           mcp,
		profiles:      profiles,
		agents:        AgentList{Agents: agents, Total: len(agents)},
	}
}

func snapshotRender(t *testing.T, m model, w, h int) (model, []string) {
	t.Helper()
	m.width, m.height = w, h
	out := m.View()
	lines := strings.Split(out, "\n")
	if len(lines) > h {
		t.Fatalf("%dx%d rendered %d lines", w, h, len(lines))
	}
	return m, lines
}

var (
	reTitle  = regexp.MustCompile("(\\d+) on · (\\d+) off · (\\d+) shown")
	reScroll = regexp.MustCompile("(\\d+)–(\\d+) / (\\d+)")
	reRail   = regexp.MustCompile("Skills\\s+(\\d+)/(\\d+)")
)

func findLine(lines []string, re *regexp.Regexp) (int, []string) {
	for i, line := range lines {
		if fill := re.FindStringSubmatch(line); fill != nil {
			return i, fill
		}
	}
	return -1, nil
}

// TestSnapshotLinesFitWidth asserts every rendered line fits the window. The
// narrow-rail state is --rail-width 12, which used to make the overview panel
// wider than its column.
func TestSnapshotLinesFitWidth(t *testing.T) {
	for _, size := range snapshotSizes {
		for _, state := range []string{"open", "folded", "narrow-rail"} {
			m := snapshotModel()
			switch state {
			case "folded":
				m.collapsed = map[string]bool{"project": true}
			case "narrow-rail":
				m.railW = 12
			}
			_, lines := snapshotRender(t, m, size.w, size.h)
			for i, line := range lines {
				if got := lipgloss.Width(line); got > size.w {
					t.Errorf("%dx%d %s line %d is %d cols: %q", size.w, size.h, state, i+1, got, line)
				}
			}
		}
	}
}

// TestSnapshotFooterIsWholeHintPairs asserts the hint bar composes complete
// key/label pairs and packs every pair the width can hold. A footer that stops
// at "scope" while "quit" still fits is the reported truncation.
func TestSnapshotFooterIsWholeHintPairs(t *testing.T) {
	for _, size := range snapshotSizes {
		m := snapshotModel()
		_, lines := snapshotRender(t, m, size.w, size.h)
		footer := strings.TrimRight(lines[len(lines)-1], " ")
		if w := lipgloss.Width(footer); w > size.w {
			t.Fatalf("%dx%d footer is %d cols: %q", size.w, size.h, w, footer)
		}
		if strings.HasSuffix(footer, "…") {
			t.Fatalf("%dx%d footer was cut: %q", size.w, size.h, footer)
		}
		_, _, _, _, hints := m.screen(max(size.w-4, 16), 20)
		pairs := strings.Fields(hints)
		used, last := 0, ""
		for i := 0; i+1 < len(pairs); i += 2 {
			part := lipgloss.Width(softPill(pairs[i], cText, cKeyBg)) + 1 + lipgloss.Width(pairs[i+1])
			need := part
			if last != "" {
				need++
			}
			if used+need > size.w {
				break
			}
			used += need
			last = pairs[i+1]
		}
		if last == "" {
			t.Fatalf("%dx%d no hint pair fits", size.w, size.h)
		}
		if footer != last && !strings.HasSuffix(footer, " "+last) {
			t.Fatalf("%dx%d footer should end with %q, got %q", size.w, size.h, last, footer)
		}
	}
}

// TestSnapshotCountersAgree asserts the title, the scroll counter, and the rail
// are derived from the one row slice the panel renders.
func TestSnapshotCountersAgree(t *testing.T) {
	for _, size := range snapshotSizes {
		for _, folded := range []bool{false, true} {
			m := snapshotModel()
			if folded {
				m.collapsed = map[string]bool{"project": true}
			}
			m, lines := snapshotRender(t, m, size.w, size.h)
			titleIdx, title := findLine(lines, reTitle)
			scrollIdx, scroll := findLine(lines, reScroll)
			if titleIdx < 0 || scrollIdx < 0 {
				t.Fatalf("%dx%d folded=%v: title or scroll counter missing", size.w, size.h, folded)
			}
			rows := m.skillRows()
			wantOn, wantOff := 0, 0
			for _, r := range rows {
				if r.isGroup {
					continue
				}
				switch scopeKey(m, r.skill.Scope) {
				case "global", "project", "both":
					wantOn++
				case "off":
					wantOff++
				}
			}
			var on, off, shown, start, end, total int
			fmt.Sscanf(title[1], "%d", &on)
			fmt.Sscanf(title[2], "%d", &off)
			fmt.Sscanf(title[3], "%d", &shown)
			fmt.Sscanf(scroll[1], "%d", &start)
			fmt.Sscanf(scroll[2], "%d", &end)
			fmt.Sscanf(scroll[3], "%d", &total)
			if on != wantOn || off != wantOff {
				t.Errorf("%dx%d folded=%v title says %d on · %d off, rows say %d · %d", size.w, size.h, folded, on, off, wantOn, wantOff)
			}
			if shown != m.skillRowCount(rows) || total != len(rows) {
				t.Errorf("%dx%d folded=%v title says %d shown, counter says /%d, skills are %d, rows are %d", size.w, size.h, folded, shown, total, m.skillRowCount(rows), len(rows))
			}
			if rendered := scrollIdx - titleIdx - 3; end-start+1 != rendered {
				t.Errorf("%dx%d folded=%v counter shows %d rows but panel rendered %d", size.w, size.h, folded, end-start+1, rendered)
			}
			if size.w < 104 {
				continue
			}
			for _, line := range lines {
				rail := reRail.FindStringSubmatch(line)
				if rail == nil {
					continue
				}
				var railOn, railTotal int
				fmt.Sscanf(rail[1], "%d", &railOn)
				fmt.Sscanf(rail[2], "%d", &railTotal)
				if railOn != wantOn || railTotal != wantOn+wantOff {
					t.Errorf("%dx%d folded=%v rail says %d/%d, rows say %d/%d", size.w, size.h, folded, railOn, railTotal, wantOn, wantOn+wantOff)
				}
			}
		}
	}
}

// TestSnapshotNoFrameGlyphInsideBody asserts the scroll counter never spills
// into the panel body and the bottom-right corner survives: corners belong to
// borders, and the counter sits on the border with a dash before the corner.
func TestSnapshotNoFrameGlyphInsideBody(t *testing.T) {
	for _, size := range snapshotSizes {
		m := snapshotModel()
		_, lines := snapshotRender(t, m, size.w, size.h)
		titleIdx, _ := findLine(lines, reTitle)
		scrollIdx, _ := findLine(lines, reScroll)
		if titleIdx < 0 || scrollIdx < 0 {
			t.Fatalf("%dx%d: panel not found", size.w, size.h)
		}
		for i := titleIdx + 1; i < scrollIdx; i++ {
			for _, glyph := range []string{"╭", "╮", "╯"} {
				if strings.Contains(lines[i], glyph) {
					t.Fatalf("%dx%d line %d contains %q inside the panel body: %q", size.w, size.h, i+1, glyph, lines[i])
				}
			}
		}
		if !strings.Contains(lines[scrollIdx], " / ") {
			t.Fatalf("%dx%d scroll counter missing from its border: %q", size.w, size.h, lines[scrollIdx])
		}
		if !strings.HasSuffix(strings.TrimRight(lines[scrollIdx], " "), "─╯") {
			t.Fatalf("%dx%d bottom-right corner was overwritten: %q", size.w, size.h, lines[scrollIdx])
		}
	}
}

// TestSnapshotGroupHeaderBudget asserts the project header is ellipsised to its
// column when the repository and its agent folders cannot fit, and that child
// rows keep their connector inside the row budget.
func TestSnapshotGroupHeaderBudget(t *testing.T) {
	for _, size := range snapshotSizes {
		m := snapshotModel()
		m.repo = "/project/a-very-long-repository-name-that-does-not-fit"
		m, lines := snapshotRender(t, m, size.w, size.h)
		header := -1
		for i, line := range lines {
			if strings.Contains(line, "project/a-very-long") && strings.Contains(line, "skills") {
				header = i
				break
			}
		}
		if header < 0 && size.w >= 104 {
			t.Fatalf("%dx%d project header missing", size.w, size.h)
		}
		projectRows := 0
		for _, line := range lines {
			if !strings.Contains(line, "project-skill-manager") && !strings.Contains(line, "release-checklist") {
				continue
			}
			projectRows++
			if !strings.Contains(line, "├─") && !strings.Contains(line, "╰─") {
				t.Errorf("%dx%d project row lost its connector: %q", size.w, size.h, line)
			}
		}
		if projectRows == 0 {
			t.Fatalf("%dx%d no project rows rendered", size.w, size.h)
		}
		if header >= 0 {
			if got := lipgloss.Width(lines[header]); got != size.w {
				t.Fatalf("%dx%d header row is %d cols: %q", size.w, size.h, got, lines[header])
			}
		}
	}
}

// TestFooterNeverExceedsWidth asserts the footer composes within its budget in
// the states that do not show the plain hint bar: a long confirm prompt and a
// long typed filter both used to overflow it.
func TestFooterNeverExceedsWidth(t *testing.T) {
	hints := "enter fold   t group   o panel   ]/[ width   space toggle   * favorite   a attach   d detach   f scope   q quit"
	states := []struct {
		name string
		m    model
	}{
		{"default", snapshotModel()},
		{"confirm", func() model {
			m := snapshotModel()
			m.confirm = "mcp:some-long-server-name-with-several-parts"
			return m
		}()},
		{"typing", func() model {
			m := snapshotModel()
			m.typing = true
			m.filter = strings.Repeat("filter-query ", 12)
			m.search.SetValue(m.filter)
			return m
		}()},
	}
	for _, w := range []int{80, 84, 100, 120, 160} {
		for _, state := range states {
			got := lipgloss.Width(state.m.footerBar(w, hints))
			if got > w {
				t.Errorf("%q footer at width %d is %d cols", state.name, w, got)
			}
		}
	}
}
