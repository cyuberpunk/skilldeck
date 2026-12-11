package main

import (
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"sort"
)

type State int

const (
	On State = iota
	Manual
	Off
)

func (s State) String() string { return [...]string{"on", "manual", "off"}[s] }

type Skill struct {
	Name, Desc, Source string
	Chars              int  // bytes this skill's catalog line costs while "on"
	Est                bool // Chars is an estimate, not measured from the real prompt
	Cur, Want          State
	Locked             bool // hidden by its own frontmatter: "on" is not reachable via config
}

// Price is $/Mtok for the model of the session that wrote snapshot.json.
type Price struct {
	ID        string  `json:"id"`
	Input     float64 `json:"input"`
	CacheRead float64 `json:"cacheRead"`
}

type Data struct {
	Skills          []*Skill
	ignored, manual []string
	Price           *Price
}

func agentDir() string {
	if d := os.Getenv("PI_CODING_AGENT_DIR"); d != "" {
		return d
	}
	h, _ := os.UserHomeDir()
	return filepath.Join(h, ".omp", "agent")
}

func ompJSON(v any, args ...string) error {
	out, err := exec.Command("omp", args...).Output()
	if err != nil {
		return err
	}
	return json.Unmarshal(out, v)
}

func readJSON(path string, v any) {
	if b, err := os.ReadFile(path); err == nil {
		_ = json.Unmarshal(b, v)
	}
}

type known struct{ Desc, Source string }

func Load() (*Data, error) {
	dir := filepath.Join(agentDir(), "skillmgr")
	var listed struct {
		Skills []struct {
			Name, Description, Source string
			Hide                      bool
		}
	}
	if err := ompJSON(&listed, "skill", "list", "--json"); err != nil {
		return nil, err
	}
	d := &Data{}
	if err := ompJSON(&d.ignored, "config", "get", "skills.ignoredSkills"); err != nil {
		return nil, err
	}
	if err := ompJSON(&d.manual, "config", "get", "skills.manualSkills"); err != nil {
		return nil, err
	}
	var snap struct {
		Model  *Price         `json:"model"`
		Skills map[string]int `json:"skills"`
	}
	readJSON(filepath.Join(dir, "snapshot.json"), &snap)
	d.Price = snap.Model

	// Ignored skills vanish from `omp skill list`, so remember what we saw.
	catalog := map[string]known{}
	readJSON(filepath.Join(dir, "catalog.json"), &catalog)
	seen := map[string]bool{}
	add := func(name, desc, src string, hide bool) {
		seen[name] = true
		s := &Skill{Name: name, Desc: desc, Source: src}
		if slices.Contains(d.ignored, name) {
			s.Cur = Off
		} else if hide {
			s.Cur = Manual
			s.Locked = !slices.Contains(d.manual, name)
		}
		s.Want = s.Cur
		s.Chars = snap.Skills[name]
		if s.Chars == 0 {
			s.Chars, s.Est = len("- "+name+": "+desc+"\n"), true
		}
		d.Skills = append(d.Skills, s)
	}
	for _, l := range listed.Skills {
		catalog[l.Name] = known{l.Description, l.Source}
		add(l.Name, l.Description, l.Source, l.Hide)
	}
	for _, name := range d.ignored {
		if k, ok := catalog[name]; ok && !seen[name] {
			add(name, k.Desc, k.Source, false)
		}
	}
	sort.Slice(d.Skills, func(i, j int) bool { return d.Skills[i].Name < d.Skills[j].Name })
	if b, err := json.Marshal(catalog); err == nil {
		_ = os.MkdirAll(dir, 0o755)
		_ = os.WriteFile(filepath.Join(dir, "catalog.json"), b, 0o644)
	}
	return d, nil
}

// Tokens sums the catalog cost of skills in state On, ~4 chars per token.
func (d *Data) Tokens(pending bool) int {
	chars := 0
	for _, s := range d.Skills {
		st := s.Cur
		if pending {
			st = s.Want
		}
		if st == On {
			chars += s.Chars
		}
	}
	return (chars + 3) / 4
}

func (d *Data) Dirty() bool {
	for _, s := range d.Skills {
		if s.Cur != s.Want {
			return true
		}
	}
	return false
}

// Lists returns the ignoredSkills/manualSkills values for the wanted states.
// Entries we do not manage (globs, unknown names) are kept untouched.
func (d *Data) Lists() (ignored, manual []string) {
	managed := map[string]bool{}
	for _, s := range d.Skills {
		managed[s.Name] = true
	}
	keep := func(old []string) []string {
		out := []string{}
		for _, n := range old {
			if !managed[n] {
				out = append(out, n)
			}
		}
		return out
	}
	ignored, manual = keep(d.ignored), keep(d.manual)
	for _, s := range d.Skills {
		switch {
		case s.Want == Off:
			ignored = append(ignored, s.Name)
		case s.Want == Manual && !s.Locked:
			manual = append(manual, s.Name)
		}
	}
	sort.Strings(ignored)
	sort.Strings(manual)
	return
}

func (d *Data) Apply() error {
	ignored, manual := d.Lists()
	for key, list := range map[string][]string{"skills.ignoredSkills": ignored, "skills.manualSkills": manual} {
		b, _ := json.Marshal(list)
		if out, err := exec.Command("omp", "config", "set", key, string(b)).CombinedOutput(); err != nil {
			return &applyErr{key, string(out)}
		}
	}
	return nil
}

type applyErr struct{ key, out string }

func (e *applyErr) Error() string { return "set " + e.key + ": " + e.out }
