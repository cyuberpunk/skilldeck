package main

import (
	"fmt"
	"os"
	"sort"
	"strings"

	"github.com/charmbracelet/bubbles/textinput"
	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
)

var (
	cDim    = lipgloss.AdaptiveColor{Light: "#6b7280", Dark: "#7c8493"}
	cAccent = lipgloss.AdaptiveColor{Light: "#0f766e", Dark: "#5eead4"}
	cWarn   = lipgloss.AdaptiveColor{Light: "#b45309", Dark: "#fbbf24"}
	cErr    = lipgloss.AdaptiveColor{Light: "#b91c1c", Dark: "#f87171"}
	cOK     = lipgloss.AdaptiveColor{Light: "#15803d", Dark: "#4ade80"}

	stDim   = lipgloss.NewStyle().Foreground(cDim)
	stTitle = lipgloss.NewStyle().Bold(true).Foreground(lipgloss.Color("#0b1220")).Background(cAccent)
	stSel   = lipgloss.NewStyle().Foreground(cAccent).Bold(true)
	stBold  = lipgloss.NewStyle().Bold(true)
	stState = map[State]lipgloss.Style{
		On:     lipgloss.NewStyle().Foreground(cOK),
		Manual: lipgloss.NewStyle().Foreground(cWarn),
		Off:    lipgloss.NewStyle().Foreground(cErr),
	}
)

type model struct {
	d         *Data
	w, h      int
	cursor    int
	top       int
	byCost    bool
	search    textinput.Model
	searching bool
	msg       string
	view      []*Skill
}

func k(n int) string {
	if n >= 1000 {
		return fmt.Sprintf("%.1fk", float64(n)/1000)
	}
	return fmt.Sprint(n)
}

func usd(v float64) string {
	if v >= 0.01 {
		return fmt.Sprintf("$%.3f", v)
	}
	return fmt.Sprintf("$%.4f", v)
}

func (m *model) price(tokens int) string {
	if m.d.Price == nil || m.d.Price.Input <= 0 {
		return ""
	}
	p := m.d.Price
	return fmt.Sprintf("%s first · %s cached /turn", usd(float64(tokens)*p.Input/1e6), usd(float64(tokens)*p.CacheRead/1e6))
}

func (m *model) refilter() {
	q := strings.ToLower(m.search.Value())
	m.view = m.view[:0]
	for _, s := range m.d.Skills {
		if q == "" || strings.Contains(strings.ToLower(s.Name+" "+s.Desc+" "+s.Source), q) {
			m.view = append(m.view, s)
		}
	}
	if m.byCost {
		sort.SliceStable(m.view, func(i, j int) bool { return m.view[i].Chars > m.view[j].Chars })
	}
	m.cursor = min(m.cursor, max(len(m.view)-1, 0))
}

func (m *model) Init() tea.Cmd { return nil }

func (m *model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		m.w, m.h = msg.Width, msg.Height
	case tea.KeyMsg:
		if m.searching {
			switch msg.String() {
			case "enter", "esc":
				m.searching = false
				m.search.Blur()
				return m, nil
			}
			var cmd tea.Cmd
			m.search, cmd = m.search.Update(msg)
			m.refilter()
			return m, cmd
		}
		m.msg = ""
		switch msg.String() {
		case "q", "ctrl+c", "esc":
			return m, tea.Quit
		case "j", "down":
			m.cursor = min(m.cursor+1, max(len(m.view)-1, 0))
		case "k", "up":
			m.cursor = max(m.cursor-1, 0)
		case "g":
			m.cursor = 0
		case "G":
			m.cursor = max(len(m.view)-1, 0)
		case "/":
			m.searching = true
			return m, m.search.Focus()
		case "s":
			m.byCost = !m.byCost
			m.refilter()
		case " ", "tab":
			if m.cursor < len(m.view) {
				cycle(m.view[m.cursor], 1)
			}
		case "o", "m", "x":
			if m.cursor < len(m.view) {
				set(m.view[m.cursor], map[string]State{"o": On, "m": Manual, "x": Off}[msg.String()])
			}
		case "u":
			for _, s := range m.d.Skills {
				s.Want = s.Cur
			}
		case "w", "enter":
			if !m.d.Dirty() {
				m.msg = "nothing to apply"
			} else if err := m.d.Apply(); err != nil {
				m.msg = "error: " + err.Error()
			} else {
				if d, err := Load(); err == nil {
					m.d = d
					m.refilter()
				}
				m.msg = "saved to config: takes effect in the next OMP session"
			}
		}
	}
	return m, nil
}

func cycle(s *Skill, dir int) {
	next := State((int(s.Want) + dir + 3) % 3)
	set(s, next)
}

func set(s *Skill, to State) {
	if s.Locked && to == On {
		to = Off // frontmatter hide: config cannot make it "on", skip over it
	}
	s.Want = to
}

func pad(s string, n int) string {
	if r := []rune(s); len(r) > n {
		return string(r[:max(n-1, 0)]) + "…"
	}
	return s + strings.Repeat(" ", n-len([]rune(s)))
}

func (m *model) View() string {
	if m.w == 0 {
		return "loading…"
	}
	d := m.d
	cur, want := d.Tokens(false), d.Tokens(true)
	on := 0
	for _, s := range d.Skills {
		if s.Want == On {
			on++
		}
	}
	head := stTitle.Render(" 🧰 skills ") + stDim.Render(fmt.Sprintf("  %d/%d on · ~%s tok", on, len(d.Skills), k(want)))
	if pr := m.price(want); pr != "" {
		head += stDim.Render("  · 💸 " + pr)
	}
	if want != cur {
		head += stSel.Render(fmt.Sprintf("  (%+d tok)", want-cur))
	}
	model := "no model snapshot yet: start an OMP session once for prices"
	if d.Price != nil {
		model = d.Price.ID + fmt.Sprintf(" · $%.2f/M in · $%.2f/M cached", d.Price.Input, d.Price.CacheRead)
	}

	rows := max(m.h-7, 3)
	if m.cursor < m.top {
		m.top = m.cursor
	}
	if m.cursor >= m.top+rows {
		m.top = m.cursor - rows + 1
	}
	nameW := min(max(m.w/3, 16), 34)
	var b strings.Builder
	for i := m.top; i < min(m.top+rows, len(m.view)); i++ {
		s := m.view[i]
		mark := "  "
		if i == m.cursor {
			mark = stSel.Render("▌ ")
		}
		st := stState[s.Want].Render(pad("["+s.Want.String()+"]", 8))
		if s.Want != s.Cur {
			st = stBold.Render("*") + st[0:]
		} else {
			st = " " + st
		}
		tok := pad(k((s.Chars+3)/4)+" tok", 9)
		if s.Est {
			tok = pad("~"+k((s.Chars+3)/4)+" tok", 9)
		}
		lock := ""
		if s.Locked {
			lock = " 🔒"
		}
		line := mark + st + " " + pad(s.Name, nameW) + stDim.Render(tok+" "+pad(shortSrc(s.Source), 22)) + lock
		if s.Want == Off {
			line = mark + st + " " + stDim.Render(pad(s.Name, nameW)+tok)
		}
		b.WriteString(lipgloss.NewStyle().MaxWidth(m.w).Render(line) + "\n")
	}
	for i := min(m.top+rows, len(m.view)) - m.top; i < rows; i++ {
		b.WriteString("\n")
	}
	desc := ""
	if m.cursor < len(m.view) {
		desc = m.view[m.cursor].Desc
	}
	foot := stDim.Render("space cycle · o on · m manual · x off · w apply · u undo · s sort:" + map[bool]string{true: "cost", false: "name"}[m.byCost] + " · / filter · q quit")
	if m.searching || m.search.Value() != "" {
		foot = m.search.View()
	}
	if m.msg != "" {
		foot = stSel.Render(m.msg)
	}
	box := lipgloss.NewStyle().Foreground(cDim).Width(m.w).MaxHeight(3).Render(desc)
	return head + "\n" + stDim.Render(model) + "\n\n" + b.String() + box + "\n" + foot
}

func shortSrc(s string) string {
	return strings.TrimSuffix(strings.TrimSuffix(s, ":user"), ":project")
}

func main() {
	d, err := Load()
	if err != nil {
		fmt.Fprintln(os.Stderr, "skillmgr: need `omp` on PATH:", err)
		os.Exit(1)
	}
	ti := textinput.New()
	ti.Prompt = "/ "
	m := &model{d: d, search: ti}
	m.refilter()
	if _, err := tea.NewProgram(m, tea.WithAltScreen()).Run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
