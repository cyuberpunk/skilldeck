# REFACTOR.md

Handoff document for the skilldeck refactor. Written 2026-12-12 (late evening, WIB) so another agent can pick up the work with no lost context. Companion to MEMORY.md, which holds the full session history (see its Section 12 for the evening session this document summarizes).

Last progress snapshot: 2026-12-15, Section 7.

## 1. Purpose and handoff context

- Repo: /Users/cyuber/project/skill-manager on the owner's Mac (git remote cyuberpunk/skilldeck, module name skilldeck). Current branch main, HEAD 745b2f7. The opening brief named local/desktop-v1 at 730597a; see Section 7 for the live status.
- Live Doop canvas "skilldeck Desktop (Tauri)": https://doop.cyuber.work/c/Sy4bpYWdIF (pass agent_name "lead" or "Engineering Lead" consistently on Doop calls).
- Full history and decisions: MEMORY.md (gitignored, local only, so it must be read from this Mac). Spec and plan docs: SPEC.md, DESIGN.md, CONSTRAINTS.md, tasks/plan.md, tasks/todo.md, AGENTS.md.
- Read order for a new agent: MEMORY.md, then this file, then CONSTRAINTS.md, then open the Doop links in Section 2.

Standing constraints:

1. Documents, code, comments, and commits are written in English (chat with the owner is in Indonesian). No em dashes in files (MEMORY.md rule 2.1).
2. Work locally only. Do not commit, push, open a PR, merge, tag, or release unless the owner asks in that session. Never release without explicit approval.
3. Engine is the single writer of state and symlinks. CLI, TUI, Desktop, and the MCP server only call the engine.
4. Doop: always reuse and update existing frames in place. Never duplicate or create new Design frames. New states go in as component variants inside the existing component on the Components page.
5. Light mode palette is crisp black and white: --color-accent #14161B, --color-accent-soft #E6E8EC, --color-on-accent #FFFFFF. Dark mode keeps the amber accent #E9B44C (on-accent #1A1403). This overrides the older "one amber accent in both themes" note in MEMORY.md Section 5.
6. Icons are Reicon outline (reicon@1.2.6, https://reicon.dev/icon/).
7. Quality bar is CONSTRAINTS.md. Do not weaken it to make a change pass.

## 2. Doop reference links (verified)

Every ID below was checked against get_canvas on Sy4bpYWdIF on 2026-12-12 at about 23:55 WIB. The canvas has 63 frames: 38 on Design and 25 on the Components page. Link format: https://doop.cyuber.work/c/Sy4bpYWdIF?frame=<frame id>.

- Canvas root: https://doop.cyuber.work/c/Sy4bpYWdIF
- Design page: 9Si8eVReJL (38 frames, paired dark left at x 120 and light right at x 1480, except where noted)
- Components page: page-mximvwu6 (25 component main frames, background #0C0F14)

Note on approval status: the Design frames edited in the evening session now show needs_review (they were ready_for_dev earlier on 2026-12-12). The four newer Skills frames (global and project all scopes) are draft. Treat the live frames as the current design truth, but do not assume owner re-approval.

### 2.1 Skills view frames (primary refactor target)

| Screen | Theme | Frame ID | Link | Size | Status | What it shows |
|---|---|---|---|---|---|---|
| Skills project (all scopes), tall | dark | GQuLUyK5Ho | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=GQuLUyK5Ho | 1280x1640 | draft | Project skills with all scope groups, Skill tree active on the right, Skill tree legend at the bottom |
| Skills project (all scopes), tall | light | hEXfQWNiHW | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=hEXfQWNiHW | 1280x1640 | draft | Light twin of the above, with the black pill + Add Skill button and the Skill tree legend |
| Skills project (short), Inspector active | dark | -IQ_miktjY | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=-IQ_miktjY | 1280x880 | needs_review | Standard window, project skills, merged Inspector on the right (named "Skills, dark" in Doop) |
| Skills project (short), Inspector active | light | s7rAxMjRIh | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=s7rAxMjRIh | 1280x880 | needs_review | Light twin of the above (named "Skills, light" in Doop) |
| Repo switcher | dark | WOMhTWYpxx | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=WOMhTWYpxx | 1280x880 | needs_review | Project skills with the repo or project dropdown open, Global pinned first |
| Repo switcher | light | xcImdqHRU4 | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=xcImdqHRU4 | 1280x880 | needs_review | Light twin; placed below the dark one at x 120, y 17720 instead of beside it |
| Skills global | dark | fLI_K4AUsC | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=fLI_K4AUsC | 1280x1320 | draft | Global skills view (the future default landing) |
| Skills global | light | 7wGTpKWOWp | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=7wGTpKWOWp | 1280x1320 | draft | Light twin of the above |
| Favourites and tags | dark | 1u76DQbTuT | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=1u76DQbTuT | 1280x880 | needs_review | Favourites and personal tags, scope icons in the right column |
| Favourites and tags | light | bsXUJKe2Ay | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=bsXUJKe2Ay | 1280x880 | needs_review | Light twin of the above |

The six project Skills frames with the Inspector | Skill tree switch are hEXfQWNiHW, GQuLUyK5Ho, -IQ_miktjY, s7rAxMjRIh, WOMhTWYpxx, xcImdqHRU4. The ten skill-list frames with rounded-elbow tree connectors are those six plus fLI_K4AUsC, 7wGTpKWOWp, 1u76DQbTuT, bsXUJKe2Ay.

### 2.2 Skill lifecycle and add flows

| Screen | Theme | Frame ID | Link | What it shows |
|---|---|---|---|---|
| Import | dark | CUOvz706qy | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=CUOvz706qy | Import or adopt existing skills into the library |
| Import | light | V5GbWiG4h9 | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=V5GbWiG4h9 | Light twin |
| Add source | dark | Pe44mF8_65 | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=Pe44mF8_65 | Add skills from a source |
| Add source | light | rRCzvZxLHc | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=rRCzvZxLHc | Light twin |
| Versions | dark | 0mwiHPawOZ | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=0mwiHPawOZ | Skill sources, update, current, pinned states |
| Versions | light | uUCuMkG-AV | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=uUCuMkG-AV | Light twin |

There is no separate Archive screen on the canvas; archived skills appear as a group inside the Skills view.

### 2.3 Other screens (complete map of the Design page)

| Screen | Dark | Light |
|---|---|---|
| MCP | Cotn2KZV9C https://doop.cyuber.work/c/Sy4bpYWdIF?frame=Cotn2KZV9C | E3ltS6qyGu https://doop.cyuber.work/c/Sy4bpYWdIF?frame=E3ltS6qyGu |
| Agents | Dp7OO7x58S https://doop.cyuber.work/c/Sy4bpYWdIF?frame=Dp7OO7x58S | qaKYKLO50I https://doop.cyuber.work/c/Sy4bpYWdIF?frame=qaKYKLO50I |
| Profiles | mcAakdanqx https://doop.cyuber.work/c/Sy4bpYWdIF?frame=mcAakdanqx | 80U8S0CwL7 https://doop.cyuber.work/c/Sy4bpYWdIF?frame=80U8S0CwL7 |
| Profile detail | pIPXm_8Hjm https://doop.cyuber.work/c/Sy4bpYWdIF?frame=pIPXm_8Hjm | URZicSCqbE https://doop.cyuber.work/c/Sy4bpYWdIF?frame=URZicSCqbE |
| Profile edit | jAPujPoudn https://doop.cyuber.work/c/Sy4bpYWdIF?frame=jAPujPoudn | FQgMAWCiYj https://doop.cyuber.work/c/Sy4bpYWdIF?frame=FQgMAWCiYj |
| Usage | gkTzL9zgRZ https://doop.cyuber.work/c/Sy4bpYWdIF?frame=gkTzL9zgRZ | 0hk_k9KjAW https://doop.cyuber.work/c/Sy4bpYWdIF?frame=0hk_k9KjAW |
| First run (960x620) | qKNfwK6Hc7 https://doop.cyuber.work/c/Sy4bpYWdIF?frame=qKNfwK6Hc7 | _k3IH6qhp3 https://doop.cyuber.work/c/Sy4bpYWdIF?frame=_k3IH6qhp3 |
| Custom agent paths | RNOAs_mUMu https://doop.cyuber.work/c/Sy4bpYWdIF?frame=RNOAs_mUMu | ql6KKKAFFa https://doop.cyuber.work/c/Sy4bpYWdIF?frame=ql6KKKAFFa |
| Use from an agent | zErPsAgJKB https://doop.cyuber.work/c/Sy4bpYWdIF?frame=zErPsAgJKB | 9lbdHvOeLV https://doop.cyuber.work/c/Sy4bpYWdIF?frame=9lbdHvOeLV |

Showcase frames (not themed pairs):

| Showcase | Frame ID | Link | Status |
|---|---|---|---|
| Brand, mark sheet | X8sYsdWTQ3 | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=X8sYsdWTQ3 | ready_for_dev |
| Components, primitives | k5rASJCwag | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=k5rASJCwag | needs_review |
| Components, headers and rows | rsGEz5TD_W | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=rsGEz5TD_W | ready_for_dev |
| Components, rows continued | lK-9MWEobk | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=lK-9MWEobk | ready_for_dev |

### 2.4 Reusable components (Components page page-mximvwu6)

Component ID is the id used by <doop-use>; main frame ID is the frame that holds the component on the Components page and is what the link opens.

| Component | Component ID | Main frame ID | Link | Signature and notes |
|---|---|---|---|---|
| SkillList | clq7244c43 | c_V7sKn4yX | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=c_V7sKn4yX | SkillList(grouping: scope, collection, flat; default scope). Main section with the 360 px search plus Scope, Collection, Flat segmented control. Frame fitted to 709x1073. |
| SkillRow | cjp3j7kgd9 | PKHKb7eXzp | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=PKHKb7eXzp | SkillRow(mark: none, both, link; state: idle, hover, selected; name; where; cost). 162 instances. Holds the selected-row indicator (see below). |
| SearchField | cwkjh6kuzl | ZN38BWYOXb | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=ZN38BWYOXb | Search in the list toolbar (360 px in the Skills filterbar) |
| SectionHeader | ctjrzh1o1h | DyYooeJLJb | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=DyYooeJLJb | Project folder header, for example ~/franplus/{.agents, .grok, .devin, .claude}/skills |
| ScopeHeader | c93qpnyuv6 | 3b7JfQ3eBS | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=3b7JfQ3eBS | Header for GLOBAL, POOL, OFF, BROKEN groups |
| ScopeChip | camsghtxwl | 0hWsqnorZf | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=0hWsqnorZf | Scope label: both, global, project, pool, off, broken |
| LegendRow | cvklsqq7ui | WTHcEYr_14 | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=WTHcEYr_14 | Scope legend line in the rail |
| AgentRow | cgkzotx2v5 | L5GSvC_ffw | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=L5GSvC_ffw | Inspector "active in" row: agent, folder path, on/off toggle |
| SidebarItem | cj6gatax9d | i23csOAsnE | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=i23csOAsnE | Left rail navigation; its outside indicator is the pattern the SkillRow selection follows |
| RepoRow | c34xrrbhim | fcj7u1ZN09 | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=fcj7u1ZN09 | Repo switcher rows |
| TagChip | ct62cvnewr | eOABKDDLfF | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=eOABKDDLfF | Personal tags in the inspector |
| Button | cwyt5790ry | 4dhxdJdZDk | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=4dhxdJdZDk | + Add Skill pill and other actions |
| IconButton | cemv2e051h | ZiVUHu1foq | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=ZiVUHu1foq | Icon-only toolbar actions |
| Toggle | cw91zktbu3 | OP_mLUW3s_ | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=OP_mLUW3s_ | On/off switches |
| StatTile | c3kmv6o0dt | VB2EFoMxld | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=VB2EFoMxld | Summary strip numbers |
| CheckRow | ci8l1hj2cw | B6JyemUGS5 | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=B6JyemUGS5 | Candidate skills in import or add dialogs |
| DialogCard | crjs7uxj4e | MlNc3P3paa | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=MlNc3P3paa | Modal shell, candidate for adopt and duplicate resolution dialogs |
| Field | ca869hr8pi | KMIQw-WvVB | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=KMIQw-WvVB | Labelled input in dialogs |
| ProfileRow | cs1fc15cdt | GzLaqO5449 | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=GzLaqO5449 | Profiles in the rail |
| BrandMark | ct43uhwqv9 | l9W5JCLVDO | https://doop.cyuber.work/c/Sy4bpYWdIF?frame=l9W5JCLVDO | Brand mark |

Other components on the page, not used by the Skills view: ServerRow c47pd9l2ql (frame -fR8G4mnhY), AgentListRow c8l8wb1g50 (frame yPNybmjQDJ), VersionRow ce1sdr6svs (frame 1iDRmOgM0Q), ProfileListRow co35zjnspo (frame twF4UqU4Cy), SessionRow chz4hjfayq (frame zci7aMNBBL).

SkillList variants (one component, prop grouping):

- Scope (default): grouped by project or global folder and by scope (GLOBAL, POOL, OFF, BROKEN), with rounded-elbow tree connectors. Purpose: see where each skill is installed, what is active per project or globally, and what is duplicated or broken.
- Collection: grouped by the GitHub owner or profile and source repo prefix, original capitalization kept. Purpose: browse skills by where they came from. 13 groups, 19 skills, each shown once: obra/superpowers (brainstorming, systematic-debugging), anthropics/skills (docx-tools, pdf-tools, xlsx-report), anthropics/knowledge-work-plugins, garrytan/gstack (design-review), pbakaus/impeccable, rewrite-rs/skills (async-rust, rust-errors), vercel-labs/agent-skills (react-best-practices), Agents365-ai/mermaid-skill, Docsbook-io/docs-skills, Nutlope/hallmark, SylphAI-Inc/skills, WHQ25/agent-canvas, and local (hand-written) (documentation-and-adrs, planning-and-task-breakdown, diagnose). It is not grouped by topic categories (coding, design, rust, review, writing); that first attempt was corrected.
- Flat: one alphabetical list, no group headers, no tree lines, scope mark in the right column. Purpose: scan and search all skills quickly. The project vs global distinction listed as pending in the opening brief shipped on 2026-12-13 (Section 5.1).

SkillRow selected state (verified in the component CSS):

- Accent bar outside the left edge: .row[data-state="selected"]::before with left -6px, width 2px, top 9px, bottom 9px.
- Full highlight overlay: .row-selbg with left 2px, right 0, border-radius 8px, background var(--color-raised). It starts 2 px inside the row, leaving a 6 px gap from the bar (the "6, 6, 2 px" spacing), and spans across the tree connector column to the right edge of the row.
- Scope icon sits in the right-aligned 18 px suffix column.

Scope color tokens (dark / light): both #7FD1AE / #1C7A57, global #8FB0E0 / #3A6AA8, project #E9B44C / #9A6A12, pool #C3A6E8 / #6C4B9C, off #6E7A8C / #79828F, broken #E5797A / #B23B38.

## 3. Locked product target and user flow (Babak 1 and 2)

Babak 1, target:

- Daily workflow is switching between projects: manage, clean up, archive, and add skills and symlinks.
- Global is the source of truth: ~/.agents/library/skills/.
- Detect skills installed manually in a project only, flag them, and propose moving or adopting them into global.
- Full 1:1 parity between CLI, TUI, and Desktop.

Babak 2, flow:

- Global skills is the default landing screen, with on, off, and archive states, grouping, and an estimated token cost when a skill is invoked.
- Project skills are reached through the project or repo dropdown, which also adds or detects project folders.
- A Sync button is required before changes are applied. Changes are synced explicitly, not applied live or automatically.
- Must-have features only, no bloat.

## 4. What is already aligned in Doop (done)

All applied in place, no new Design frames.

- [x] Scope icons moved to the right suffix column (18 px) in SkillRow, list headers, and Favourites.
- [x] Inspector merged: "Folders" and "Active in" became one "active in · 3 of 4" section (AgentRow with folder icon, path, toggle, plus a "stored in" line). All dir and link tags on agents removed (symlinks apply to skills only). "+ Add another agent" is a full-width bordered button.
- [x] Filterbar standardized: 360 px search plus Scope | Collection | Flat segmented control across project, global, and Favourites frames.
- [x] Project scope and Skill tree synced 1:1: Inspector | Skill tree switch on the 6 project frames; merged project folder header ~/franplus/{.agents, .grok, .devin, .claude}/skills (5 skills), separate BOTH group removed; Reicon outline suffix icons box2 (source), link4 (symlink), copy3 (copy CTA) with a single-line hover tooltip (max-width 600px); rounded-elbow connectors (1px solid var(--color-line), border-bottom-left-radius 7px) on the 10 skill-list frames.
- [x] Skill tree bottom legend (hEXfQWNiHW, GQuLUyK5Ho): red dot plus red box2 = Duplicate data (copied in project and global, not symlinked, for example planning-and-task-breakdown); global outline plus link4 in global blue = Linked from global (for example impeccable); box2 = Source (local folder in this project); link4 = Symlink (link to a source skill in this project).
- [x] Selected skill row indicator with outside-left bar and full overlay, 6, 6, 2 px spacing, on hEXfQWNiHW, GQuLUyK5Ho, fLI_K4AUsC, 7wGTpKWOWp, -IQ_miktjY, s7rAxMjRIh, WOMhTWYpxx, xcImdqHRU4, and SkillList clq7244c43. Old per-frame CSS that clipped the overlay (left: 32px) was replaced.
- [x] Light mode + Add Skill: circle icon button on hEXfQWNiHW replaced by a black pill + Add Skill with white text, matching dark GQuLUyK5Ho. s7rAxMjRIh and xcImdqHRU4 already had it.
- [x] SkillList Scope, Collection (by GitHub owner/repo), and Flat variants on c_V7sKn4yX. Also fixed: SKILL header label in Scope lines up with skill names (x = 103); frame fitted so BROKEN shows in full.
- [x] SkillList Flat variant distinction, applied in place on 2026-12-13. Every flat row carries one scope pin in the right column: project ring for a source folder in this project, link4 for a symlink, green globe for linked from global, red dot plus red ring for duplicate data, globe for global only, and the pool, off and broken marks. A four line legend sits under the flat list. SkillRow (cjp3j7kgd9) gained the source, dupe, global, pool, off and broken marks and now draws link as the outline link4.

## 5. Design and code refactor checklist (opening brief; live status in Section 7)

### 5.1 Pending in Doop

- [x] 1. SkillList Flat variant: make project skills visually distinct from skills symlinked to global (and from global-only, pool, off, broken), with a clear icon, color, or badge, in light and dark. Done on 2026-12-13: SkillRow gained the source, dupe, global, pool, off and broken marks, every flat row passes one, and a four line legend was added under the flat list. Verified with screenshots in dark and light by temporarily flipping the SkillList main frame to grouping=flat, then restoring it to scope. The six project frames now mark planning-and-task-breakdown as dupe and mark the two project source rows as source.
- [ ] 2. Apply remaining Babak 2 and Babak 3 items to the Design frames once the owner confirms (see open questions 1 and 6): Global-first default landing, explicit Sync button bar, adopt prompt for manual project-only installs, duplicate-data resolution CTA. Do this in place or as component variants, never as new Design frames.

### 5.2 Code refactor targets (/Users/cyuber/project/skill-manager)

Skills page code landed locally on 2026-12-13 (uncommitted, no push). Done in apps/desktop/src/views/skills.ts: project and global grouping, collection by the source label with original capitalization, a flat alphabetical list where every row carries the scope pin and legend, the 360 px filterbar with Scope | Collection | Flat, the + Add Skill pill, the selected row indicator, the merged Inspector section (active in, stored in, add another agent, Archive as its own action), the Inspector | Skill tree switch with a sticky four line legend, and a duplicate resolve button that runs cleanup with the global root as the kept root. Pool skills are no longer bucketed under project. apps/desktop/src/ui/icons.ts now carries the outline box2 and link4 marks and the corrected pool wording. The one click Turn off everywhere button is now wired through apps/desktop/src/app.ts.

Visual QA round on 2026-12-13 (same batch, uncommitted). The app icon was recomposed with the standard macOS margin and regenerated for every size. The traffic lights are centered on the 52 px custom title bar through trafficLightPosition (x 20, y 29) in apps/desktop/src-tauri/tauri.conf.json, measured at 28 px against a 27.75 px header center. Light mode accent tokens were stale, so apps/desktop/src/styles/tokens.css was regenerated from Doop and + Add Skill is now black with white text. The filterbar search and the Scope | Collection | Flat control sit at the two ends again, and the selected row pin is vertically centered and follows the accent token.

Owner follow-up on the same batch: the chrome left padding grew to 108 px so the traffic lights no longer crowd the brand mark, the theme toggle and reload became Reicon icon buttons (sun and moon3 filled, refresh outline, added to apps/desktop/src/ui/icons.ts with the two button swaps in apps/desktop/src/app.ts), and Collection grouping now draws the rounded elbow tree as well, while Flat stays a plain alphabetical list.

Sync and Turn off everywhere landed on 2026-12-13 (same uncommitted batch). Every link toggle and Turn off everywhere only stages a change; the Sync bar under the toolbar shows the staged count and writes on Sync, with Discard to drop the queue. The bar uses attachSkill and detachSkill and reports skip real dir. window.confirm is a no-op in the Tauri WKWebView, so all four destructive buttons now arm on the first click (red Confirm) and run on the second. The both state is one green globe in the list, flat legend, tree, and tree legend; Doop frames hEXfQWNiHW and GQuLUyK5Ho were edited in place to match. Known engine limit: attach() needs a library copy, so a skill that exists only as a repository-copy symlink cannot be relinked after Sync removes its last link.

Explicit link scope fix, blocker #8, on 2026-12-13 (same uncommitted batch). Root cause: a link target is a relative root such as `.claude/skills`, and `_root_scope` in packages/engine/skill_manager.py always returned global when the root existed in both the home and selected repo target lists. Project toggles, Sync, adopt, and copy therefore wrote home symlinks instead of repository links. The engine now accepts an explicit `--scope global|project` on attach, detach, adopt, and copy, validates the root against that scope, and writes into the matching base. Omitting `--scope` keeps the old global-first inference for the TUI and all-root commands. `scan()` rows now carry an additive `targets: [{root, scope, kind, path}]` list with absolute paths while `links` stays for old consumers. The desktop sends the selected repo plus the scope, stages changes keyed by name, scope, and root with the repository captured at staging time, and reads inspector and tree state from scoped targets. A project panel counts only project targets as active, `stored in` and Open folder use the absolute target path, and the tree unions agent project roots with project target roots so a root with no installed agent still appears. Tests: packages/engine/test_targets.py covers project attach, global attach, twin detach, wrong-scope refusal, and removal of a repo-only symlink whose target is outside the library, all in a temp home and temp repo; apps/desktop/src/views/skills.test.ts covers dual-scope staging, Turn off everywhere across both scopes, a tree root without an installed agent, and the scoped inspector path. Verified in the app on franplus: a global skill selected in the project panel read `ACTIVE IN · 0 OF 11`, impeccable read `1 OF 11` with `stored in /Users/cyuber/project/franplus/.claude/skills/impeccable`, and a project toggle staged `staged link .agents/skills in this project` before Discard. Later the same day a clean temporary home and repository ran with CFFIXED_USER_HOME, so the sandboxed app finally had a safe write target. Sync wrote `.agents/skills/alpha` into the temporary repository only, the temporary home had no `.agents/skills`, and a second Sync removed the link while the library copy stayed. A repo-only symlink can now be turned off too: detach removes any symlink and leaves its real source folder, while relinking still needs a library copy, so Adopt first.

Repair panel landed on 2026-12-13 (same uncommitted batch). The Skills toolbar now has a Repair button that replaces the inspector with a maintain panel: dangling links, duplicate data, real folders, and global links, with Audit, Repair, Import, and Turn off all global. Turn off all global appears only in global scope. Audit only reads. Repair relinks global links or removes dangling project links. Import opens the existing import view for the selected scope, and Add Skill now inspects that project instead of only the global roots. Turn off all global stages every global link off and leaves the write to Sync, behind the shared Confirm arm. packages/engine/skill_manager.py skips a real folder whose SKILL.md is itself a symlink, with reason external SKILL.md, so the Tersio pstack folder cannot be moved by Import. Verification: pnpm -C apps/desktop check, 42 desktop tests, python3 packages/engine/test_targets.py, make test, make check-constraints, and a live light and dark check of the panel in the owner app.

IPC bridge boot fix on 2026-12-13 (same uncommitted batch). The boot status could show `repos: TypeError: Cannot read properties of undefined (reading 'invoke') | profiles: TypeError: Cannot read properties of undefined (reading 'invoke')` even though the later views loaded. The first two `engine()` calls ran before `window.__TAURI_INTERNALS__` existed on an intermittent cold webview start. apps/desktop/src/engine.ts now awaits a module-level `waitForBridge()` that polls the bridge every 20 ms for up to 2000 ms before `invoke`; apps/desktop/src/engine.test.ts covers the delayed bridge. `pnpm -C apps/desktop check`, 43 desktop tests, `make test`, and `make check-constraints` pass.

Three repair limits closed on 2026-12-13 (same uncommitted batch). Turn off all global now skips every name in the engine whitelist, and the app reloads the whitelist before staging and refuses the bulk off if that reload fails, so a tool protected after boot stays on. The live whitelist was expanded to codebase-memory, cua-driver, ego-browser, karpathy-guidelines, skilldeck, and tersio; pstack is a real folder and is never a link. Because those six own every live global link, the action now stages zero links and reports the kept tools. Profiles keep their global list unless the owner picks Apply with global: the normal Apply to project passes --no-global, and the global variant puts the on/off impact in the button title and arms through the shared Confirm step. Project repair now runs relink, import --project-only, then prune; relink repoints project symlinks whose content matches the library, leaves real folders, and reports content conflicts. Engine tests cover project-only import and relink, including a no-library skip, a dry run, a repoint, and a content conflict. apps/desktop/src/views/skills.test.ts covers the whitelist skip, the all-protected no-op message, and the project repair button. `pnpm -C apps/desktop check`, 47 desktop tests, `make test`, and `make check-constraints` pass. The macOS session was locked at report time, so the new actions were not rechecked in the window.

Dock icon fix on 2026-12-13 (same uncommitted batch). The owner first attached a brand mark sheet, a Doop export whose mark is the four BRAND paths in apps/desktop/src/ui/icons.ts; the black belongs to the sheet card. A later `Subtract (1).svg` was an intermediate. The final art is the owner's CandyIcons appiconset (m09828). Its 1024-mac file is WebP with a png name; it was converted, cropped to the alpha bbox, and scaled to a 1024 full bleed source with a black sd, and `pnpm tauri icon src-tauri/app-icon.png` regenerated the set. The current icns hashes 75fb5d0fa8cee1cb63c2990c40d1d2374ac671f4 and the bundle copy matches. icons/AppIcon.icon is a macOS 26 layered icon: one 1024 mark layer on a black fill, assembled with Glassmith and compiled by Tauri's actool step into Assets.car with CFBundleIconName Icon. On macOS 26 it is the primary icon and removes the legacy light plate. The system still keeps a safe area, so NSRunningApplication.icon has an alpha bbox of 69,78 to 955,963 of 1024. tauri build now needs actool from Xcode for the layered icon. The legacy icns remains the fallback. A bare target/debug/skilldeck-desktop has no bundle identifier and always gets the generic exec icon; a runtime setApplicationIconImage attempt did not change it and was removed. Launch the .app or pnpm tauri dev, and restart a running instance after an icon change.

Whitelist CTA and View/UI landed on 2026-12-14 (same uncommitted batch). The engine already had a whitelist at `skill-state.json` -> `whitelist.skills`, and bulk off already skipped it, but the desktop app had no way to see or edit it. apps/desktop/src/engine.ts now exposes `loadWhitelist()` and `setWhitelistSkill()`, apps/desktop/src/views/skills.ts adds a `Protected N` toolbar pill and a panel that lists every protected skill with Unprotect, plus a protected chip and a Protect or Remove protection CTA in the inspector. apps/desktop/src/app.ts wires the panel and both CTAs, and apps/desktop/src/styles/app.css styles only the Skills block. Verified in a temp home and the debug app: the panel listed alpha, and Unprotect removed it from the whitelist while leaving its links alone. CUA mouse clicks need the app activated first; background clicks on the WKWebView are ignored. `pnpm -C apps/desktop check`, 49 desktop tests in 6 files, `make test`, and `make check-constraints` pass. No commit, push, PR, merge, tag, or release.

- [ ] packages/engine/skill_manager.py (2943 lines):
  - Skill lifecycle: add (add_source, line 2170) copies SKILL.md folders into ~/.agents/library/skills/<name>, where they stay off until attached. import or adopt (import_existing, line 2288) handles manual installs. off keeps the library copy. archive (archive, line 716; archive_skill, line 992) moves a skill to ~/.agents/library/archive/<name>-<stamp>. purge (purge_skill, line 1140) is the second delete step.
  - Global off: set_global (line 693) removes global symlinks and keeps the library copy.
  - Skill pool: POOL = ".dsh/skills-ondemand" (line 90) is read-only and legacy. scan() only flags a known skill if (home / POOL / name).is_dir() (about line 335), so pool-only skills never appear. attach() (line 647) only reads from the library and raises "not in library" (line 652). No command manages the pool; the only use is the read-only filter scan --scope pool. Not on-demand loading: pool skills are full local folders, never loaded by AGENT_ROOTS (packages/engine/session.py lines 19 to 27), and never touched by repair.
  - Scope priority in scan(): both, global, project, archived, pool, broken, off, orphan.
  - Duplicate detection: project copy plus global copy that is not symlinked (the red Duplicate data state). Resolution behavior depends on open question 4.
  - Engine gaps from MEMORY.md: repos, profile write and apply, versions update and pin, config write.
- [ ] apps/cli/skilldeck/main.go and apps/cli/skilldeck/view.go: TUI is the reference behavior. global <name> off removes symlinks and keeps the library copy ("not linked anywhere: library only", view.go line 379). Scope legend includes "staged in the on-demand pool, not linked yet" (view.go line 1356).
- [ ] apps/desktop/src/views/skills.ts and apps/desktop/src/ui/icons.ts:
  - Align the Desktop Skills view with the updated Doop specs (right scope column, merged Inspector, 360 px filterbar with Scope | Collection | Flat, Skill tree and legend, selected-row indicator, + Add Skill pill, light black and white palette).
  - Fix the SCOPE_MEANING tooltip apps/desktop/src/ui/icons.ts:89 ("on demand pool, loaded only when invoked") and the matching suffix title in views/skills.ts:130, which contradict the engine, the TUI legend, and the pool README.
  - Fix apps/desktop/src/views/skills.ts:113-114, which buckets pool skills under the project group.
  - Align Desktop global off with TUI/CLI: Disable (disableSkill, views/skills.ts about line 245) calls archiveSkill, so Disable archives instead of unlinking. Depends on open question 2.
- [ ] After any change: make test, make check-constraints, pnpm -C apps/desktop check. Use a temporary --home when touching skill targets.

## 6. Open questions for the user before coding

From MEMORY.md Section 12.4. Confirm these before changing engine or UI behavior.

Answered by the owner on 2026-12-13, for the Skills page batch only:

- Question 2, global off parity: align 1:1 with the TUI. Off unlinks, Archive is a separate explicit action. Delivered here through the per root toggles; the Archive button is its own action and no longer the only way out of a skill.
- Question 3, skill pool: hide it from the must-have UI. The engine is untouched; the pool tooltip now reads "staged in the on-demand pool, not linked yet" and pool skills are no longer grouped under project.
- Question 1, default landing and Sync: Global landing is already the default (state.scope defaults to global). The explicit Sync bar now ships on the Skills page: changes are staged and only written on Sync. Scope is still the shell control, so the bar is page-local.
- Question 4, duplicate data: one Resolve button that runs cleanup with the global root as the kept root, so the project copy becomes a symlink, a differing copy is skipped, and the old copy goes to the backup root.
- Scoped CSS in apps/desktop/src/styles/app.css was approved for this batch only.

1. Default landing and Sync in Doop versus Babak 2. Babak 2 locked Global skills as the default landing and an explicit Sync button before applying changes (not live). Should the Sync button bar and the Global-first landing state be applied across the Doop Design frames next?
2. Global off parity between Desktop and TUI/CLI. TUI global off keeps the skill in the library (off, library only), while Desktop Disable or Uninstall archives it (~/.agents/library/archive/). Should Desktop align 1:1 with the TUI, so off only unlinks and Archive becomes a separate explicit action?
3. Future of the skill pool (~/.dsh/skills-ondemand). It is currently a passive staging folder that cannot be managed, with a misleading Desktop tooltip and views/skills.ts grouping it under project. Options: (a) drop or hide pool from the must-have UI and use library off plus archive instead; (b) promote pool to a first-class managed concept in the engine, CLI, and Desktop.
4. Fixing duplicate data (the red planning-and-task-breakdown state). When a skill is copied into both the project and global instead of symlinked, what should the one-click fix do: replace the project copy with a symlink to global, adopt the project copy into global, or show a diff or choice dialog?
5. Source metadata for the Collection grouping. For hand-written or untracked skills with no source in .skill-lock.json (for example diagnose), should the fallback group be local or local (hand-written), or should collection names be editable by the user?
6. Remaining Babak 3 audit gaps in Doop. What priority order should be used to add the remaining audit items to the Design frames and then to the desktop code: explicit Sync bar, Global-first default, the adopt or move-to-global prompt for manual project-only installs, and the estimated token cost on invoke?
7. Flat variant distinction. Confirm the pending Flat change that separates project skills from skills symlinked to global, in light and dark, once it is applied.

### 6.1 Screenshot refresh and universal profile defaults, 2026-12-15

Universal profile defaults and screenshot refresh landed on 2026-12-15 (same uncommitted batch). A new profile starts with an empty description and no skills, the Edit actions use the amber brand tone, and saving returns to profile detail. The desktop captures (2560 x 1760) and the TUI captures (Terminal REX wide workspace, stored at 1600 x 1005) were recaptured. docs/screenshots.md and docs/shots/README.md mark all 15 frame pairs captured. Verification: pnpm -C apps/desktop check, 66 desktop tests in 8 files, make test, make check-constraints, cargo test (9 tests in 3 suites), make build, and git diff --check pass.

## 7. Progress snapshot, 2026-12-15 19:00 WIB

This section is the live status. Sections 1 to 6 keep the opening brief and the first Skills pass for reference, so some older pending wording is historical.

Status: the approved desktop UX batch and the follow up screenshot and profile default pass are implemented and verified in the working tree. The work is uncommitted and not pushed.

- Git: branch main at 745b2f7, matching origin/main. The working tree has 89 status entries and 79 tracked files changed, 1666 insertions and 340 deletions. No commit, push, tag, or release was made for this work after the earlier owner-approved push.
- Timeline: the "Desktop UX and flow overhaul" tree is 100% and done with seven completed tasks. None is pending, active, blocked, or paused.
- Skills page: implemented in apps/desktop/src/views/skills.ts, apps/desktop/src/ui/icons.ts, and the scoped Skills block in apps/desktop/src/styles/app.css. This covers the Scope, Collection, and Flat lists, the merged Inspector and Skill tree panels, scope icons and status marks, the selected row indicator, staged Sync and Discard, Repair, whitelist, Archive, and the scoped duplicate cleanup.
- Desktop shell and sibling views: the 22 approved UX items cover Profiles, MCP, Favourites, Import, Add source, Onboarding, Versions, Usage, the shell shortcuts, theme and reload buttons, and the dock icon. Screenshot and wording details are in Section 6.1 and MEMORY.md Section 12.
- Screenshots and defaults: 15 of 15 Doop parity frame pairs are captured. The desktop captures are 2560 x 1760; the refreshed TUI states are 1600 x 1005. docs/screenshots.md and docs/shots/README.md record the coverage. A new profile starts empty with the general description placeholder, the Edit buttons use the brand tone, and save returns to profile detail.
- Verification on 2026-12-15: pnpm -C apps/desktop check, pnpm -C apps/desktop test (66 tests in 8 files), make test, make check-constraints, cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --locked (9 tests in 3 suites), make build, and git diff --check pass.

Still pending:

- Commit and push of the working tree, and a published desktop DMG. The existing v0.5.0 release contains CLI assets only.
- Doop follow up for the page-local Sync bar, global-first landing, adopt prompt, and duplicate resolution CTA. These exist in code and the original design directions in Section 6 were confirmed; the related Design frames were not redrawn in this pass. Section 5.1 item 2 remains open for that reason.
- The phrase "4 yang awal di nerf" still has no concrete detail.
