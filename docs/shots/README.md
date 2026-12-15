# Screenshot parity

Every approved frame is rendered by the app and captured at 2560 x 1760 from the
running bundle with `screencapture -l <window id>`. Parity captures below are named
by frame id. Gallery images use friendly names such as `desktop-skills-dark.png`
and `tui-skills-scope.png`.

Desktop captures were refreshed on 2026-12-14. TUI captures were refreshed on
2026-12-15 in Terminal REX at 1710 x 1074 logical pixels (3420 x 2148 at 2x) and
scaled to the 1600 px gallery width. They show the wide three column workspace
layout: navigation, the list, and the overview rail.

Status values: captured (checked against the frame by heading and content),
needs recapture (the file exists but the capture did not land on the screen, or
it predates the icon change), pending (not captured yet).

For the user-facing desktop and TUI gallery, see [../screenshots.md](../screenshots.md).

| Screen | Dark frame | Light frame | Dark | Light | Notes |
|---|---|---|---|---|---|
| Skills | -IQ_miktjY | s7rAxMjRIh | captured | captured | inspector and tree rebuilt; Reicon scope marks |
| Favourites | 1u76DQbTuT | bsXUJKe2Ay | captured | captured | heading is Skills by design |
| Profiles | mcAakdanqx | 80U8S0CwL7 | captured | captured | |
| Profile detail | pIPXm_8Hjm | URZicSCqbE | captured | captured | |
| Profile edit | jAPujPoudn | FQgMAWCiYj | captured | captured | |
| Import | CUOvz706qy | V5GbWiG4h9 | captured | captured | |
| Add source | Pe44mF8_65 | rRCzvZxLHc | captured | captured | |
| Custom paths | RNOAs_mUMu | ql6KKKAFFa | captured | captured | |
| Agent access | zErPsAgJKB | 9lbdHvOeLV | captured | captured | |
| MCP | Cotn2KZV9C | E3ltS6qyGu | captured | captured | cost estimates and tool counts visible |
| Agents | Dp7OO7x58S | qaKYKLO50I | captured | captured | |
| Versions | 0mwiHPawOZ | uUCuMkG-AV | captured | captured | |
| Usage | gkTzL9zgRZ | 0hk_k9KjAW | captured | captured | |
| Onboarding | qKNfwK6Hc7 | _k3IH6qhp3 | captured | captured | interactive guide, step 1 of 4 |
| Scope switcher | WOMhTWYpxx | xcImdqHRU4 | captured | captured | repo popover open |

## Known differences from the frames

1. Toggle switch measures 34 x 18 with a 14 px knob; DESIGN.md 5 says 44 x 24 with
   a 16 px knob. Owner asked for a smaller switch without a border. Open decision.
2. Scope marks are Reicon SVG (earth filled for both, earth for global, a drawn
   ring for project, alert triangle for pool, minus circle for off, xmark for
   broken, ghost for orphan) instead of the earlier glyph characters.
3. Folder rows carry an 18 px switch per root, which the frames show as a plain
   glyph; the extra control is the point of the task.

## How to recapture

```sh
make desktop-app
open apps/desktop/src-tauri/target/debug/bundle/macos/skilldeck.app
cua-driver call list_windows '{}' | grep skilldeck   # take the window id
screencapture -l <window id> -x -o docs/shots/<frame id>.png
```

Toggle the theme with the chrome pill before each frame so both halves exist.

The TUI shots come from a `skilldeck` tab in Terminal REX at 1710 x 1074 logical
pixels. `screencapture -l <window id> -x -o` produced 3420 x 2148 files, then they
were scaled to 1600 px wide for the gallery. Scope, collection, the connect
overview, the 54-skill off filter, and the selected-skill workspace each round
tripped to the engine before the next state was captured.
