import { spawn } from "node:child_process"
import { existsSync, mkdirSync, writeFileSync } from "node:fs"
import { homedir } from "node:os"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"
import type { ExtensionAPI, ExtensionContext } from "@oh-my-pi/pi-coding-agent"

const here = dirname(fileURLToPath(import.meta.url))
const stateDir = join(homedir(), ".omp", "agent", "skillmgr")

type Listed = { name: string; description: string; hide: boolean }
type Price = { id: string; input: number; cacheRead: number }

const k = (n: number) => (n >= 1000 ? `${(n / 1000).toFixed(1)}k` : `${n}`)
const usd = (v: number) => `$${v >= 0.01 ? v.toFixed(3) : v.toFixed(4)}`

function findBinary(): string | undefined {
  return [process.env.SKILLMGR_BIN, join(here, "..", "skillmgr"), join(homedir(), ".local", "bin", "skillmgr")].find(
    (p): p is string => !!p && existsSync(p),
  )
}

// Chars one skill costs in the real system prompt: its "- name: ..." line.
// Falls back to the full description when the prompt is not readable yet.
function promptChars(prompt: string, s: Listed): number {
  const start = prompt.indexOf(`- ${s.name}: `)
  if (start < 0) return 0
  const end = prompt.indexOf("\n", start)
  return (end < 0 ? prompt.length : end) - start + 1
}

export default function (pi: ExtensionAPI) {
  pi.setLabel("skillmgr")
  const used = new Map<string, { n: number; chars: number }>()

  async function refresh(ctx: ExtensionContext) {
    const res = await pi.exec("omp", ["skill", "list", "--json"], { timeout: 10_000 })
    if (res.code !== 0) return
    const parsed: unknown = JSON.parse(res.stdout)
    if (!parsed || typeof parsed !== "object" || !("skills" in parsed) || !Array.isArray(parsed.skills)) return
    const skills: Listed[] = parsed.skills
    const prompt = ctx.getSystemPrompt().join("\n")
    const shown = skills.filter(s => !s.hide)
    let chars = 0
    const perSkill: Record<string, number> = {}
    for (const s of shown) {
      const c = promptChars(prompt, s)
      perSkill[s.name] = c
      chars += c
    }
    const tokens = Math.ceil(chars / 4)

    const c = ctx.model?.cost
    const price: Price | undefined = c && { id: ctx.model!.id, input: c.input, cacheRead: c.cacheRead }
    mkdirSync(stateDir, { recursive: true })
    writeFileSync(join(stateDir, "snapshot.json"), JSON.stringify({ model: price, skills: perSkill }))
    // Heaviest shown skills below the editor; the status line above stays the summary.
    const top = Object.entries(perSkill).sort((a, b) => b[1] - a[1]).slice(0, 5)
    ctx.ui.setWidget("skillmgr", top.map(([n, c]) => `  ${n}  ${k(Math.ceil(c / 4))} tok`), { placement: "belowEditor" })

    let cost = ""
    if (price && price.input > 0) {
      cost = ` | 💸 ${usd((tokens * price.input) / 1e6)} first · ${usd((tokens * price.cacheRead) / 1e6)} cached /turn`
    }
    const loaded = [...used.values()]
    const usedText = loaded.length ? ` | 📖 read:${loaded.length} (+${k(Math.ceil(loaded.reduce((a, u) => a + u.chars, 0) / 4))} tok)` : ""
    ctx.ui.setStatus("skillmgr", `🧰 skills ${shown.length}/${skills.length} | 📚 ~${k(tokens)} tok${cost}${usedText}`)
  }

  const safe = (ctx: ExtensionContext) => refresh(ctx).catch(() => {})

  pi.on("session_start", async (_e, ctx) => safe(ctx))
  pi.on("before_agent_start", async (_e, ctx) => safe(ctx))

  pi.on("tool_result", async (e, ctx) => {
    const path = e.toolName === "read" && typeof e.input.path === "string" ? e.input.path : ""
    const name = /^skill:\/\/([^/:]+)/.exec(path)?.[1]
    if (!name) return
    const chars = e.content.reduce((a, b) => a + (b.type === "text" ? b.text.length : 0), 0)
    const prev = used.get(name) ?? { n: 0, chars: 0 }
    used.set(name, { n: prev.n + 1, chars: prev.chars + chars })
    await safe(ctx)
  })

  pi.registerCommand("skillmgr", {
    description: "Skill manager: catalog cost per skill, toggle on/manual/off",
    handler: async (_args, ctx) => {
      if (ctx.mode !== "tui") return ctx.ui.notify("/skillmgr needs the interactive TUI", "warning")
      const bin = findBinary()
      if (!bin) return ctx.ui.notify("skillmgr binary not found: run `make install` or set SKILLMGR_BIN", "error")
      // Hand the terminal to the child: stop omp's renderer, run, restore.
      await ctx.ui.custom<void>((tui, _theme, _kb, done) => {
        setTimeout(() => {
          tui.stop()
          const child = spawn(bin, [], { stdio: "inherit" })
          const finish = (err?: Error) => {
            tui.start()
            tui.resetDisplay()
            done()
            if (err) ctx.ui.notify(`skillmgr failed: ${err.message}`, "error")
          }
          child.once("error", finish)
          child.once("close", () => finish())
        }, 0)
        return { render: () => [], invalidate() {} }
      })
    },
  })
}
