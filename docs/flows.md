# Management flows

Every flow below is one screen action, one engine command, and one result the
status bar repeats. The engine stays the only writer; the app only renders the
JSON it gets back.

## Where things live

| Thing | Location | Notes |
|---|---|---|
| Library copy (the only real content) | `~/.agents/library/skills/<name>` | one folder per skill |
| Archive | `~/.agents/library/archive/<name>` | a disabled skill moves here |
| Backup of a replaced folder | `~/.agents/skilldeck/backups/<stamp>/<name>` | never deleted automatically |
| Global agent root | `~/.agents/skills`, `~/.claude/skills`, and the rest | usually a symlink to the library |
| Project agent root | `<repo>/.agents/skills`, `<repo>/.claude/skills`, and the rest | symlink or a real folder |
| State | `~/.agents/skill-state.json` | profiles, usage, repos, archived map |

## 1. Disable a skill (project and global)

Where it goes: the library copy moves to `~/.agents/library/archive/<name>`,
and every entry that points at it is removed. A project link is removed too, so
the skill is gone from that repository's agents until it is enabled again.

```
skill enabled in global + project
  -> archive <name>            library copy to archive, links removed
  -> state.archived[name] = { path, roots, when }
  -> list shows the skill under archived with a state chip
```

Rules:
- A root holding a real folder is never deleted by disable; it is reported and
  left alone. The user is offered Adopt instead.
- Disable of an already archived skill is a no-op that says so.
- There is no reinstall: enable reads the archive.

## 2. Enable a skill again

```
skill archived
  -> unarchive <name>          folder back to the library
  -> relink every recorded root that still exists
  -> roots that no longer exist are reported as skipped, not created silently
```

Rules:
- A recorded root that now holds a real folder is skipped, because the engine
  will not overwrite a folder it did not create.
- A project root is only relinked when that repository is the current scope.
  Otherwise the skill returns globally and the project scope is reported as
  skipped so the user can enable it from that scope.
- If the library name is taken, unarchive refuses and names both paths.

## 3. Remove a skill (uninstall)

```
select skill
  -> Uninstall                 confirm dialog lists every path
  -> delete <name>             (dry run first)
  -> delete <name> --yes       library copy plus every link removed
  -> archived entry dropped, list refreshed
```

Rules:
- The confirm step always runs first and lists the paths, including the ones
  that will be skipped because they are real folders.
- A whitelisted skill is refused by the engine, not by the UI.
- No trash in this phase: the copy is removed. If the owner wants recoverable
  deletes, the flow becomes move to archive and then purge.

## 4. Add a skill

Which agent gets it by default: the canonical root `~/.agents/skills` for
global, and `<repo>/.agents/skills` for project. Every other agent root is a
symlink created on demand, never a second copy.

```
Add source or Import
  -> import / add              library gains one folder
  -> attach <name> --root <root>   default root only
  -> other roots stay untouched until the user links them
```

Rules:
- Import never copies a folder that already exists; it reports skipped.
- A real folder in a target root is reported, not overwritten.
- The add screen shows the default target before the user confirms.

## 5. Move a skill to another agent root

```
select skill, choose target root
  -> copy <name> --to <root> --link     new link exists
  -> detach <name> <old root>          source entry removed
  -> list shows one root
```

Rules:
- The new entry is created before the old one is removed, so a failure never
  leaves the skill with no root.
- Move between project and global is two steps in the UI: pick target scope,
  then target root.

## 6. Cleanup duplicated roots

```
select skill, choose the primary root
  -> cleanup <name> --keep <root> --dry-run    plan listed in the confirm
  -> cleanup <name> --keep <root>              applied
```

Cases: A nothing to do, B adopt primary and link the rest, C back up and link,
D skip a differing root unless forced, E remove a dangling link, F keep one of
two identical scopes. See tasks/plan.md for the table.

## 7. MCP servers

```
select server
  -> Disable                   toggle writes the agent config through the engine
  -> list shows disabled with a chip and the schema cost drops
  -> Enable                    config restored, schema cost returns
```

Rules:
- A server owned by another agent is shown read only with the owner named.
- Measuring a server is a separate action and never writes config.
- Removing a server is out of scope for v1: the engine toggles, it does not
  uninstall third party servers.

## 8. Cross cutting rules

- Every action prints the engine message in the status bar, including refusals.
- A destructive action has a confirm step: Uninstall, Cleanup apply, and a
  forced Cleanup.
- The list is refreshed from the engine after every action, never patched in
  place, so the app can never show a state the engine disagrees with.
- Archived, disabled and broken entries stay visible with a chip. Nothing is
  hidden by a successful action.

## Owner answers (2026-12-12)

1. Add target: the app remembers the last root the user picked, and the value
   stays editable in settings. The initial default is ~/.agents/skills
   (project: <repo>/.agents/skills).
2. Uninstall is two steps: Uninstall moves the copy to the archive, Purge
   (separate action, extra confirm) removes the archived copy for good.
   This is the delete path and it now matches CONSTRAINTS: nothing is lost in
   one press.
3. MCP toggles live at agent config level: disabling a server edits that
   agent's config only. Profiles are not touched.

## Uninstall, step by step

```
select skill
   |
   v
Uninstall (confirm lists every path)
   |  archive <name>       library copy -> archive, links removed
   v
skill listed under archived with a state chip
   |
   v
Purge (second confirm: this cannot be undone)
   |  purge <name> --yes   archived copy removed, entry dropped
   v
gone from the list
```

## When the missing project root case happens

The recorded root of an archived skill can disappear or change scope while it
is archived. Four ways:

```
1  repo deleted        enable -> recorded root not on disk -> skip, report
2  repo moved/renamed  enable -> recorded path gone      -> skip, report
3  scope switched      enable from repo B -> repo A root not current -> skip
4  folder replaced     a real folder now sits there      -> skip, never clobber
```

In every case the skill comes back globally, the skipped root is named in the
status line, and the inspector offers Link to root so the user can put it back
where they want it. Nothing is created silently.

## MCP at agent config level

```
MCP servers view
   |  Disable server
   v
engine writes that agent's config only (server marked disabled or removed
from its list); profiles untouched; schema cost tile drops
```

Profiles stay a library of desired sets. Applying a profile later may re-enable
a server, and the confirm step says so.
