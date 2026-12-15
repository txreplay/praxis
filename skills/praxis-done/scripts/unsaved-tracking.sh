#!/usr/bin/env bash
# unsaved-tracking.sh <worktree> — list the tracking files and specs that would be
# lost with a worktree: exit 1 and one path per line, exit 0 when there is none.
#
# Everything under .claude/generated is git-ignored, so removing the worktree
# deletes it for good. Some tools copy that folder into each new worktree: such a
# copy, left untouched, is not a loss even when the main checkout moved on since.
set -uo pipefail
WT="${1:?usage: unsaved-tracking.sh <worktree>}"
COMMON=$(git -C "$WT" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || exit 0
ROOT=$(dirname "$COMMON")
SRC="$WT/.claude/generated"
[ -d "$SRC" ] && [ "$(cd "$SRC" && pwd -P)" != "$(cd "$ROOT/.claude/generated" 2>/dev/null && pwd -P)" ] || exit 0

mtime() { stat -f %m "$1" 2>/dev/null || stat -c %Y "$1"; }   # BSD, then GNU

# The copy made at creation is one burst: what is older than its end was not edited.
oldest=""
while IFS= read -r -d '' f; do
  t=$(mtime "$f")
  if [ -z "$oldest" ] || [ "$t" -lt "$oldest" ]; then oldest=$t; fi
done < <(find "$SRC" -type f ! -name .DS_Store -print0)
[ -z "$oldest" ] && exit 0

lost=0
while IFS= read -r -d '' f; do
  main="$ROOT/.claude/generated/${f#"$SRC"/}"
  if [ -f "$main" ]; then
    cmp -s "$f" "$main" && continue
    t=$(mtime "$f")
    [ "$t" -le $((oldest + 60)) ] && [ "$t" -le "$(mtime "$main")" ] && continue
  fi
  echo "${f#"$WT"/}"
  lost=1
done < <(find "$SRC" -type f ! -name .DS_Store -print0)
exit "$lost"
