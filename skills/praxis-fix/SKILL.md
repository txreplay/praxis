---
name: praxis-fix
description: 'Fix bugs, modify existing features, or implement quick isolated changes with deep exploration. Use for any implementation that does not require a full spec file. Auto-detects bug mode (root cause analysis) vs change mode (implementation plan) from description. Do NOT use when a full spec file exists (use /praxis-implement) or for initial feature design (use /praxis-brainstorm).'
model: opus
argument-hint: <issue or task description>
---

## 1. PARSE & DETECT MODE

From: `$ARGUMENTS`

Extract:
- **Mode**: Bug fix or Change? (auto-detect from description)
- **Feature area**: Which part of the app?
- **Layers**: Backend / Frontend / Both / Database?
- **Database env**: Detect from description (prod/dev) - default to DEV
- **Review received**: is this the fix of a review on the user's PR? Then read every thread of it first, and record the lessons at the end ([common.md](../references/common.md) › Review received)

**Bug indicators**: error, crash, broken, doesn't work, wrong behavior, regression, fix
**Change indicators**: add, create, implement, update, modify, change, remove, refactor

---

## 2. CLARIFY

Ask with AskUserQuestion only what the request, the ticket and the code do not answer, and whose answer changes the fix. Typical gaps:

### If Bug Mode (if not specified)
- Can you reproduce? Steps to reproduce?
- Expected vs actual behavior?
- When did it start? (recent deploy, config change?)
- Error logs or screenshots?
- Blocking production? Who/what is affected?
- Root cause fix or quick workaround first?

### If Change Mode (if not specified)
- Error messages for user-facing failures?
- Default values for new fields?
- Validation rules? State change triggers?
- UX: success action (toast, redirect)? Error handling? Confirmation dialogs?
- Permissions: who can perform? Data access rules?
- Scope: backend/frontend/both? Database changes?

Nothing open → go on without a question.

---

## 3. EXPLORE (PARALLEL)

Follow [exploration.md](../references/exploration.md): find where the code lives, launch the agents in one message, then run its post-exploration check.

---

## 4. ANALYZE & PLAN

### If Bug Mode

```markdown
## Bug Analysis

### Current Behavior
[What the code currently does]

### Expected Behavior
[What it should do]

### Root Cause
[Why the bug happens - with file:line references]

### Fix Strategy
- `path/to/file:XX` - [specific change]

### Risks & Mitigations
- [Risk]: [Mitigation]
```

### If Change Mode

```markdown
## Implementation Plan

### Changes Required

**Database** (if applicable):
- Migration: [description]

**Backend:**
- `path/to/file:XX` - [specific change]

**Frontend:**
- `path/to/file:XX` - [specific change]

### Patterns to Follow (from exploration)
- [code snippets to replicate]

### Order
1. [step 1]
2. [step 2]
```

---

## 5. VALIDATE (BLOCKING)

The user picks the approach before any code is written: a wrong root cause costs more to unpick than a question. Ask with AskUserQuestion: "Approve this approach?"
- "Implement"
- "Investigate more"
- "Modify approach"

---

## 6. IMPLEMENT

Once approved, implement:
1. Backend changes first (Domain -> Application -> Infrastructure -> Presentation)
2. Frontend changes second (Types -> API -> Hooks -> Components -> Pages)

**Rules:**
- Stay in scope - change only what's needed
- Fix root cause, not symptoms (bug mode)
- Follow patterns from exploration
- No hardcoded values
- Complete error handling
- Decide the edge states while coding, not in review: go through [edge-states.md](../references/edge-states.md) for the rows this change triggers, and write the test of each one that can show a false value or lose data

For significant UI, use a frontend-design skill if one is installed.

---

## 7. VERIFY

Run the verification commands per [common.md — Verification commands](../references/common.md#verification-commands), scoped to what changed. If the database schema changed, check the generated migration (nullability, defaults, indexes, rolling-deploy safety).

---

## 8. PRE-REVIEW (BLOCKING)

Once the checks of §7 are green, run `/praxis-review mode=local` with the Skill tool — a real run, not your own summary of the diff: you wrote this code, you are the last one to see what it misses. It picks its light mode by itself on a small diff.

Its own validation question stays (which fixes to apply). After the fixes, re-run §7.

Skip only when the diff is docs or config alone, or when the user says so in this session; write which in the summary. No PR is opened without it ([common.md](../references/common.md) › Pre-review gate).

---

## 9. SUMMARY

```markdown
## Complete

### Task
[Original issue/request]

### Root Cause / Approach
[What was wrong / what was built]

### Changes Made
- `path/to/file` - [change]

### Pre-review
[mode] · [n] findings fixed, [m] dropped with the reason · mutations [detected]/[tried]

### Lessons (fix of a review only)
[rows added or completed in « Contrôles de pré-review »]

### Testing Recommendation
- [How to verify]
```
