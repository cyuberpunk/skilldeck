# skilldeck landing site

Static copy of the Doop landing design. The source frame is `gpJJZ7FCHA` on
canvas `Sy4bpYWdIF`:
[doop.cyuber.work/c/Sy4bpYWdIF?frame=gpJJZ7FCHA](https://doop.cyuber.work/c/Sy4bpYWdIF?frame=gpJJZ7FCHA).
The frame remains the design source. Edit it there in place, then port the change
here. The wider design record is in
[docs/landing-style.md](../docs/landing-style.md).

## Preview

From the repository root:

```bash
python3 -m http.server 4173 --bind 127.0.0.1 --directory site
```

Open http://127.0.0.1:4173/. Opening `site/index.html` directly also works
because every asset path is relative. There is no build step or dependency.

## Files

- `index.html`: the whole page, one section after another.
- `styles.css`: canvas tokens, the six Doop component sheets, and the page CSS.
- `site.js`: the animated 1 px dither canvas, switchboard state, Copy feedback, and smooth anchor scrolling.
- `fonts/`: subset WOFF2 files for Inclusive Sans (400, 500, 600) and JetBrains
  Mono (400, 700).
- `images/hero.png` and `images/proof.png`: the two product captures used in the page.
- `favicon.svg`: the brand mark.

## Behaviour

The page is dark only. Its source files make no external requests and add no
analytics. On the live domain, Cloudflare injects its own Web Analytics beacon
at runtime; this is not part of the site files and is noted in section 11 of
the design record. With JavaScript off the page still reads and scrolls; the
link toggles, Copy buttons, and smooth anchor behaviour need the script.

The four switchboard toggles start at 3 of 4 linked. They change `aria-checked`,
the row state, and the count text locally; they do not touch files or server
state. Copy uses the Clipboard API with an `execCommand` fallback. The dither
field draws one CSS pixel per dot at alpha 88 and drifts at about 25 painted
frames per second. `prefers-reduced-motion: reduce` stops it on one static frame,
and `prefers-contrast: more` hides it. A resize repaints after a 120 ms debounce.
The Doop frame carries this same 1 px animated field; its script block was
replaced in place on 2026-12-17 (section 8 of the design record).

## Deployment

The site is live at https://skilldeck.cyuber.work/ on Cloudflare Pages. The
project is `skilldeck`; its production branch is `main` and its pages.dev host
is `skilldeck-5tn.pages.dev`. The custom domain is a proxied CNAME in the
`cyuber.work` zone pointing at that host. A push to `main` does not deploy: the
Pages project has no Git connection.

The current production deployment is `d1c9e11c` from 2026-12-17T11:28:20Z. It
publishes the 1 px animated dither refinement. Section 11 of the design record
lists the upload and live checks.

Stage the site without this README, then deploy with Wrangler from the
repository root:

```bash
stage="$(mktemp -d)"
rsync -a --exclude README.md site/ "$stage/"
wrangler pages deploy "$stage" --project-name skilldeck --branch main
```

The site has no build step, so the staged directory is the production upload.
All asset paths are relative, so it also works under a subpath.

## Verification

Section 10 of [docs/landing-style.md](../docs/landing-style.md) records the
measured checks and limits. This directory is static; rerun the preview after
editing.
