#!/usr/bin/env python3
"""Pre-review gate: no pull request on code /praxis-review has not read.

  pre-review-gate.py record --mode light|full --fixed N --dropped M [--base REF]
      Called by /praxis-review once its fixes are applied. Stores a fingerprint of
      each changed file and prints the line to add to the ticket file.
  pre-review-gate.py            (no argument)
      PreToolUse hook on Bash. Refuses `gh pr create` when a file of the pull
      request differs from what was recorded.

Fingerprints hold the changed lines only, so committing, rebasing without conflict
or leaving an unrelated file out of the commit keeps a review valid. Docs (*.md,
*.mdx) are not gated.

The hook stays silent (exit 0) whenever it cannot judge: no praxis.json in the main
checkout, not a git repository, another repository, unknown head or base.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

STATE_FILE = ".pre-reviews.json"
KEPT_RECORDS = 100
DEFAULT_TRACKING_DIR = ".claude/generated/praxis"
SKIP_VARIABLE = "PRAXIS_SKIP_PRE_REVIEW"
SEPARATORS = set(";&|()\n")
WRAPPERS = {"command", "env", "exec", "nohup", "time", "rtk", "proxy", "if", "then", "else", "do", "!", "{"}
SHELLS = {"bash", "sh", "zsh"}
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*", re.S)
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?^[ \t]*\2[ \t]*(?=\)|$)", re.S | re.M)


def git(directory, *args, env=None):
    """Output of a git command, or None when it fails."""
    run = subprocess.run(
        ["git", "-C", directory, *args], capture_output=True, text=True, errors="replace", env=env
    )
    return run.stdout if run.returncode == 0 else None


def main_checkout(directory):
    common = git(directory, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return os.path.dirname(common.strip()) if common else None


def state_path(root):
    """Where the records live, or None when the project does not use praxis."""
    try:
        with open(os.path.join(root, "praxis.json"), encoding="utf-8") as f:
            tracking = json.load(f).get("tracking_dir") or DEFAULT_TRACKING_DIR
    except (OSError, ValueError):
        return None
    return os.path.join(root, tracking, STATE_FILE)


def read_records(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def resolve_ref(directory, *candidates):
    for ref in candidates:
        if ref and git(directory, "rev-parse", "--verify", "--quiet", ref + "^{commit}"):
            return ref
    return None


def resolve_base(directory, base):
    if base:
        return resolve_ref(directory, "origin/" + base, base)
    return resolve_ref(directory, "origin/HEAD", "origin/main", "origin/master")


def fingerprints(directory, base, head):
    """{file header: hash of its changed lines}; head None reads the working tree."""
    top = git(directory, "rev-parse", "--show-toplevel").strip()
    start = git(top, "merge-base", base, head or "HEAD")
    if not start:
        return None
    command = [
        "diff", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--binary",
        "--src-prefix=a/", "--dst-prefix=b/", start.strip(), *([head] if head else []),
        "--", ".", ":(exclude,glob)**/*.md", ":(exclude,glob)**/*.mdx",
    ]
    if head:
        diff = git(top, *command)
    else:
        # Untracked files are declared in a copy of the index: the real one is never touched.
        with tempfile.TemporaryDirectory() as scratch:
            index = os.path.join(scratch, "index")
            shutil.copy(git(top, "rev-parse", "--path-format=absolute", "--git-path", "index").strip(), index)
            env = {**os.environ, "GIT_INDEX_FILE": index}
            untracked = (git(top, "ls-files", "--others", "--exclude-standard", "-z", env=env) or "").split("\0")
            paths = "\0".join(p for p in untracked if p)
            if paths:
                subprocess.run(
                    ["git", "-C", top, "add", "--intent-to-add", "--pathspec-from-file=-", "--pathspec-file-nul"],
                    input=paths, text=True, capture_output=True, env=env,
                )
            diff = git(top, *command, env=env)
    if diff is None:
        return None
    files = {}
    for block in re.split(r"^(?=diff --git )", diff, flags=re.M):
        lines = block.split("\n")
        if lines[0].startswith("diff --git "):
            kept = [line for line in lines[1:] if not line.startswith(("@@", "index "))]
            files[lines[0]] = hashlib.sha256("\n".join(kept).encode()).hexdigest()[:16]
    return files


def file_name(header):
    return header.rsplit(" b/", 1)[-1]


# --- record -----------------------------------------------------------------


def record(argv):
    parser = argparse.ArgumentParser(prog="pre-review-gate.py record")
    parser.add_argument("--mode", choices=["light", "full"], required=True)
    parser.add_argument("--fixed", type=int, required=True)
    parser.add_argument("--dropped", type=int, required=True)
    parser.add_argument("--base")
    args = parser.parse_args(argv)

    here = os.getcwd()
    root = main_checkout(here)
    path = state_path(root) if root else None
    if not path:
        sys.exit("pre-review-gate: no praxis.json in the main checkout, nothing recorded")
    base = resolve_base(here, re.sub(r"^origin/", "", args.base) if args.base else None)
    files = fingerprints(here, base, None) if base else None
    if files is None:
        sys.exit("pre-review-gate: base not found, nothing recorded (pass --base)")

    sha = git(here, "rev-parse", "--short", "HEAD").strip()
    today = datetime.date.today().isoformat()
    entry = {"date": today, "sha": sha, "branch": git(here, "branch", "--show-current").strip(),
             "base": base, "mode": args.mode, "files": files}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    draft = f"{path}.{os.getpid()}"
    with open(draft, "w", encoding="utf-8") as f:
        json.dump([*read_records(path), entry][-KEPT_RECORDS:], f, indent=1)
    os.replace(draft, path)

    dirty = " + modifications locales" if (git(here, "status", "--porcelain") or "").strip() else ""
    mode = "légère" if args.mode == "light" else "complète"
    print(f"- {today} : Pré-review — {sha}{dirty} — {mode} — {args.fixed} corrigés, {args.dropped} écartés")


# --- hook -------------------------------------------------------------------


def segments(command):
    """Simple commands of a shell line, as token lists. Quoted text and heredocs are not commands."""
    lexer = shlex.shlex(HEREDOC.sub(r"\3", command), posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    current = []
    for token in lexer:
        if token and set(token) <= SEPARATORS:
            yield current
            current = []
        else:
            current.append(token)
    yield current


def option(args, *names):
    for i, arg in enumerate(args):
        name, equals, value = arg.partition("=")
        if name in names:
            return value if equals else (args[i + 1] if i + 1 < len(args) else None)
    return None


def expand(token, variables):
    """Replace the `$NAME` / `${NAME}` the command itself has assigned; leave the others."""
    return re.sub(r"\$\{?(\w+)\}?", lambda m: variables.get(m.group(1), m.group(0)), token)


def find_creation(command, cwd, nested=False):
    """(directory, gh arguments, commits first, skip asked) of the first `gh pr create`, else None."""
    commits, variables = False, {}
    for tokens in segments(command.replace("\\\n", " ")):
        skip = False
        tokens = [expand(token, variables) for token in tokens]
        for token in tokens:
            if not ASSIGNMENT.fullmatch(token):
                break
            name, _, value = token.partition("=")
            variables[name] = value
        while tokens and (tokens[0] in WRAPPERS or ASSIGNMENT.fullmatch(tokens[0])):
            skip = skip or (tokens[0].startswith(SKIP_VARIABLE + "=") and tokens[0] != SKIP_VARIABLE + "=")
            tokens = tokens[1:]
        if not tokens:
            continue
        program, args = os.path.basename(tokens[0]), tokens[1:]
        if program in ("cd", "pushd") and args:
            target = os.path.normpath(os.path.join(cwd, os.path.expanduser(args[0])))
            cwd = target if os.path.isdir(target) else cwd
        elif program == "git" and "commit" in args:
            commits = True
        elif program in SHELLS and not nested and "-c" in args[:-1]:
            # One level only: `nested` stops a second descent.
            found = find_creation(args[args.index("-c") + 1], cwd, nested=True)
            if found:
                return found
        elif program == "gh":
            words = [a for i, a in enumerate(args) if not a.startswith("-") and args[i - 1 : i] not in (["-R"], ["--repo"])]
            if words[:1] == ["pr"] and words[1:2] in (["create"], ["new"]) and not {"--help", "-h", "--dry-run"} & set(args):
                return cwd, args, commits, skip
    return None


def hook():
    raw = sys.stdin.read()
    if "gh" not in raw or "pr" not in raw:
        return
    data = json.loads(raw)
    command = (data.get("tool_input") or {}).get("command") or ""
    cwd = data.get("cwd") or os.getcwd()
    try:
        found = find_creation(command, cwd)
    except ValueError:  # an apostrophe in a shell comment reads as an open quote
        try:
            found = find_creation(re.sub(r"^\s*#.*$", "", command, flags=re.M), cwd)
        except ValueError:
            return
    if not found:
        return
    directory, args, commits, skip = found

    root = main_checkout(directory)
    path = state_path(root) if root else None
    if not path:
        return
    repo = option(args, "-R", "--repo")
    remote = re.sub(r"\.git$", "", (git(directory, "remote", "get-url", "origin") or "").strip())
    if repo and not remote.lower().endswith(repo.lower().split("github.com/")[-1]):
        return

    if skip:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": "Ouvrir la PR sans pré-review ? Claude indique que tu as demandé de la sauter.",
        }}, ensure_ascii=False))
        return

    branch = (option(args, "-H", "--head") or "").split(":")[-1]
    if "$" in branch:  # set outside this command: the checked out branch is the best guess
        branch = ""
    head = resolve_ref(directory, branch, "origin/" + branch) if branch else "HEAD"
    base = resolve_base(directory, option(args, "-B", "--base"))
    if not head or not base:
        return
    # `git commit … && gh pr create`: the commit does not exist yet, read the working tree.
    files = fingerprints(directory, base, None if commits and not branch else head)
    if not files:
        return

    missing = None
    for entry in read_records(path):
        gap = [file_name(h) for h, digest in files.items() if entry["files"].get(h) != digest]
        if not gap:
            return
        if missing is None or len(gap) <= len(missing):
            missing = gap
    if missing is None or len(missing) == len(files):
        reason = "aucune pré-review ne couvre cette branche"
        missing = []
    else:
        reason = f"{len(missing)} fichier(s) sur {len(files)} ont changé depuis la pré-review"
    shown = "".join(f"\n    {name}" for name in missing[:10]) + ("\n    …" if len(missing) > 10 else "")
    print(
        f"BLOQUÉ (pre-review-gate) : {reason}.{shown}\n"
        "  Lance /praxis-review (mode léger automatique sur un petit diff) : il enregistre son passage, puis relance la commande.\n"
        "  Ne l'enregistre pas sans l'avoir faite, et ne passe pas par un autre moyen d'ouvrir la PR.\n"
        f"  Seulement si l'utilisateur a demandé de la sauter : préfixe la commande par {SKIP_VARIABLE}=1, il devra confirmer.",
        file=sys.stderr,
    )
    sys.exit(2)


if __name__ == "__main__":
    if sys.argv[1:2] == ["record"]:
        record(sys.argv[2:])
    else:
        hook()
