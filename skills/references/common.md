# Praxis — Shared Conventions

## Loading the provider

Every skill starts with:

1. Locate `praxis.json` at the project root (walk up from cwd if needed)
2. Read `provider` → load `providers/{provider}.md` from this references directory
3. Read `site` → use for URLs in templates
4. Read `tracking_dir` (default: `.claude/generated/praxis`)
5. Read `ticket_pattern` (default: `[A-Z][A-Z0-9]+-\d+`) — the regex for ticket keys in branches, commits and PR titles
6. Optional sections: `overlay`, `ship`, `deploy`, `report`, `watch` (see [watch.md](watch.md)), `review` (`guide`, `checklists`, `report_template` — see `praxis-review`)

If `praxis.json` is missing → ask the user to create one.

### A missing section is said, never worked around

A lost section fails silently: the skill runs on generic defaults and nobody notices for weeks. So, before the first step, each skill checks the sections it names:

| State | What to do |
|---|---|
| Section present, every file it points to exists | go on |
| Section present, a file it points to does not exist | **stop**: « `praxis.json › {key}` pointe vers {path}, introuvable. » |
| Section absent | **stop and ask once**: « Section `{key}` absente de praxis.json (voir praxis.example.json). Je continue avec les défauts génériques ? » |
| Section present and empty (`"review": {}`) | the project chose the generic defaults: go on, no question |
| Nobody to answer (subagent, `/loop` pass) | go on with the defaults, and make it the **first line** of the report |

**Relative paths in `praxis.json` start from the folder that holds it** — the main checkout, even when the session runs in a worktree. The same goes for the praxis paths written inside the guide and the overlay: give agents absolute paths.

**Worktrees**: `praxis.json` and `{tracking_dir}` are git-ignored, so they exist only in the main checkout, at `dirname "$(git rev-parse --path-format=absolute --git-common-dir)"`. From a worktree, read and write tracking files **and specs** there, by absolute path — never in the worktree, even when it holds a copy of these folders (some tools make one at creation): that copy goes stale, and everything written in it is deleted with the worktree. The `keep-tracking-in-main.py` hook, when registered, refuses such a write and gives the right path.

**Provider transport check**: Before any provider command, pick the transport per the provider file's Prerequisites — the connector (MCP) when its tools are available, else the CLI (e.g., `which jira`). If neither is available → stop with: "Ni connecteur ni CLI `{provider}` disponible. Voir le fichier provider pour l'installation."

## Status model (provider-agnostic)

| Praxis   | Display (FR) |
| -------- | ------------ |
| todo     | À faire      |
| active   | En cours     |
| review   | Revue        |
| done     | Terminé      |
| blocked  | Bloqué       |

Unmapped provider status → keep original.

## Active ticket resolution

Several tickets can be in progress at once: one in the main checkout, one per worktree. `.current` names the main checkout's ticket only.

Priority order (first that resolves):

1. `TICKET_KEY` argument if provided
2. In a worktree (`git rev-parse --absolute-git-dir` ≠ `--git-common-dir`): the key in the branch (`git branch --show-current` → `ticket_pattern`, case-insensitive), else in the worktree folder name. Never `.current`.
3. In the main checkout: `{tracking_dir}/.current` → `ticket` field, then the key in the branch
4. Ask the user

Skills that only record (`praxis-commit`, `praxis-deploy`) never ask: unresolved → skip the tracking update.

## Paths and conventions

- Tracking dir: `{tracking_dir}` (from `praxis.json`)
- Epic file: `{tracking_dir}/{folder}/{EPIC_KEY}-{slug}.md`
- Ticket file: `{tracking_dir}/{folder}/{TICKET_KEY}-{slug}.md`
- Active ticket of the main checkout: `{tracking_dir}/.current` (JSON: `epic`, `ticket`, `folder`). Written only by `/praxis-start` and `/praxis-bug` on a classic branch; a worktree never writes it.
- Lessons: `{tracking_dir}/lessons.md` — its « Contrôles de pré-review » section is read by every pre-review (see Review received, below)
- Specs, plans and designs: `{plans_dir}` = `.claude/generated/plans/` **of the main checkout**, always written and read by absolute path:
  ```bash
  echo "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.claude/generated/plans"
  ```

## Standalone tickets (epic = null)

When the ticket has no epic (`"epic": null` in `.current`, folder holding a single ticket file — created via `/praxis-bug`):
- **No epic file** — skip all epic file operations
- Folder: `{TICKET_KEY}-{slug}/`
- Single ticket file in the folder

All skills must check `epic` before epic file operations.

## Slugification

1. Remove prefixes in `[...]` (e.g., `[ATS]`, `[Back]`)
2. Lowercase
3. Replace spaces and special characters with hyphens
4. Keep 3-4 significant words max (remove articles, prepositions)
5. Trim leading/trailing hyphens and collapse doubles

## URL scanning

Scan description + comments for:
- Figma: `figma.com/design/`, `figma.com/file/`
- Notion: `notion.so/`

Store discovered URLs in the Infos table.

## Detecting branch and PR

- Branch: `git branch --show-current` → update `Branche` if `—`
- PR: `gh pr view --json url,state` (silent if no PR) → update `Pull Request` if `—`

## Updating the epic file

When a ticket's status, progression, or blockers change:
1. If `epic` is `null` → **skip**
2. Locate epic file in `{tracking_dir}/{folder}/`
3. Update ticket row in **Tickets** table (status, "Reste à faire", "Blocage")

## Verification commands

Never assume a toolchain. Use the first that applies:

1. The project review guide's `## Verify` section (`praxis.json › review.guide`), or the project's `CLAUDE.md`.
2. **Monorepo task runner** — `nx.json` → `nx affected -t typecheck lint test build --base=origin/main`; `turbo.json` → `turbo run typecheck lint test build --filter=...[origin/main]`.
3. **package.json scripts** — run the `typecheck`, `lint`, `test`, `build` scripts that exist, with the package manager given by the lockfile: `pnpm-lock.yaml` → `pnpm`, `yarn.lock` → `yarn`, `bun.lockb` / `bun.lock` → `bun`, `package-lock.json` → `npm`.

Scope to what the change touches; never run the whole repo when an affected-only command exists.

## Starting a ticket — git baseline

**Before creating any worktree or branch** (`/praxis-start`, `/praxis-bug`), always start from an up-to-date `main`. Never branch off whatever happens to be checked out.

**Classic branch** (main checkout):

1. `git status --porcelain` → if the working tree is dirty, **stop and ask** the user (commit / stash / abandon). Never discard changes.
2. `git checkout main`
3. `git pull origin main`

Only then create the branch.

**Worktree** (new, or the session is already inside one): never touch the main checkout — another session, or the dev server, runs on its branch. `git fetch origin main` and branch from `origin/main`.

## Session rename

Once the git environment is ready, **propose** renaming the session — display the command, never run it (it is a user-side command):

```
/rename {TICKET_KEY} {Titre du ticket}
```

Use the provider title. If it is unclear, too long, or misleading, propose a short French summary of the ticket instead.

## Git worktree management

`EnterWorktree` is a **Claude Code built-in tool** (not a shell command). It creates an isolated git worktree and switches the session into it.

Usage in skills:
- Already in a worktree (e.g. a desktop session with the Worktree toggle) → stay in it, do not call `EnterWorktree`
- Else `EnterWorktree` with `name` = ticket key in lowercase (e.g., `key-30636`)
- Then give the worktree the ticket's branch, from `origin/main`: `git fetch origin main && git checkout -b {branch} origin/main`, with `{branch}` = `fix/{ticket-key-lowercase}-{slug}`. The generated branch (`cld/…`, `worktree-…`) carries no commit yet; if it has commits → ask before switching. The key in the branch is what resolves the ticket in this worktree.
- If `EnterWorktree` fails → tell the user and ask before falling back to a classic branch: the fallback switches the main checkout's branch.

To check if currently in a worktree: `git rev-parse --absolute-git-dir` differs from `git rev-parse --path-format=absolute --git-common-dir`.

## Décisions section

Created by `/praxis-capture`, after **Progression**:

```markdown
## Décisions

| Date | Type | Décision | Raison |
|------|------|----------|--------|
```

Types: `new_criterion`, `modified_criterion`, `constraint`, `scope_change`, `clarification`

## Ressources section

Created by `/praxis-sync`, after **Commentaires**:

```markdown
## Ressources

### Figma
> {design summary} — Dernière capture : {YYYY-MM-DD HH:mm}

### Notion
> {specs/notes} — Dernière capture : {YYYY-MM-DD HH:mm}
```

Best-effort (skip if MCP unavailable).

## Pre-review gate — before any `gh pr create`

No PR is opened on code that `/praxis-review` has not read, whichever skill wrote it (`/praxis-fix`, `/praxis-implement`, `/praxis-ship`) and even when the user only says « ouvre la PR ». The cost is kept low by its light mode, not by skipping it.

- **Proof** — the record `/praxis-review` writes last (its §9): a fingerprint of each changed file, and the Avancement line `Pré-review — {short sha} — {légère|complète} — {n} corrigés, {m} écartés`.
- **Enforced** by the `pre-review-gate.py` hook when it is registered (README › Hooks): it refuses `gh pr create` and names the files that changed since. Blocked → review those files, never write a record without a review, never open the PR another way (API, browser).
- **Still valid** when the code changed since `{short sha}` is only the commit of what was reviewed, a rebase without conflict, or docs. The fixes of the review are covered, since the record is written after them. Otherwise re-run it on what changed: `/praxis-review commit={sha}` or `mode=local`.
- **Skipped** only when the user says so in this session: prefix the command with `PRAXIS_SKIP_PRE_REVIEW=1`, the hook then asks them to confirm. The PR question and the report then carry « Pré-review sautée à ta demande ».

The same holds before pushing fixes to a review received on an open PR: light mode, on the fixes.

## Review received → a check for the next one

A reviewer should not have to say the same thing twice. Whichever skill handles a review received on the user's PR, each **blocking or important** point the user accepts, and each question that led to a code change, is recorded once the fix is done. No question to ask: the file is local.

1. Find the **cause**, not the symptom: « a late response overwrites a newer state », not « the settings page flickers ».
2. A row of « Contrôles de pré-review » (`lessons.md`) has this cause → add the PR number to it. None → add a row, worded as a question any diff can be asked.
3. **The PR had been pre-reviewed and the row already existed** → the check is read and does not work. Say so, and propose something that does: a measured check in the guide, a lint rule, a test helper.
4. More than 25 rows → merge the closest ones, or move the stable ones to the guide.

Nothing is recorded for a point the user contests and wins, nor for taste. `/praxis-learn pr=<n>` does this for a whole PR.

## Destructive / public actions — always ask first

These actions affect shared state or are user-visible and are hard or impossible to take back. Each needs the user's explicit, specific authorization, even in auto mode:

| Action                                         | Required authorization                                  |
| ---------------------------------------------- | ------------------------------------------------------- |
| Provider comment (connector or CLI)            | Display the full drafted comment, wait for "poste"/"ok" |
| `git push` (any remote)                        | Ask before pushing, even on a feature branch            |
| `gh pr create` / `gh pr merge` / `gh pr close` | Ask before creating or changing any PR; creation also needs the pre-review gate above |
| Provider transition to `done`                  | Ask before transitioning to Done/Closed                 |
| Closing / deleting a remote branch             | Ask before any remote deletion                          |

**Drafting ≠ sending.** A user message like "poste un commentaire pour dire X" is a drafting request. You must:
1. Produce the draft
2. Display its full content inline in the chat
3. Ask for explicit validation
4. Execute only after the user says "ok" / "poste" / "valide" / "envoie"

The `/praxis` workflow and auto mode never override these gates.

## Avancement entry formats

Base: `- {YYYY-MM-DD} : {description}`

Prefixed variants:
- `**Décision** — {what}. Raison : {why}.`
- `**Lesson** — {summary} (voir lessons.md)`
- `Triage — Taille {S/M/L}, {N} fichiers, workflow {type}`
- `Vérification couverture — {X}/{Y} critères couverts`
- `Pré-review — {short sha} — {légère|complète} — {n} corrigés, {m} écartés`
- `Ticket passé en {statut}`
