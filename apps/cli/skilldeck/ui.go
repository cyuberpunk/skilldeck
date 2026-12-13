package main

import (
	"fmt"
	"strings"

	"github.com/charmbracelet/lipgloss"
)

// Calm slate palette: crisp readability (WCAG AA+) with rounded pill accents.
var (
	cCanvas   = lipgloss.Color("#11141D")
	cSurface  = lipgloss.Color("#171C28")
	cRowSel   = lipgloss.Color("#222B3F")
	cKeyBg    = lipgloss.Color("#263046")
	cTabIdle  = lipgloss.Color("#1C2232")
	cPillDark = lipgloss.Color("#1E2536")

	cText    = lipgloss.Color("#F1F4FA")
	cSubtext = lipgloss.Color("#B4BFD4")
	cMuted   = lipgloss.Color("#7E8BA6")
	cRule    = lipgloss.Color("#2A334A")

	cAccent    = lipgloss.Color("#7AA2F7")
	cAccentBg  = lipgloss.Color("#1E2C4F")
	cBorderOn  = lipgloss.Color("#7AA2F7")
	cBorderOff = lipgloss.Color("#3D4966")

	cMint    = lipgloss.Color("#6EE7B7")
	cMintBg  = lipgloss.Color("#153429")
	cBlue    = lipgloss.Color("#93C5FD")
	cBlueBg  = lipgloss.Color("#192B4D")
	cAmber   = lipgloss.Color("#FCD34D")
	cAmberBg = lipgloss.Color("#3A2B12")
	cCoral   = lipgloss.Color("#FDBA74")
	cCoralBg = lipgloss.Color("#3B2415")
	cRose    = lipgloss.Color("#FDA4AF")
	cRoseBg  = lipgloss.Color("#3E1A25")
	cViolet  = lipgloss.Color("#C4B5FD")
	cViolBg  = lipgloss.Color("#2A2246")
	cTeal    = lipgloss.Color("#5EEAD4")
	cOffFg   = lipgloss.Color("#9BA6BC")
	cOffBg   = lipgloss.Color("#22293A")
)

const (
	capLeft  = "\ue0b6" //  Nerd Font rounded left cap
	capRight = "\ue0b4" //  Nerd Font rounded right cap
)

var (
	stTitle = lipgloss.NewStyle().Bold(true).Foreground(cText)
	stText  = lipgloss.NewStyle().Foreground(cText)
	stSub   = lipgloss.NewStyle().Foreground(cSubtext)
	stMuted = lipgloss.NewStyle().Foreground(cMuted)
	stValue = lipgloss.NewStyle().Bold(true).Foreground(cText)
	stRule  = lipgloss.NewStyle().Foreground(cRule)
)

// keyPill pairs a key cap with the verb it runs, so hints read the same in a panel.
func keyPill(key, label string) string {
	return softPill(key, cText, cKeyBg) + " " + stMuted.Render(label)
}

// scopeColors answers "is this skill loading, and where".
//
//	global  loads in every session of every agent
//	project loads only inside this repository
//	both    global and this repository
//	off     installed in the library but linked nowhere, so it never loads
//	broken  a link points at a missing directory
func scopeColors(scope string) (fg, bg lipgloss.Color) {
	switch scope {
	case "global":
		return cMint, cMintBg
	case "project":
		return cBlue, cBlueBg
	case "both":
		return cTeal, cMintBg
	case "broken":
		return cRose, cRoseBg
	case "pool", "archived":
		return cCoral, cCoralBg
	}
	return cOffFg, cOffBg
}

// roundPill renders a true capsule using Powerline rounded half-circle caps on
// top of canvasBg so pills feel organic instead of rectangular stickers.
func roundPill(label string, fg, bg, canvasBg lipgloss.Color, bold bool) string {
	l := lipgloss.NewStyle().Foreground(bg).Background(canvasBg).Render(capLeft)
	r := lipgloss.NewStyle().Foreground(bg).Background(canvasBg).Render(capRight)
	mid := lipgloss.NewStyle().Foreground(fg).Background(bg)
	if bold {
		mid = mid.Bold(true)
	}
	return l + mid.Render(label) + r
}

// pill renders a capsule sitting on the main canvas background.
func pill(label string, fg, bg lipgloss.Color) string {
	return roundPill(label, fg, bg, cCanvas, true)
}

func softPill(label string, fg, bg lipgloss.Color) string {
	return roundPill(label, fg, bg, cCanvas, false)
}

// rowPill renders a capsule inside a list row, inheriting rowBg on the outer
// curve so active row selection never shows clipped corners.
func rowPill(label string, fg, bg, rowBg lipgloss.Color, bold bool) string {
	return roundPill(label, fg, bg, rowBg, bold)
}

// rowPillFixed renders a capsule padded to exactly w columns. Column layout
// depends on it: without the pad, ON global and OFF rows shift a column.
func rowPillFixed(label string, fg, bg, rowBg lipgloss.Color, bold bool, w int) string {
	p := rowPill(label, fg, bg, rowBg, bold)
	if gap := w - lipgloss.Width(p); gap > 0 {
		p += lipgloss.NewStyle().Background(rowBg).Render(strings.Repeat(" ", gap))
	} else if gap < 0 {
		p = rowPill(truncate(label, max(w-2, 0)), fg, bg, rowBg, bold)
	}
	return p
}

// selectedRow renders a full-width rounded pill row ( ... ) instead of a hard
// rectangular highlight bar.
func selectedRow(inner string, contentW int) string {
	innerMax := max(contentW-2, 1)
	w := lipgloss.Width(inner)
	if w > innerMax {
		inner = truncate(inner, innerMax)
		w = lipgloss.Width(inner)
	}
	pad := max(innerMax-w, 0)
	l := lipgloss.NewStyle().Foreground(cRowSel).Render(capLeft)
	r := lipgloss.NewStyle().Foreground(cRowSel).Render(capRight)
	fill := lipgloss.NewStyle().Background(cRowSel).Render(strings.Repeat(" ", pad))
	return l + inner + fill + r
}

// fillCanvas pads a line to width on the canvas background without exceeding width.
func fillCanvas(line string, width int) string {
	if width < 1 {
		return line
	}
	w := lipgloss.Width(line)
	if w > width {
		line = truncate(line, width)
		w = lipgloss.Width(line)
	}
	pad := max(width-w, 0)
	return lipgloss.NewStyle().Background(cCanvas).Render(line + strings.Repeat(" ", pad))
}

// panel draws a rounded window frame with 1-col horizontal breathing room,
// title in the top border, and optional bottom-right metadata. Every row is
// exactly width columns: a title, a right label, or the bottom-right counter
// wider than the panel is truncated instead of pushing the corner out.
func panel(title, right, bottomRight, body string, width, height int, focused bool) string {
	if width < 10 {
		width = 10
	}
	bc := cBorderOff
	titleStyle := lipgloss.NewStyle().Bold(true).Foreground(cSubtext)
	dot := lipgloss.NewStyle().Foreground(cBorderOff).Render("○ ")
	if focused {
		bc = cBorderOn
		titleStyle = lipgloss.NewStyle().Bold(true).Foreground(cAccent)
		dot = lipgloss.NewStyle().Foreground(cAccent).Render("● ")
	}
	innerW := width - 2
	contentW := max(innerW-2, 1)
	edge := lipgloss.NewStyle().Foreground(bc)

	head := ""
	if title != "" {
		titleW := lipgloss.Width(dot) + lipgloss.Width(title)
		if room := max(innerW-4, 1); titleW > room {
			// Head is " "+dot+title+" ", so the title text gets the panel minus
			// the two spaces, the dot, and a dash to keep the right corner.
			title = truncate(title, max(room-lipgloss.Width(dot), 1))
		}
		head = " " + dot + titleStyle.Render(title) + " "
	}
	headW := lipgloss.Width(head)
	tail := ""
	if right != "" {
		maxTail := innerW - headW - 4
		if maxTail > 4 {
			tail = " " + stMuted.Render(truncate(right, maxTail)) + " "
		}
	}
	fill := max(innerW-headW-lipgloss.Width(tail)-2, 0)
	top := edge.Render("╭─") + head + edge.Render(strings.Repeat("─", fill+1)) + tail + edge.Render("╮")

	rows := strings.Split(body, "\n")
	if len(rows) > 0 && rows[len(rows)-1] == "" {
		rows = rows[:len(rows)-1]
	}
	if height > 0 {
		innerH := max(height-2, 1)
		for len(rows) < innerH {
			rows = append(rows, "")
		}
		if len(rows) > innerH {
			rows = rows[:innerH]
		}
	}

	var b strings.Builder
	b.WriteString(top)
	for _, r := range rows {
		w := lipgloss.Width(r)
		if w > contentW {
			r = truncate(r, contentW)
			w = lipgloss.Width(r)
		}
		pad := max(contentW-w, 0)
		b.WriteString("\n" + edge.Render("│") + " " + r + strings.Repeat(" ", pad) + " " + edge.Render("│"))
	}

	// The counter rides the bottom border, but it never replaces the right
	// corner: one dash always stays between the label and "╯".
	if bottomRight != "" && innerW >= 8 {
		br := " " + stMuted.Render(truncate(bottomRight, innerW-5)) + " "
		brW := lipgloss.Width(br)
		bfill := max(innerW-brW-1, 1)
		if 1+bfill+brW+2 == width {
			b.WriteString("\n" + edge.Render("╰"+strings.Repeat("─", bfill)) + br + edge.Render("─╯"))
			return b.String()
		}
	}
	b.WriteString("\n" + edge.Render("╰"+strings.Repeat("─", innerW)+"╯"))
	return b.String()
}

func truncate(s string, w int) string {
	if w <= 0 {
		return ""
	}
	if lipgloss.Width(s) <= w {
		return s
	}
	if w == 1 {
		return "…"
	}
	out := []rune(s)
	for lipgloss.Width(string(out)) > w-1 && len(out) > 0 {
		out = out[:len(out)-1]
	}
	return string(out) + "…"
}

func padRight(s string, w int) string {
	if lipgloss.Width(s) >= w {
		return truncate(s, w)
	}
	return s + strings.Repeat(" ", w-lipgloss.Width(s))
}

func bar(value, maxV, width int, c lipgloss.Color) string {
	return barOn(value, maxV, width, c, cCanvas)
}

func barOn(value, maxV, width int, c, bg lipgloss.Color) string {
	if width < 1 {
		return ""
	}
	if maxV <= 0 {
		maxV = 1
	}
	f := value * width / maxV
	if f < 0 {
		f = 0
	}
	if f > width {
		f = width
	}
	if value > 0 && f == 0 {
		f = 1
	}
	return lipgloss.NewStyle().Foreground(c).Background(bg).Render(strings.Repeat("━", f)) +
		lipgloss.NewStyle().Foreground(cRule).Background(bg).Render(strings.Repeat("─", width-f))
}

func sparkline(values []int, width int, c lipgloss.Color) string {
	blocks := []rune("▁▂▃▄▅▆▇█")
	if len(values) == 0 {
		return stRule.Render(strings.Repeat("─", width))
	}
	maxV := 0
	for _, v := range values {
		if v > maxV {
			maxV = v
		}
	}
	if maxV == 0 {
		maxV = 1
	}
	var b strings.Builder
	for i := 0; i < width; i++ {
		idx := i * len(values) / width
		if idx >= len(values) {
			idx = len(values) - 1
		}
		lvl := values[idx] * (len(blocks) - 1) / maxV
		if lvl < 0 {
			lvl = 0
		}
		b.WriteRune(blocks[lvl])
	}
	return lipgloss.NewStyle().Foreground(c).Render(b.String())
}

// keyHints renders rounded keycap pills + labels and composes only the pairs
// that fit. Pairs stay whole: a pair that does not fit is dropped, never cut,
// and a single-space gap keeps the bar inside a normal 120-column terminal.
func keyHints(width int, pairs ...string) string {
	sep := lipgloss.NewStyle().Foreground(cRule).Background(cCanvas).Render(" ")
	gapW := lipgloss.Width(sep)
	var parts []string
	used := 0
	for i := 0; i+1 < len(pairs); i += 2 {
		part := softPill(pairs[i], cText, cKeyBg) +
			lipgloss.NewStyle().Foreground(cSubtext).Background(cCanvas).Render(" "+pairs[i+1])
		w := lipgloss.Width(part)
		if len(parts) > 0 {
			w += gapW
		}
		if width > 0 && used+w > width {
			break
		}
		parts = append(parts, part)
		used += w
	}
	return strings.Join(parts, sep)
}

func humanTokens(n int) string {
	if n >= 1000 {
		return fmt.Sprintf("%.1fk", float64(n)/1000)
	}
	return fmt.Sprint(n)
}
