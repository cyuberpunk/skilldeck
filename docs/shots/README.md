# Screenshot parity

Every approved frame is rendered by the app and captured at 2560 x 1760 from the
running bundle with `screencapture -l <window id>`. Parity captures below are named
by frame id. Gallery images use friendly names such as `desktop-skills-dark.png`
and `tui-skills-scope.png`.

Status values: captured (checked against the frame by heading and content),
needs recapture (the file exists but the capture did not land on the screen, or
it predates the icon change), pending (not captured yet).

For the user-facing desktop and TUI gallery, see [../screenshots.md](../screenshots.md).

| Screen | Dark frame | Light frame | Dark | Light | Notes |
|---|---|---|---|---|---|
| Skills | -IQ_miktjY | s7rAxMjRIh | captured | captured | inspector rebuilt, icons are SVG now |
| Favourites | 1u76DQbTuT | bsXUJKe2Ay | captured | captured | heading is Skills by design |
| Profiles | mcAakdanqx | 80U8S0CwL7 | captured | needs recapture | light file caught the detail screen |
| Profile detail | pIPXm_8Hjm | URZicSCqbE | needs recapture | needs recapture | file was overwritten during the batch |
| Profile edit | jAPujPoudn | FQgMAWCiYj | captured | pending | |
| Import | CUOvz706qy | V5GbWiG4h9 | captured | captured | |
| Add source | Pe44mF8_65 | rRCzvZxLHc | captured | captured | |
| Custom paths | RNOAs_mUMu | ql6KKKAFFa | captured | pending | |
| Agent access | zErPsAgJKB | 9lbdHvOeLV | captured | pending | |
| MCP | Cotn2KZV9C | E3ltS6qyGu | captured | captured | |
| Agents | Dp7OO7x58S | qaKYKLO50I | captured | captured | |
| Versions | 0mwiHPawOZ | uUCuMkG-AV | captured | captured | light shot taken before the last icon pass |
| Usage | gkTzL9zgRZ | 0hk_k9KjAW | captured | captured | |
| Onboarding | qKNfwK6Hc7 | _k3IH6qhp3 | pending | pending | needs an empty home, capture separately |
| Scope switcher | WOMhTWYpxx | xcImdqHRU4 | pending | pending | popover state, capture with the chip open |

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
