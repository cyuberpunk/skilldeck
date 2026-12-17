# skilldeck landing page style brief

Status: implemented as Doop frame gpJJZ7FCHA and static site `site/` (section 10), live at https://skilldeck.cyuber.work/ (section 11).
Research date: 2026-12-15. Implemented and tuned: 2026-12-16.
DesignMD snapshot: 3,908 designs across 52 categories.

Sections 1 to 6 record the original design brief. Sections 7 to 11 record the delivered frame, the static build, deployment, and where the final copy and layout differ from the proposal.

## 1. Recommendation

**Direction: The Ledger.** Use DesignMD's Linear entry (`linear.app`) as the structural base, keep skilldeck's own tokens and voice, and let the product screenshot carry the hero.

The page should read like a precise product document from the team that built the app: near-black canvas, tight editorial display type, mono labels, hairline borders, and one amber colour for action. The only loud element is the claim. Everything else is evidence.

Why this direction fits skilldeck:

- **Continuity.** The page uses the same ground, surface, ink, line and amber values as the desktop app. The UI screenshot looks native on it instead of pasted onto a generic SaaS landing page.
- **Credibility.** The hero is the real product: the skill list, its tree connectors, token costs and command line. No invented dashboard or abstract 3D illustration is needed.
- **Differentiation.** Most AI developer tools use blue or violet gradients, glows and glass panels. Amber on near-black, with dense editorial restraint and a ledger motif, is quieter and more memorable.
- **Feasible.** Static HTML and CSS can build it with the fonts, icons and screenshots the repository already ships. No image generation and no extra dependency are required.

One move is borrowed from DesignMD's Warp entry: large, tightly tracked display type and a blunt terminal voice. Warp is not the base, and its palette is not used.

## 2. DesignMD research

Catalogue searches covered 10 intent queries: developer-tool landing pages, AI coding assistants, terminal and monospace styles, dark editorial developer pages, and developer platforms. Eleven DESIGN.md files were read in full: `linear.app`, `cursor`, `warp`, `sanity`, `composio`, `raycast`, `vercel`, `github`, `opencode.ai`, `invertase-io` and `interfaces-dev`. The Linear entry was also exported through DesignMD's CSS variable generator to read its exact type scale, spacing, radius and motion values.

| DesignMD entry | What the entry shows | Verdict |
|---|---|---|
| [linear.app](https://designmd.co/d/linear.app) | Near-black canvas `#08090a`, surface `#0f1011`, border `#23252a`, lavender accent `#5e6ad2`. Display 64 px at weight 510, heading 48 px, 4 px spacing base. Product screenshots sit in dark panels; sections read like software-craft documentation. | **Base direction.** Keep the structure and restraint; replace lavender with skilldeck amber, enlarge reading copy, and use the app's existing radii. |
| [cursor](https://designmd.co/d/cursor) | Warm cream canvas `#f7f7f4`, warm near-black ink `#26251e`, orange accent `#f54e00`, regular-weight display, hairline cards and generous section rhythm. | **Reserve direction.** Excellent light editorial alternative, but it would break the app's dark-first visual family. |
| [warp](https://designmd.co/d/warp) | 96 px display with -4.8 px tracking, terminal voice, absolute-black narrative and coral accent. | **Borrow headline scale only.** Do not copy the palette. The fetched frontmatter and narrative disagree about light versus dark, so its colour fields are unreliable. |
| `sanity` | Stark black and white, no rounded corners, typography does the work. | Rejected. Too austere beside skilldeck's 14 px surfaces and amber mark. |
| `composio` | Near-black page with electric blue and a four-pane terminal hero mockup. | Rejected. Its product-mockup hero is a useful proof point, but the visual language is the common AI developer-tool template. |
| others | Raycast, Vercel, GitHub, OpenCode, Invertase and Interfaces were reviewed. | None beat Linear on fit. Their strongest ideas are already covered above. |

Public DesignMD entries: [linear.app](https://designmd.co/d/linear.app), [cursor](https://designmd.co/d/cursor), [warp](https://designmd.co/d/warp).

DesignMD is measurement-led, and some fetched entries disagree with their own prose. For example, Cursor's frontmatter reports a 22 px display size while its narrative says 36 px. Treat DesignMD as evidence for direction and structure, not as a set of values to copy without checking. The exact values below come from skilldeck's own token file.

## 3. Tokens

Reuse `apps/desktop/src/styles/tokens.css`. Do not introduce a second palette for the site.

| Role | Token | Value | Notes |
|---|---|---|---|
| Page canvas | `--color-ground` | `#0C0F14` | Near-black, never pure black. |
| Panel and card | `--color-surface` | `#12161D` | Screenshot frame interior, command panels. |
| Hover, active chip | `--color-raised` | `#171C25` | Quiet states only. |
| Hairline | `--color-line` | `#242C39` | Section rules, card borders. |
| Strong border, focus | `--color-line-strong` | `#333D4E` | Inputs, screenshot frame, secondary button. |
| Headline and body | `--color-ink` | `#E9EEF6` | Primary copy. |
| Supporting copy | `--color-ink-dim` | `#B6C0CF` | 10.45:1 on the page canvas. |
| Mono labels and captions | `--color-ink-faint` | `#8A94A6` | 6.28:1 on the page canvas. |
| Action, focus, accent | `--color-accent` | `#E9B44C` | 10.14:1 on the page canvas. One accent only. |
| Text on amber | `--color-on-accent` | `#1A1403` | 9.69:1 on the amber button. |
| Selected wash | `--color-accent-soft` | `#3A2E15` | Active row or inline highlight. |
| Good / connected | `--color-success` | `#7FD1AE` | Used only for true state. |
| Broken / destructive | `--color-danger` | `#E5797A` | Used only for true state. |
| Information | `--color-info` | `#8FB0E0` | Used only for true state. |

Contrast was calculated from these hex values. Do not reuse Linear's muted `#62666d` on its `#08090a`: that pair is 3.45:1 and fails AA for normal text. `--color-ink-faint` is the replacement.

### Type

Use the fonts already in the product: Inclusive Sans for display and body, JetBrains Mono for labels, commands and numbers. DesignMD lists Inter and Berkeley Mono as substitutes for Linear's brand fonts; do not add them for the landing page.

| Tier | Font | Size | Weight / leading / tracking |
|---|---|---|---|
| Display | Inclusive Sans | `clamp(3rem, 7vw, 5.5rem)` | 500, 0.98, -0.035em |
| Section heading | Inclusive Sans | `clamp(2rem, 4vw, 3rem)` | 500, 1.05, -0.025em |
| Lead paragraph | Inclusive Sans | 1.125rem to 1.25rem | 400, 1.55 |
| Body | Inclusive Sans | 1rem to 1.125rem | 400, 1.55, no negative tracking |
| Label, caption | JetBrains Mono | 0.75rem | 500, 1.4, 0.08em, uppercase |
| Command, code | JetBrains Mono | 0.875rem | 400, 1.6 |

Linear's 12 to 13 px reading size is for a dense application. A marketing page should use 16 to 18 px body copy. Keep display headlines to two lines on desktop.

### Layout and surfaces

- Content width: 1200 px maximum, 12-column grid, 24 px gutter. Page padding: `clamp(24px, 5vw, 80px)`. Section rhythm: 96 to 144 px on desktop, 64 to 80 px on mobile.
- Header: 68 px tall, sticky, one bottom hairline. Brand mark plus wordmark left; plain text links right; one amber CTA.
- Cards and screenshot frames: `--color-surface`, 1 px border, 14 px radius, no shadow. Buttons and inputs: 12 px radius; chips: 6 px radius. Touch targets at least 44 px.
- The product screenshot gets a single 1 px strong border and 14 px radius. No perspective tilt, no glossy reflection, no glow behind it.
- Use the ledger mark: a top hairline on each section with a small mono index on the left (`01`, `02`) and a mono fact on the right. This is the recurring signature, not decorative spacers.
- Backgrounds stay flat. No gradient orbs, no grid glow, no glassmorphism. Depth comes from the surface step and 1 px lines, as in the app.
- Use the existing Reicon outline icons only. No emoji icons, no sparkle glyphs, no invented logos.

## 4. Original page narrative proposal

Copy in this section is the original brief and not the delivered wording. Section 9 lists the final section order, headlines and layout.

1. **Header.** Wordmark left; links `Skills`, `MCP`, `CLI`, `Docs`, `GitHub`; right: `Download` and a small `brew` command affordance. The header can show the current install command after a click.
2. **Hero.** Eyebrow in mono: `OPEN SOURCE · LOCAL-FIRST · MIT`. Headline: `Stop paying for skills you never use.` Deck: `skilldeck links only the skills and MCP servers a task needs into the agents you already use. One library. One engine. TUI, CLI and desktop.` Primary command block: `brew install cyuberpunk/tap/skilldeck` with a copy button. Secondary link: `Download for macOS` pointing at the latest release. Meta row: `MIT license · Apple Silicon · Python 3.10+`. Below, the full-width Skills screenshot from `docs/shots/desktop-skills-dark.png`, framed like a product window.
3. **The hidden tax.** H2: `Your prompt pays the catalog tax every turn.` Copy from the README: thirty skills and five MCP servers can add tens of thousands of tokens before a word is typed. Show a ledger-style before/after equation, not invented savings. Keep the focus on what the model reads on every turn.
4. **A link is the switch.** H2: `Keep every skill. Load only the right ones.` Three short points: the library sits outside every load path; a skill is active only where a symlink exists; turning a skill off removes links and leaves the library copy intact. Supporting visual: a styled excerpt of the skill tree with its rounded elbow connectors and state marks. Mention that global does not mean always.
5. **The workspace.** H2: `Four jobs. One window.` A two-by-two feature ledger: **Skills** for scope, collection and flat views; **Profiles** for switching the active set by task; **MCP** for seeing schema token cost before enabling a server; **Telemetry** for session usage. Each cell has one concrete screenshot detail, not a generic icon.
6. **Three surfaces, one state.** H2: `Terminal, CLI, desktop. One engine writes.` A triptych of the TUI capture, a short CLI command, and the desktop window. One sentence: a change made in one surface is visible in the others because the Python engine is the only writer.
7. **Reversible by default.** H2: `Nothing gets deleted to turn it off.` Explain link, unlink, archive, backup before import, and the duplicate repair path that keeps the global copy. Keep it to three columns of plain copy.
8. **Final CTA and footer.** Repeat the install command, GitHub link and license. Footer columns: Product, Docs, Project. No newsletter form in the first version.

The page is dark only in version one. Light and dark support can follow the app token model later; do not half-implement a theme switch in the first landing page.

## 5. Motion and interaction

This list is the intended behavior. The delivered frame implements the hover colours, focus-visible rings, nav anchor jumps and Copy feedback described in section 9. It has no section reveal, scroll spy or live-region announcement.

- Hover: 120 ms colour or underline change. Do not scale cards, lift them with shadows, or animate arbitrary elements.
- Section reveal: once, 400 ms, 8 px rise, ease `cubic-bezier(0.25, 0.46, 0.45, 0.94)`. Use IntersectionObserver; do not hijack scrolling.
- Copy command button: label changes from `Copy` to `Copied` for two seconds, with an `aria-live` announcement.
- Header links and CTA work without JavaScript. The command copy button also needs a visible, selectable command fallback.
- Focus: 2 px amber ring with a 2 px canvas gap. Never remove focus outlines.
- Under `prefers-reduced-motion: reduce`, drop reveal transforms and all smooth scrolling. No parallax, no auto-playing video, no blinking caret unless the user asked for it.

## 6. Do not

- No violet or blue gradient hero, glow, glass blur, 3D illustration or abstract mesh.
- No fake customer logos, testimonials, benchmark bars or usage counts. Use claims that are already in the README or show a real screenshot.
- No three interchangeable feature cards with generic icon, title and two lines. Each feature section must point at a real part of the app.
- No pure black `#000000`, no pure white text blocks, no emoji, no all-caps headline.
- No second accent colour. Amber is action and focus. Success, warning and information colours appear only when they carry state.
- Do not add a framework or an image generator to reproduce the app UI. Use the real captures in `docs/shots/` or a freshly seeded demo account if the data needs to be neutral.

## 7. Status of the original open decisions

The direction is implemented in a Doop frame and in a static site copy under `site/`.

1. Site location and stack. Settled. The page is a dependency-free static HTML, CSS, and JavaScript build at `site/index.html`, deployed on Cloudflare Pages at https://skilldeck.cyuber.work/. Section 11 records the deployment.
2. Demo data. Still open. Both proof figures use the real 69-skill workspace capture. Captions and alt text restate its counts.
3. Copy ownership. Settled for the frame. Landing copy leads. The README carries install steps and product detail.

The static build is in `site/`; sections 10 and 11 record its structure, verification, and deployment.

## 8. Dither field (implemented 2026-12-15, refined 2026-12-17, mirrored into Doop 2026-12-17)

The owner asked for a dither-art background on the landing page. The source Doop frame `gpJJZ7FCHA` carried an ordered Bayer 8x8 dither field over the dark ground, and `site/site.js` now implements the refined field. This replaces the flat-background rule in section 3 for this page only.

- Ink: the existing `--color-accent` (`#E9B44C`) at alpha 88 over `--color-ground`. No new colour token.
- Grid: 1 CSS px cells at every width. At DPR 1 that is one device pixel per dot. One absolute canvas sits below all content, with `pointer-events: none` and `aria-hidden="true"`.
- Composition: a faint ambient fbm field plus a stronger amber cloud at the top right of the hero and behind the final CTA headline. Density constants: ambient `0.0024 + 0.010`, hero cloud `0.009 + 0.085`, final cloud `0.005 + 0.058`. A bilinear sample every 8 CSS px feeds the 8x8 Bayer threshold.
- Motion: the field drifts continuously at about 25 painted frames per second (`FRAME_MS = 40`). Time is doubled inside `density()` for a gentle drift. The ambient fbm shifts by `0.027/0.014` per second; the hero cloud centre drifts 24 px horizontally and 10 px vertically; the final cloud centre drifts 30 px and 11 px. A 120 ms resize debounce repaints after layout settles.
- Reduced motion: `prefers-reduced-motion: reduce` stops the animation and paints one static frame. The field is hidden under `prefers-contrast: more`, and the page still reads with JavaScript off.
- History: the first pass was 2026-12-15; it was softened on 2026-12-16 to alpha 105 and lower densities. On 2026-12-17 the owner asked for 1 px dots, motion, and a lighter field, so alpha went from 105 to 88 and the drift above was added.
- Doop sync: complete. On 2026-12-17 frame `gpJJZ7FCHA` was edited in place: its old static 3 px, alpha 105 script block was replaced with the same 149-line 1 px animated field from `site/site.js`, with no other markup or CSS changed. Markup checks still show 2 scripts and 16 component instances, and `inspect_frame` reported zero problems at 1440 x 5794 with draft approval. `get_frame` returned the expected new HTML at 53739 bytes.
- Doop motion evidence: fresh `get_frame_screenshot` captures about 0.7 s apart first changed 4635 pixels by more than 10 levels and then 1038 (0.11% and 0.03% of the 1021 x 4108 render), with mean RGB about 30, 32, 36 on the changed pixels. Later fresh captures changed 14922 and 13354 pixels (0.36% and 0.32%). These are dark dither ink changes across the field, not layout reflow. The public `/i/gpJJZ7FCHA.png` export returned identical bytes for two cache-busted requests, so it is a cached still and not evidence against the motion observed in fresh captures.
- The frame and `site/site.js` now carry the same dither behavior. The frame remains the design source for layout and structure; the static site is described in section 10.

References reviewed 2026-12-15:

- Seva Dolgopolov, [Interactive WebGL Backgrounds: A Quick Guide to Bayer Dithering](https://tympanus.net/codrops/2025/07/30/interactive-webgl-backgrounds-a-quick-guide-to-bayer-dithering), Codrops. Demo: [zavalit/bayer-dithering-webgl-demo](https://github.com/zavalit/bayer-dithering-webgl-demo).
- [Dither Haze](https://ittybitty.dev/shaders/dither-haze), source in [blakecyze/ittybitty-shaders](https://github.com/blakecyze/ittybitty-shaders/blob/main/shaders/dither-haze.js).
- [shadcn Dither background](https://shadcn.io/background/dither), [React Bits Dither](https://reactbits.dev/backgrounds/dither), [ditherwave](https://github.com/sahilsaini5/ditherwave), [dither-with-css](https://github.com/tomren1/dither-with-css).
- X: [@codrops on the Bayer dithering guide](https://x.com/codrops/status/1950551331745194283), [@vib3coded on a 4x4 Bayer edge dissolve](https://x.com/vib3coded/status/2119877121732419838).

## 9. Delivered landing frame (2026-12-16)

The design lives in Doop canvas `Sy4bpYWdIF`, page `zJ4ac6e61V`, frame `gpJJZ7FCHA` (Landing · The Ledger): https://doop.cyuber.work/c/Sy4bpYWdIF?frame=gpJJZ7FCHA. At rest the frame is 1440 x 5794, dark only. It uses the canvas components `Button`, `InstallCommand`, `BrandMark`, `JobRow` and `SurfacePanel`. The repo copy is `site/index.html`.

The delivered section order and copy:

1. Sticky header: brand, `The tax`, `The switch`, `Workspace`, `Surfaces`, `GitHub`, `Install`.
2. Hero: `Stop paying for skills you never use.`; deck `One library. A link per agent folder. Only the skills you switch on. See the bill before you type.`; install command and `Download for macOS`; hero shot `-IQ_miktjY` with `Fig. 1 / Skills, project scope.` and `57 on, 9 off, 69 shown`.
3. The tax: `Every turn pays for the whole library.`; two short paragraphs; `The prompt bill` statement with the `201.6k` total and four figures (`69` skills in catalog, `2 / 9` MCP servers on, `16.7k` MCP schema cost, `15` agent folders), plus the measured-data footnote.
4. The switch: `Keep every skill. Link only what belongs.`; two-column copy; `ONE SKILL, FOUR PROJECT FOLDERS` switchboard with the canonical path, `SYMLINK`, four folder toggles, `3 of 4 linked`; README pullquote.
5. Workspace: `A workspace, not a settings pane.`; four `JobRow` entries (Skills, MCP, Profiles, Usage); embedded proof `See the schema bill before you flip the switch.` with the `16.7k` stat and shot `Cotn2KZV9C` (`Fig. 2 / MCP: what is on, and what it costs.`, `2 on, 7 off`).
6. Surfaces: `One state. Three surfaces.`; bento of Desktop (spans two rows), Terminal UI and CLI panels; `The only writer` strip.
7. Final: `Keep the library. Cut the tax.`; lede; install command, download and README links; footer with GitHub, README, MIT, copyright and compatibility line.

Desktop geometry at 1440: the `.wrap` content is 1200 px wide with 120 px margins. Hero is `minmax(0,1fr) minmax(0,560px)` with a 56 px gap and a 584 px deck. The tax grid is `minmax(0,1fr) 480px` with an 88 px gap. Switch copy is two equal columns. The proof is `350px minmax(0,1fr)` with a 64 px gap. Surfaces are `1.25fr 1fr` with 40 px column gap. The final heading sits beside a 456 px CTA. Cards use 14 px radius; section rules are 1 px. There are no shadows or gradients. Every background change is the field in section 8.

Breakpoints checked visually at 1024, 768 and 390 wide:

- 1100: final CTA stacks under its heading; proof contracts to `310px`; surface gap contracts.
- 1000: tax stacks; job metadata falls to its own line. Hero stays side by side until 960.
- 960: hero and proof stack.
- 860: switch copy stacks; surfaces become one column (Desktop loses its span); engine line stacks.
- 760: nav hides; the manual `<br>` in the h1, h2 and final title is hidden. A literal space must precede each such `<br>` or words join at this width. Hero, tax, proof and final copy stack.
- 640: job rows become index plus title on line one, body then meta below.
- 560: page gutter is 40 px; command text wraps; switchboard loses its connector and folds its roots under the copy; footer stacks.
- 380: headline sizes step down and the GitHub link hides.

At 1024 the hero and tax stay two-column and the nav still fits. At 768 the nav still fits; hero, tax, proof and surfaces are stacked. At 390 the command wraps inside its panel and the Copy button stays visible. Visual review was in the Doop renderer at 1440, 1024, 768 and 390. After the checks the frame was restored to 1440 x 5794 and `inspect_frame` reported zero problems. Chrome checks of the built site are in section 10.

Interactions in the built page: `site/site.js` drives the nav anchors and uses `behavior: 'auto'` instead of smooth scrolling under `prefers-reduced-motion: reduce`. Both InstallCommand Copy buttons match `.cmd .btn`, update the inner label span to `Copied` for 1.6 seconds and call `navigator.clipboard.writeText`. Both Copy labels and the switchboard count are `aria-live="polite"`; there is no scroll spy. The reveal motion proposed in section 5 was not built.

## 10. Static site implementation and verification (2026-12-16)

`site/` is the working static implementation of the frame. It has no build step, and its source files make no external requests.

- `index.html` expands the Doop component instances and keeps the section ids, anchors, and toggle hooks.
- `styles.css` combines the canvas tokens, the six component sheets, and the frame CSS. It is dark only, like the frame.
- `site.js` adds the animated 1 px dither canvas, the switchboard state, Copy feedback, and smooth anchor jumps. With JavaScript off, the page still reads and scrolls.
- `fonts/` holds subset WOFF2 files for Inclusive Sans (400, 500, 600) and JetBrains Mono (400, 700). `images/` holds the two product captures. `favicon.svg` is the brand mark.

Preview locally from the repository root with `python3 -m http.server 4173 --bind 127.0.0.1 --directory site`, then open http://127.0.0.1:4173/.

Cloudflare Pages project `skilldeck` serves a direct upload of `site/` at https://skilldeck.cyuber.work/ (pages.dev host skilldeck-5tn.pages.dev). The custom domain is a proxied CNAME to that host in the `cyuber.work` zone. Section 11 records the deployment and live checks.

Checks in headless Chrome 158 on 2026-12-16: the 1440 x 900 page measured 5794 px tall with a 1440 px scroll width. At 1440 it had one h1, five h2s, 0 missing alt text, five of six font faces loaded (unused Inclusive Sans 700 stays unloaded), and 0 console errors. A width sweep at 1100, 1024, 1000, 960, 860, 768, 760, 640, 560, 390, 380 and 360 px found no horizontal overflow. Screenshots were reviewed at 1440, 1024, 768 and 390.

At 1440 the four switch toggles flip count text, `aria-checked`, and the `is-off` class together; the board height stayed 332 px. Keyboard Space on a focused toggle works. Both Copy buttons set their label to `Copied` for 1.6 seconds. `navigator.clipboard.readText()` returned `brew install cyuberpunk/tap/skilldeck`. The four nav links land with their section top 84 px from the viewport top; the 69 px sticky header stays clear. The Install CTA scrolls `#install` to 96 px. No unnamed controls were found.

Static HTTP checks: `curl` returned 200 for the page, CSS, JS, fonts, images, and favicon. A command-line Chrome `--dump-dom` run loaded the page and requested every local asset with 200. The HTTP CDP path could not be tested because Chrome 158 stalls HTTP navigation when `--remote-debugging-port` is set in this environment; interactions were verified over the file URL. Safari was not tested. Under the file protocol the font preloads emitted a credentials-mode warning and a preload-unused warning; the HTTP console could not be captured.

Dither refinement checks on 2026-12-17 were run over HTTP with Playwright 1.64.1 on the cached Chromium 1255 build in headless mode at DPR 1. At 1440 x 900 the page measured 5794 px tall with a 1440 px scroll width, and the canvas covered 1440 x 5794 with `pointer-events: none`. A canvas hash changed after 1.1 s; with `prefers-reduced-motion: reduce`, two hashes 1 s apart matched. Over 2.2 s the rAF loop ran 134 frames with p50 and p90 gaps of 16.7 ms and a 16.8 ms max; TaskDuration was 0.223 (0.496 s of 2.222 s) and the JS heap was 2 MB. Successive 1.1 s pixel comparisons at the top changed 822 of 1,296,000 pixels (0.063%) and then 729 (0.056%). The toggle count, Copy label, lazy proof image, nav anchors, Install CTA, reduced-motion path, and overflow at 1100, 1024, 768, 640 and 390 px all passed with no console errors. Screenshots were reviewed at 1440, 390, and reduced motion.

## 11. Deployment (2026-12-17)

The site is live at https://skilldeck.cyuber.work/. Cloudflare Pages project `skilldeck` serves a direct upload from `site/`; the production branch is `main` and the pages.dev host is skilldeck-5tn.pages.dev. The custom domain is attached to the project and the `cyuber.work` zone carries a proxied CNAME to that pages.dev host. Cloudflare reports domain status, CNAME verification, and HTTP validation all active (certificate authority Google).

Deployments are manual. Stage `site/` without `README.md`, then run `wrangler pages deploy` on the `skilldeck` project. `site/README.md` has the command. The GitHub Pages workflow prepared earlier was removed; this deployment uses Cloudflare only.

The first deployment was `c9a6b3f1` on 2026-12-17 08:22 UTC. The next was `8b5819cd` at 2026-12-17T08:43:43Z (canonical, `og:url`, `og:image`, and a large Twitter card). The current production deployment is `d1c9e11c` (`d1c9e11c-d2b6-417d-b2a7-238843e896b0`), uploaded 2026-12-17T11:28:20Z from source commit `6815a9f`. It publishes the 1 px animated dither refinement described in section 8; only `site.js` changed.

Live checks after the `d1c9e11c` upload:

- `https://skilldeck.cyuber.work/` returned 200 over HTTPS, and HTTP returned 301 to HTTPS. The live index was 22606 bytes with SHA-256 70e2a9b448cddf8345db94643bba37c591a926566771ecb85f33d23156991d75, matching the local `site/index.html` and `https://skilldeck-5tn.pages.dev/`. `site.js` was 10309 bytes (SHA-256 f4555509b88ce32738f3e77d3becfee00916b41ab74e697ac8c69f3daaae36e8) and `styles.css` 24684 bytes (SHA-256 f4b27d1c2cd40dac46e2b96018ccea315a79310055b74e5895e8a69ff6fe77a5).
- All 12 files (index, CSS, JS, favicon, six fonts, two images) returned 200 from the custom domain and their SHA-256 hashes matched the local files. Python `urllib` got HTTP 403 until it sent a browser User-Agent; the default agent is blocked by Cloudflare.
- Cloudflare DoH at about 11:29 UTC returned the two proxied addresses 104.21.27.92 and 172.67.169.25. The earlier negative host cache had cleared; `curl` resolved the custom domain without `--resolve`.
- A headless Playwright 1.64.1 run at 1440 x 900 over HTTPS confirmed 20 of 21 checks: page metadata, fonts, both images, canvas coverage at 1440 x 5794, dither motion, toggle state and count, Copy feedback, lazy proof image, nav anchors, Install CTA, no overflow at 1100, 1024, 768, 640, and 390 px, static reduced motion, and no page errors. The only failure was one console error from Cloudflare's injected Web Analytics beacon below. Screenshots were reviewed at 1440, 390, and reduced motion.
- Cloudflare adds a module script for `https://static.cloudflareinsights.com/beacon.min.js/...` to the browser DOM; it is absent from the raw HTML response, which still matches the local 22606 byte file. In the headless test that third-party request failed with `net::ERR_SSL_PROTOCOL_ERROR` and logged the one console error. The site source loads no analytics or external assets; this beacon is injected by Cloudflare at the edge and is not part of `site/`.
- The Doop frame mirror is complete. Frame `gpJJZ7FCHA` was edited in place on 2026-12-17 to carry the same 1 px animated field as the live site; section 8 records the HTML and screenshot evidence. The site source and deployment `d1c9e11c` did not change during that mirror.
