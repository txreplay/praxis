# Praxis — Edge States

Used by `praxis-review` (§2.8) and `praxis-fix` (before implementing). The happy path gets tested; these states get found by a reviewer. The project review guide's `## Edge states` section gives the library facts and the recipes.

## Which rows apply

Read the **whole** touched file, not the added lines: a read that was harmless becomes a data loss the day the diff adds a save on top of it, and the dangerous line is then outside the diff.

| The change has | Walk these states |
|---|---|
| a remote read shown on screen | first load · failed · paused offline with nothing yet · empty · refetch **failing or paused** over data already shown, and over an earlier **empty** answer · retry pressed while offline |
| a read awaited before the screen mounts (route loader, guard) | paused: does the user get a message and a way out, or an endless spinner? |
| a write | double submit · failure · answer arriving after the user left or changed context · paused offline · retry of a write that had succeeded |
| a write built from a read | the read is not there yet, failed or paused: does the write send defaults as if they were the stored value? |
| a context that can change while mounted (tenant, account, route param) | state, cache keys and pending requests of the previous context — including a jump **through the browser history** between two contexts, without any link |
| unsaved changes or a redirect | back, forward, reload, tab close, direct link, `replace` or push |
| screens or steps that can now disappear | their old address: direct link, bookmark, history |
| something now hidden | its stored value on save, on copy or duplicate, and when a field it depends on changes |
| a snapshot « as it was when opened » | a refetch, a reconnection, or a write from another screen into the same cache entry |
| a permission or a flag | missing, off, or still loading |
| a consumer, job or handler | duplicate delivery, out of order, partial failure between two writes |

## What to answer, per state

1. **What the user sees** (or the caller gets), with the `file:line` that decides it.
2. **Is it a lie?** Defaults shown as stored values, an empty list for a failed read, a success message for a write that did not land.
3. **Can it destroy data?** A write reachable in that state → Critical, with the trace.
4. **Which test holds it**: the test name, or « aucun ».

A state that cannot be reached is dropped with the `file:line` that prevents it, not with an opinion. A state whose expected behaviour nobody defined is a **Question**.

```markdown
### Edge States
| État | Ce qui se passe | Preuve | Test |
|---|---|---|---|
| lecture en pause hors ligne | formulaire affiché avec les défauts, enregistrement possible | `Page.tsx:125` → `mapper.ts:40` | aucun → **Critical** |
| changement de compte | store par compte, requête annulée | `store.ts:22` | `store.test.ts:88` |
| retour navigateur | inatteignable : redirection en `replace` | `route.tsx:31` | — |
```
